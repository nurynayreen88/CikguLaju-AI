"""Staging catalogue and real one-A4 Word/PDF checks using synthetic profiles."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
from docx import Document
from web import science_y23_ordinary_web as bank
from web.math_unit_groups import tagged_math_lessons


def catalogue(year):
    labels = {}
    for r in bank.records().values():
        if r["year"] == year:
            x = bank._anchor(r)
            title = x["unit_title"]
            labels.setdefault(title, {})
            labels[title][x["pdp_sequence_code"]] = "PdP 51 • " + x["pdp_title"]
    units, by_unit = [], {}
    for i, (label, rows) in enumerate(labels.items(), 1):
        token = f"u{i:024x}"
        units.append({"value": token, "label": "3 • " + label})
        by_unit[token] = [{"value": key, "label": title} for key, title in rows.items()]
    return units, by_unit


class ScienceWebStage(unittest.TestCase):
    def test_choices_keep_ids_and_anchors_and_are_scoped(self):
        for year in (2, 3):
            units, by_unit = catalogue(year)
            orig = tagged_math_lessons(list(by_unit.items()))
            with patch.dict(os.environ, {bank.FLAG: "0"}):
                self.assertEqual(bank.options(year, "SCIENCE", units, orig), orig)
                self.assertIsNone(bank.resolve(year,"SCIENCE", units[0]["value"], orig[0]["value"]))
            with patch.dict(os.environ, {bank.FLAG: "1"}):
                result = bank.options(year, "SCIENCE", units, orig)
                self.assertEqual(bank.options(year, "SCIENCE_DLP", units, orig), orig)
                self.assertEqual(bank.options(4, "SCIENCE", units, orig), orig)
                self.assertEqual(bank.options(5, "SCIENCE", units, orig), orig)
                self.assertEqual(bank.options(6, "SCIENCE", units, orig), orig)
                self.assertEqual(len(result), len(orig)+(2 if year == 2 else 3))
                self.assertEqual(len({r["value"] for r in result}), len(result))
                for x in result:
                    if x["value"] not in bank.records():
                        self.assertIn(x, orig)
                        continue
                    record = bank.records()[x["value"]]
                    self.assertTrue(x["label"].endswith(record["title"]))
                    self.assertNotIn("science_copy_pages", x)
                    self.assertEqual(x["textbook_ref"], "Buku Teks m/s "+record["book"])
                    if "after" in record:
                        tokens = [a["value"] for a in result]
                        self.assertIn(tokens.index(x["value"])-tokens.index(record["after"]), (1,2))
                self.assertEqual(bank.options(year, "SCIENCE", units,
                    [{**row, "label": "PdP 51 • Unverified revision"} for row in orig]),
                    [{**row, "label": "PdP 51 • Unverified revision"} for row in orig])

    def test_all_seven_documents_one_a4_and_teacher_metadata(self):
        teacher = dict(class_="2 Kelas Contoh",date="2027-01-12",time="08:00 - 09:00",
                       students="28",reflection=("25 daripada 28 murid mencapai kriteria. " * 11).strip())
        teacher["class"] = teacher.pop("class_")
        with tempfile.TemporaryDirectory() as scratch:
            p = Path(scratch)
            for key, record in bank.records().items():
                raw = bank.document(record, "word", teacher).getvalue()
                with (p/(key+".docx")).open("wb") as f:
                    f.write(raw)
                d = Document(p/(key+".docx"))
                self.assertEqual(len(d.tables),1)
                t = d.tables[0]
                self.assertIn("Maklumat Kelas",t.cell(1,2).text)
                self.assertNotIn("Maklumat Kelas",t.cell(1,0).text)
                self.assertTrue(all(t.cell(8,1).paragraphs[i].runs[0].bold for i in (0,2,4)))
            subprocess.run([shutil.which("soffice"),"-env:UserInstallation="+(p/"profile").as_uri(),
                 "--headless","--convert-to","pdf","--outdir",scratch,*map(str,p.glob("*.docx"))],
                check=True,timeout=120,capture_output=True)
            for key, record in bank.records().items():
                with fitz.open(p/(key+".pdf")) as d:
                    self.assertEqual(len(d),1,key)
                    page = d[0]
                    self.assertAlmostEqual(page.rect.width,595.28,delta=2)
                    self.assertAlmostEqual(page.rect.height,841.89,delta=2)
                    clean = lambda s: re.sub(r"\s+","",s)
                    content = clean(page.get_text())
                    for term in (record["title"], "2 Kelas Contoh", "12/01/2027", "Selasa",
                                 "08:00 - 09:00", "Buku Teks m/s "+record["book"], *record["sp"]):
                        self.assertIn(clean(term),content,(key,term))
                    for name, val in bank.fields(record).items():
                        if name != "reflection":
                            self.assertIn(clean(val),content,(key,name))


if __name__ == "__main__":
    unittest.main()
