from io import BytesIO
import unittest

from docx import Document
from docx.oxml.ns import qn

from tools.build_kp2027_pi_y1_rtl_candidates import digits, render
from web.kp2027_pi_y1_rph_web import inventory


class JawiPIHouseOrderTests(unittest.TestCase):
    def test_known_rph_keep_exact_rows_rtl_and_source_criterion(self):
        rows = inventory()
        self.assertEqual(len(rows), 113)
        for n in (1, 15, 32, 60, 89, 113):
            with self.subTest(lesson=n):
                row = rows[n]
                before, after, manual = BytesIO(), BytesIO(), BytesIO()
                render(row, before)
                render(row, after, house_order=True)
                note = "ببراڤ موريد ممرلوکن بيمبيڠن سوسولن."
                render(row, manual, {"_reflection": note, "Tarikh:":"04/01/2027"}, house_order=True)
                a, b, m = [Document(x) for x in (before, after, manual)]
                self.assertEqual([len(t.rows) for t in b.tables], [9,3,3])
                self.assertTrue(all(t._tbl.tblPr.find(qn("w:bidiVisual")) is not None
                                    for t in b.tables))
                self.assertEqual(b.tables[0].rows[-1].cells[0].text, "ڤنتکسيرن")
                self.assertEqual(b.tables[1].rows[0].cells[0].text, "سيت ايندوکسي")
                old = [r._tr.xml for t in a.tables for r in t.rows]
                new = [r._tr.xml for t in b.tables for r in t.rows]
                self.assertEqual(sorted(old[:-1]), sorted(new[:-1]))
                auto = b.tables[-1].rows[-1].cells[-1].text
                self.assertIn(digits(" ".join(row["success_criteria"].split())), auto)
                lines=auto.splitlines()
                self.assertEqual(len(lines), 3)
                self.assertTrue(lines[1].startswith("بيلڠن موريد مڠواساءي:"))
                self.assertTrue(lines[2].startswith("بيلڠن موريد بلوم مڠواساءي:"))
                meta=b.tables[0].rows[0].cells[-1]
                self.assertEqual(meta.paragraphs[0].text,"معلومت کلس")
                self.assertTrue(all(p.text.endswith("\t:") for p in meta.paragraphs[1:]))
                self.assertTrue(all(len(p.paragraph_format.tab_stops)==2 for p in meta.paragraphs[1:]))
                self.assertIn("هاري\t:\tايسنين",m.tables[0].rows[0].cells[-1].text)
                self.assertEqual(m.tables[-1].rows[-1].cells[-1].text, note)
