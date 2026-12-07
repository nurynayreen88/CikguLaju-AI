from collections import Counter
from io import BytesIO
import unittest
from docx import Document
from docx.oxml.ns import qn
from tools.build_kp2027_pj_sjkc_y1 import inventory, rph_word
from web.kp2027_pj_sjkc_house_order import group_word_master

def content(d):
    return (Counter(d.element.xpath(".//w:t/text()")),
            Counter(x.get(qn("w:fill")) for x in d.element.xpath(".//w:shd")))

class PJSJKCLayoutTest(unittest.TestCase):
    def test_all_64_keep_text_and_safety(self):
        for row in inventory():
            f=BytesIO()
            note="Ulang aktiviti imbangan secara berpandu."
            rph_word(row,f,{"Kelas":"1 Cemerlang","Refleksi":note})
            raw=f.getvalue()
            result=Document(BytesIO(group_word_master(raw)))
            self.assertEqual(content(Document(BytesIO(raw))),content(result))
            self.assertEqual([len(t.rows) for t in result.tables],[10,3,3])
            self.assertIn("Keselamatan",[r.cells[0].text for r in result.tables[0].rows])
            self.assertEqual(result.tables[-1].rows[-1].cells[-1].text,note)

if __name__=="__main__":
    unittest.main()
