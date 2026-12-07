from collections import Counter
from io import BytesIO
import unittest

from docx import Document
from tools.build_kp2027_moral_y1_rph_candidates import render_word
from web.kp2027_moral_y1_rph_web import inventory


def cells(row):
    return tuple((c.text, tuple(c._tc.xpath("./w:tcPr/w:shd/@w:fill"))) for c in row.cells)


class MoralHouseOrderTests(unittest.TestCase):
    def test_existing_moral_sk_documents(self):
        rows = inventory()
        self.assertEqual(len(rows), 113)
        for n in (1, 26, 52, 78, 113):
            with self.subTest(lesson=n):
                row = rows[n]
                before, after, manual = BytesIO(), BytesIO(), BytesIO()
                render_word(row, before)
                render_word(row, after, house_order=True)
                note = "Catatan guru kekal."
                render_word(row, manual, {"Refleksi": note}, house_order=True)
                a,b,m = [Document(x) for x in (before,after,manual)]
                self.assertEqual([len(t.rows) for t in b.tables], [9,3,3])
                self.assertEqual(b.tables[0].rows[-1].cells[0].text, "Pentaksiran")
                self.assertEqual(b.tables[1].rows[0].cells[0].text, "Set Induksi")
                self.assertEqual(
                    Counter([cells(x) for t in a.tables for x in t.rows][:-1]),
                    Counter([cells(x) for t in b.tables for x in t.rows][:-1]),
                )
                reflection = b.tables[-1].rows[-1].cells[-1].text
                self.assertIn(" ".join(row["success_criteria"].split()), " ".join(reflection.split()))
                self.assertIn(row["reflection"], reflection)
                self.assertEqual(m.tables[-1].rows[-1].cells[-1].text,note)
