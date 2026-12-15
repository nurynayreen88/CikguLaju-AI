from collections import Counter
from io import BytesIO
import unittest

import fitz
from docx import Document
from docx.oxml.ns import qn

from web.kp2027_bm_rpt_aligned import lesson, _docx
from web.kp2027_bm_legacy_house_order import render

def content(d):
    return (Counter(d.element.xpath(".//w:t/text()")),
            Counter(x.get(qn("w:fill")) for x in d.element.xpath(".//w:shd")))

class LegacyBMOrderTest(unittest.TestCase):
    def test_exact_lessons_and_shared_master(self):
        for g,i in (("A",1),("A",178),("B",175)):
            fields={"Kelas:":"1 Cemerlang","_reflection_mode":"manual",
                    "_reflection":"Bimbing murid dalam kumpulan kecil."}
            raw=_docx(lesson(g,i),fields)
            w=render(raw,"word",converter=lambda *a,**k: self.fail("Word called PDF converter"))
            doc=Document(BytesIO(w))
            self.assertEqual([len(t.rows) for t in doc.tables],[1,8,4,3])
            self.assertEqual(content(Document(BytesIO(raw))),content(doc))
            self.assertEqual(doc.tables[-1].rows[-1].cells[-1].text,fields["_reflection"])
            def converter(master,pages,timeout):
                self.assertEqual(Document(BytesIO(master)).element.xml,doc.element.xml)
                self.assertEqual(pages,1)
                with fitz.open() as f:
                    p=f.new_page(width=595.28,height=841.89)
                    p.insert_text((50,50),"Set Induksi Pengukuhan / PBD Refleksi")
                    return f.tobytes()
            self.assertTrue(render(raw,"pdf",converter=converter).startswith(b"%PDF-"))


    def test_theme_layout_is_opt_in_and_preserves_bank_asal_text(self):
        import os
        from unittest.mock import patch
        from web.kp2027_bm_legacy_house_order import THEME_STYLE_FLAG
        for n in (1, 40, 89, 178):
            for fields in ({}, {"Kelas:": "1 Cemerlang", "_reflection_mode": "manual",
                                "_reflection": "Bimbing murid dalam kumpulan kecil."}):
                word = _docx(lesson("A", n), fields)
                with patch.dict(os.environ, {THEME_STYLE_FLAG:"0"}):
                    before = Document(BytesIO(render(word, "word")))
                with patch.dict(os.environ, {THEME_STYLE_FLAG:"1",
                      "CIKGULAJU_RPH_LINE_SPACING_KP2027_BM_SK_LEGACY":"1"}):
                    after = Document(BytesIO(render(word, "word")))
                    self.assertEqual([len(t.rows) for t in after.tables], [1,8,3,2])
                    self.assertIn("Maklumat Kelas", after.tables[0].cell(0,1).text)
                    self.assertEqual(after.tables[-1].cell(1,1).text, before.tables[-1].cell(2,1).text)
                    self.assertEqual([p.paragraph_format.line_spacing.pt for p in after.paragraphs
                                      if not p.text.strip()], [5,5,5])
                    self.assertEqual(after.tables[1].cell(7,1).text, before.tables[2].cell(2,1).text)
                    all_text = " ".join(after.element.xpath(".//w:t/text()"))
                    for i in range(1, 8):
                        self.assertIn(before.tables[1].cell(i,1).text, all_text)
                    def converter(master, pages, timeout):
                        self.assertEqual(pages, 1)
                        self.assertEqual(Document(BytesIO(master)).element.xml, after.element.xml)
                        with fitz.open() as pdf:
                            pdf.new_page(width=595.28,height=841.89).insert_text(
                                (50,50),"Set Induksi Pentaksiran / PBD Refleksi")
                            return pdf.tobytes()
                    self.assertTrue(render(word, "pdf", converter=converter).startswith(b"%PDF-"))

if __name__=="__main__":
    unittest.main()
