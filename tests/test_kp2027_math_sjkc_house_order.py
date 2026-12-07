from collections import Counter
from io import BytesIO
import unittest
from docx import Document
from docx.oxml.ns import qn
from tools.build_kp2027_math_sjkc_y1 import inventory,rph_word
from web.kp2027_math_sjkc_house_order import group_word_master

def fields(doc):
    return (Counter(doc.element.xpath(".//w:t/text()")),
            Counter(x.get(qn("w:fill")) for x in doc.element.xpath(".//w:shd")))

class SJKCWordLayoutTest(unittest.TestCase):
    def test_preserve_locked_lessons(self):
        records=inventory()
        self.assertEqual(len(records),125)
        for row in records:
            data={"Kelas":"1 Cemerlang","Refleksi":"Bimbing murid dalam kumpulan kecil."}
            sink=BytesIO()
            rph_word(row,sink,data)
            source=sink.getvalue()
            d=Document(BytesIO(group_word_master(source)))
            self.assertEqual([len(t.rows) for t in d.tables],[9,3,3])
            self.assertEqual(fields(Document(BytesIO(source))),fields(d))
            self.assertEqual(d.tables[0].rows[-1].cells[0].text,"Pentaksiran")
            self.assertEqual(d.tables[-1].rows[-1].cells[-1].text,data["Refleksi"])

if __name__=="__main__":
    unittest.main()
