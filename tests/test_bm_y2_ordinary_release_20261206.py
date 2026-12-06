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
    themes = [{"value": "Kebersihan dan Kesihatan", "label": "Tema 3: Kebersihan dan Kesihatan"}]
    units = [{"value": "Kebersihan Bermula dari Rumah", "label": "Unit 7: Kebersihan Bermula dari Rumah"}]
    def __init__(self, existing=()):
        self.topics = [{"value": x, "label": x} for x in existing]
    def list_bm_themes(self, year): return self.themes
    def list_bm_units(self, year, theme): return self.units
    def list_bm_topics(self, year, theme, unit): return self.topics

class ReleaseTests(unittest.TestCase):
    def test_scope_and_conflicts(self):
        native = Native(["Bersih dan Kemas", "Basuh Sebelum Makan"])
        rows = release.add_topics(2, release.THEME, release.UNIT, native.topics)
        self.assertEqual(rows[:2], native.topics)
        self.assertEqual(len(rows), 4)
        self.assertIsNone(release.new_pdps(native, 2, release.THEME, release.UNIT, "Basuh Sebelum Makan"))
        self.assertEqual(release.new_pdps(native, 2, release.THEME, release.UNIT, "Kemas di Dapur")[0]["value"], "bm2rph-052")
        self.assertEqual(release.resolve(2, release.UNIT, "bm2rph-052", native), 52)
        self.assertEqual(release.add_topics(3, release.THEME, release.UNIT, native.topics), native.topics)
        for n in range(1, 165):
            if n not in release.APPROVED or n == 50:
                with self.assertRaises(ValueError):
                    release.resolve(2, release.UNIT, f"bm2rph-{n:03d}", native)
        with patch.dict(os.environ, {release.FLAG: "0"}):
            self.assertEqual(release.add_topics(2, release.THEME, release.UNIT, native.topics), native.topics)
            with self.assertRaises(ValueError):
                release.resolve(2, release.UNIT, "bm2rph-052", native)
    def test_all_three_word_pdf(self):
        teacher = {"class": "2 Bestari", "date": "2027-01-12", "time": "08:00 - 09:00", "students": "30"}
        for n, (title, sp, page, skill) in release.APPROVED.items():
            with self.subTest(pdp=n), tempfile.TemporaryDirectory() as tmp:
                raw = release.word(n, teacher)
                doc = Document(BytesIO(raw))
                self.assertEqual(doc.sections[0].footer.paragraphs[0].text, "")
                body = "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
                for item in (title, sp, "2 Bestari", "12/01/2027", "08:00 - 09:00", "30", "Refleksi"):
                    self.assertIn(item, body)
                self.assertNotIn("PKJR", body)
                path = Path(tmp)/f"{n}.docx"
                path.write_bytes(raw)
                subprocess.run(["libreoffice", "-env:UserInstallation=file://"+tmp+"/profile",
                    "--headless", "--convert-to", "pdf", "--outdir", tmp, str(path)], check=True, timeout=60,
                    capture_output=True)
                with fitz.open(path.with_suffix(".pdf")) as pdf:
                    self.assertEqual(len(pdf), 1)
                    self.assertIn(title, pdf[0].get_text())
                    self.assertNotIn("DRAF SEMAKAN", pdf[0].get_text())
                    self.assertAlmostEqual(pdf[0].rect.width, 595, delta=2)
                    self.assertAlmostEqual(pdf[0].rect.height, 842, delta=2)
    def test_reflection_manual(self):
        raw=release.word(50, {"reflection": "Murid perlu latihan tambahan."})
        doc=Document(BytesIO(raw))
        self.assertIn("Murid perlu latihan tambahan.",doc.tables[-1].cell(1,1).text)

if __name__ == "__main__":
    unittest.main()
