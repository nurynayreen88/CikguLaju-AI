from io import BytesIO
import unittest
from docx import Document
from web.kp2027_moral_sjkc_y1 import inventory, word_builder
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from web.kp2027_moral_sjkc_bm_layout import word_master

class SJKCBMLayoutTest(unittest.TestCase):
    def test_full_verified_bank(self):
        rows=inventory()
        self.assertEqual(len(rows),113)
        for number,lesson in rows.items():
            raw=BytesIO()
            word_builder().rph_word(lesson,raw)
            fields=parse_teacher_fields({"teacher_class":"1 Cemerlang","reflection_mode":"manual",
                    "reflection":"Bimbing semula secara individu.\nCatat tindakan susulan."})
            doc=Document(BytesIO(word_master(raw.getvalue(),lesson,fields)))
            self.assertEqual([len(t.rows) for t in doc.tables],[1,8,3,2])
            self.assertIn("1 Cemerlang",doc.tables[0].cell(0,1).text)
            self.assertEqual(doc.tables[-1].cell(1,1).text,fields["_reflection"])
            self.assertEqual(doc.tables[1].rows[-1].cells[0].text,"Pentaksiran / PBD")
            text=" ".join(doc.element.xpath(".//w:t/text()"))
            self.assertIn("hlm. "+lesson["textbook_pages"],text)
            self.assertIn(lesson["objective"],text)
            self.assertIn(lesson["success_criteria"],text)

if __name__=="__main__":
    unittest.main()
