import os
import subprocess
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from docx import Document
import fitz
from web import bm_y2_ordinary_release_20261206 as release

class Native:
    def __init__(self, existing=(), empty=False):
        self.themes = [] if empty else [{"value": release.THEME, "label": "Tema 3: "+release.THEME}]
        self.units = [] if empty else [{"value": release.UNIT, "label": "Unit 7: "+release.UNIT}]
        self.topics = [{"value": x, "label": x} for x in existing]
    def list_bm_themes(self, year): return self.themes
    def list_bm_units(self, year, theme): return self.units
    def list_bm_topics(self, year, theme, unit): return self.topics

class ReleaseTests(unittest.TestCase):
    def test_scope_conflicts(self):
        native = Native(["Bersih dan Kemas", "Basuh Sebelum Makan"])
        rows = release.topics(native,2,release.THEME,release.UNIT)
        self.assertEqual(rows[:2],native.topics)
        self.assertEqual(len(rows),7)
        self.assertIsNone(release.new_pdps(native,2,release.THEME,release.UNIT,"Basuh Sebelum Makan"))
        self.assertEqual(release.resolve(2,release.UNIT,"bm2rph-052",native),52)
        self.assertEqual(release.resolve(2,release.UNIT,"bm2rph-050",native),50)
        premium=release.new_pdps(native,2,release.THEME,release.UNIT,release.TOPIC_PREFIX+"Basuh Sebelum Makan")
        self.assertEqual([r["pdp_no"] for r in premium],[50])
        self.assertEqual(release.add_themes(native,3),native.themes)
        with patch.dict(os.environ,{release.FLAG:"0"}):
            self.assertEqual(release.topics(native,2,release.THEME,release.UNIT),native.topics)
            with self.assertRaises(ValueError):
                release.resolve(2,release.UNIT,"bm2rph-052",native)
    def test_complete_reviewed_catalogue_no_native_overwrite(self):
        native=Native(empty=True)
        seen=set()
        for theme in release.add_themes(native,2):
            for unit in release.add_units(native,2,theme["value"]):
                for topic in release.topics(native,2,theme["value"],unit["value"]):
                    for pdp in release.new_pdps(native,2,theme["value"],unit["value"],topic["value"]):
                        n=pdp["pdp_no"]
                        self.assertEqual(release.resolve(2,unit["value"],pdp["value"],native),n)
                        self.assertNotIn(n,seen)
                        seen.add(n)
        self.assertEqual(seen,set(release.APPROVED))
        self.assertEqual(len(seen),147)
        self.assertEqual(set(range(1,165))-seen,release.HELD)
        self.assertEqual(len(release.HELD),17)
        for n in range(1,165):
            if n not in seen:
                with self.assertRaises(ValueError):
                    release.resolve(2,"Unit 7: Kebersihan Bermula dari Rumah",f"bm2rph-{n:03d}",native)
    def test_all_word_and_pdf_samples(self):
        teacher={"class":"2 Bestari","date":"2027-01-12","time":"08:00 - 09:00","students":"30"}
        with tempfile.TemporaryDirectory() as tmp:
            sample={}
            for n,item in release.APPROVED.items():
                with self.subTest(pdp=n):
                    raw=release.word(n,teacher)
                    doc=Document(BytesIO(raw))
                    self.assertEqual(doc.sections[0].footer.paragraphs[0].text,"")
                    body="\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
                    for value in (item["title"],item["sp"],"2 Bestari","12/01/2027","08:00 - 09:00","30","Refleksi"):
                        self.assertIn(value,body)
                    self.assertNotIn("PKJR",body)
                    path=Path(tmp)/f"{n:03d}.docx"
                    path.write_bytes(raw)
                    sample[path]=item["title"]
            subprocess.run(["libreoffice","-env:UserInstallation=file://"+tmp+"/profile","--headless",
                            "--convert-to","pdf","--outdir",tmp,*map(str,sample)],check=True,timeout=480,capture_output=True)
            for path,title in sample.items():
                with self.subTest(pdf=path.name),fitz.open(path.with_suffix(".pdf")) as pdf:
                    self.assertEqual(len(pdf),1)
                    self.assertIn(" ".join(title.split())," ".join(pdf[0].get_text().split()))
                    self.assertNotIn("DRAF SEMAKAN",pdf[0].get_text())
                    self.assertAlmostEqual(pdf[0].rect.width,595,delta=2)
                    self.assertAlmostEqual(pdf[0].rect.height,842,delta=2)
    def test_reflection_manual(self):
        doc=Document(BytesIO(release.word(50,{"reflection":"Murid perlu latihan tambahan."})))
        self.assertIn("Murid perlu latihan tambahan.",doc.tables[-1].cell(1,1).text)

if __name__=="__main__":
    unittest.main()
