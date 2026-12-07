from collections import Counter
from io import BytesIO
import unittest

from docx import Document
from docx.oxml.ns import qn

from tools.build_kp2027_moral_sjkc_y1_v2 import inventory, rph_word
from web.kp2027_moral_sjkc_y1 import house_word_master

def content(d):
    return (Counter(d.element.xpath(".//w:t/text()")),
            Counter(x.get(qn("w:fill")) for x in d.element.xpath(".//w:shd")))

class MoralSJKCLayoutTest(unittest.TestCase):
    def test_preserve_all_113_textbook_masters(self):
        for lesson in inventory():
            f=BytesIO()
            reflection="Murid berlatih semula dalam pasangan."
            rph_word(lesson,f,{"Kelas":"1 Cemerlang","Refleksi":reflection})
            raw=f.getvalue()
            before=Document(BytesIO(raw))
            after=Document(BytesIO(house_word_master(raw)))
            self.assertEqual(content(before),content(after),lesson["number"])
            self.assertEqual([len(t.rows) for t in after.tables],[9,3,3])
            self.assertEqual(after.tables[-1].rows[-1].cells[-1].text,reflection)

    def test_refuse_unexpected_template(self):
        f=BytesIO()
        Document().save(f)
        with self.assertRaises(ValueError):
            house_word_master(f.getvalue())

if __name__=="__main__":
    unittest.main()
