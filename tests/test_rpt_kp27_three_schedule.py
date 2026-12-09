from io import BytesIO
from unittest import TestCase
from docx import Document
from web.kp2027_year1_rpt_combined import document
from web import rpt_kp27_existing_tidy as m
from web import rpt_kp27_three_schedule as a
class CombinedTidy(TestCase):
    def test_keeps_dated_group_and_standards(self):
        for subject in sorted(a.SUBJECTS):
            with self.subTest(subject=subject):
                old=Document(BytesIO(document(subject,'docx')[0]))
                new=Document(BytesIO(m._master(subject)))
                self.assertEqual(a.evidence(old.tables[0]),a.evidence(new.tables[0]))
                self.assertIn('STANDARD KANDUNGAN DAN STANDARD PEMBELAJARAN',new.tables[0].rows[0].cells[2].text)
                self.assertFalse(any(a._SERIAL.fullmatch(p.text.strip()) for row in new.tables[0].rows for p in row.cells[3].paragraphs))
                self.assertLess(len(new.tables[0].rows),len(old.tables[0].rows))
