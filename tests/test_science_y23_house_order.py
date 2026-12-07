from io import BytesIO
import unittest
from docx import Document
from web import science_y23_ordinary_web as sci


class ScienceOrdinaryTemplateTests(unittest.TestCase):
    def test_approved_documents_follow_house_order_and_reflect_their_criterion(self):
        self.assertEqual(len(sci.records()), 7)
        for token, record in sci.records().items():
            with self.subTest(token=token):
                m = Document(BytesIO(sci.document(record, "word", {}).getvalue()))
                self.assertEqual([len(t.rows) for t in m.tables], [1,10,3,2])
                rows = [(r.cells[0].text, r.cells[1].text) for i,t in enumerate(m.tables[1:]) for r in t.rows[1 if i==0 else 0:]]
                self.assertEqual(
                    [label for label, _ in rows][4:10],
                    ["Kriteria Kejayaan", "EMK / Nilai", "PAK21 / KBAT", "BBM",
                     "Pentaksiran / PBD", "Set Induksi"],
                )
                data = dict(rows)
                self.assertIn(" ".join(data["Kriteria Kejayaan"].split()), data["Refleksi"])
                self.assertIn("___ murid belum mencapai kriteria.", data["Refleksi"])
                raw = sci.document(record, "word", {"reflection": "Catatan guru."}).getvalue()
                self.assertEqual(Document(BytesIO(raw)).tables[-1].rows[-1].cells[1].text,
                                 "Catatan guru.")

