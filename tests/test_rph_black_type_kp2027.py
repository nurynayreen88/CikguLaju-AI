from io import BytesIO
import os
from pathlib import Path
import fitz
from docx import Document
from docx.oxml.ns import qn
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from web import rph_black_type as house
from web import kp2027_pi_y1_rph_web as pi
from web import kp2027_arabic_y1_rph_web as ba
from web import kp2027_english_y1_rph_web as bi
from web import rpt_word_master_remote as remote

def convert_with_local_word_master(raw,pages,*,timeout):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);source=d/"master.docx";source.write_bytes(raw)
        subprocess.run(["soffice","-env:UserInstallation="+(d/"profile").as_uri(),
            "--headless","--convert-to","pdf","--outdir",tmp,str(source)],
            timeout=timeout,check=True,capture_output=True)
        return (d/"master.pdf").read_bytes()

class Kp2027Typography(unittest.TestCase):
    def test_word_pdf_consistency_and_black_rtl(self):
        for a,key in [(pi,"PI"),(ba,"BA"),(bi,"BI")]:
            with self.subTest(key=key):
                ids=sorted(a.APPROVED); flag="CIKGULAJU_RPH_BLACK_TYPE_KP2027_"+key
                fields=dict(teacher_class="1 Amanah",teacher_date="2027-01-18",
                    teacher_start="07:30",teacher_end="08:30",teacher_students="28")
                for n in (ids[0],ids[-1]):
                    with patch.dict(os.environ,{house.FLAG:"1",flag:"1"}),patch.object(remote,"convert",side_effect=convert_with_local_word_master):
                        word,pdf=a.render_pair(n,fields,converter_timeout=90)
                    doc=Document(BytesIO(word)); self.assertTrue(doc.tables)
                    self.assertEqual(set(doc.element.xpath(".//w:r[w:t[normalize-space(.)!='']]/w:rPr/w:color/@w:val")),{"000000"})
                    self.assertIn("26",doc.element.xpath(".//w:rPr/w:sz/@w:val"))
                    if key in ("PI","BA"):
                        self.assertTrue(doc.element.xpath(".//w:bidi"))
                    with fitz.open(stream=pdf,filetype="pdf") as d:
                        self.assertEqual(len(d),1)
                        self.assertEqual({s["color"] for b in d[0].get_text("dict")["blocks"] for l in b.get("lines",[]) for s in l["spans"] if s["text"].strip()},{0})
                        if key in ("PI","BA"):
                            self.assertTrue(any("amiri" in str(f).lower() for f in d[0].get_fonts()))
