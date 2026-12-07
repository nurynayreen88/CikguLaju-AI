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

if __name__=="__main__":
    unittest.main()
