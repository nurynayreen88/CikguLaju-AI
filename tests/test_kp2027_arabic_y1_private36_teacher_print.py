"""Private Arabic personalized print test; no production access."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from tools.build_kp2027_arabic_y1_private36_candidates import load, render, digits
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
import fitz

class ArabicTeacherPrint(unittest.TestCase):
    def test_first_four_personalized(self):
        fields=parse_teacher_fields({"teacher_class":"١ أمانة","teacher_date":"2027-01-04","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"25","reflection_mode":"manual","reflection":"يحتاج بعض التلاميذ إلى مزيد من التدريب."})
        rows=load()[:4]
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            for row in rows:
                w=folder/(row["id"]+".docx")
                render(row,w,fields)
                doc=Document(w)
                self.assertEqual(len(doc.tables),1)
                table=doc.tables[0]
                self.assertIsNotNone(table._tbl.tblPr.find(qn("w:bidiVisual")))
                header=" ".join(c.text for c in table.rows[0].cells)
                for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:"):
                    self.assertIn(digits(fields[k]),header)
                self.assertIn(fields["_reflection"],table.rows[-1].cells[-1].text)
                self.assertNotIn(row["reflection"],table.rows[-1].cells[-1].text)
                for p in table.rows[-1].cells[-1].paragraphs:
                    self.assertIsNotNone(p._p.pPr.find(qn("w:bidi")))
                    self.assertTrue(all(run.font.name=="Amiri" for run in p.runs))
            subprocess.run(["libreoffice","-env:UserInstallation="+(folder/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(folder),*map(str,folder.glob("*.docx"))],check=True,timeout=180)
            for row in rows:
                with fitz.open(folder/(row["id"]+".pdf")) as d:
                    self.assertEqual(len(d),1)
                    p=d[0]
                    self.assertLess(abs(p.rect.width-595.28),2)
                    self.assertLess(abs(p.rect.height-841.89),2)
                    txt=p.get_text()
                    self.assertNotIn("\ufffd",txt)
                    self.assertGreater(sum("\u0600"<=ch<="\u06ff" for ch in txt),200)
                    for block in p.get_text("blocks"):
                        self.assertGreaterEqual(block[0],5)
                        self.assertGreaterEqual(block[1],5)
                        self.assertLessEqual(block[2],p.rect.width-5)
                        self.assertLessEqual(block[3],p.rect.height-5)
    def test_default_reflection(self):
        with tempfile.TemporaryDirectory() as tmp:
            w=Path(tmp)/"default.docx"
            row=load()[0]
            render(row,w,parse_teacher_fields({}))
            d=Document(w)
            self.assertIn(digits(row["reflection"]),d.tables[0].rows[-1].cells[-1].text)
if __name__=="__main__":
    unittest.main()
