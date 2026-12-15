from io import BytesIO
import unittest

from docx import Document
from docx.oxml.ns import qn

from tools.build_kp2027_arabic_y1_rtl_candidates import digits, render
from web.kp2027_arabic_y1_rph_web import inventory


class ArabicHouseOrderTests(unittest.TestCase):
    def test_known_rph_keep_exact_rows_rtl_and_source_criterion(self):
        rows = inventory()
        self.assertEqual(len(rows), 113)
        for n in (1, 15, 32, 60, 89, 113):
            with self.subTest(lesson=n):
                row = rows[n]
                before, after, manual = BytesIO(), BytesIO(), BytesIO()
                render(row, before)
                render(row, after, house_order=True)
                note = "يحتاج بعض التلاميذ إلى تدريب إضافي."
                render(row, manual, {"_reflection": note}, house_order=True)
                a, b, m = [Document(x) for x in (before, after, manual)]
                self.assertEqual([len(t.rows) for t in b.tables], [9,3,3])
                self.assertTrue(all(t._tbl.tblPr.find(qn("w:bidiVisual")) is not None
                                    for t in b.tables))
                self.assertEqual(b.tables[0].rows[-1].cells[0].text, "التقويم")
                self.assertEqual(b.tables[1].rows[0].cells[0].text, "التمهيد")
                old = [r._tr.xml for t in a.tables for r in t.rows]
                new = [r._tr.xml for t in b.tables for r in t.rows]
                self.assertEqual(sorted(old[:-1]), sorted(new[:-1]))
                auto = b.tables[-1].rows[-1].cells[-1].text
                self.assertIn(digits(" ".join(row["success_criteria"].split())), auto)
                self.assertIn(digits(row["reflection"]), auto)
                self.assertEqual(m.tables[-1].rows[-1].cells[-1].text, note)
