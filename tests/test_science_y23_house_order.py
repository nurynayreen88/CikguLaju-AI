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
                self.assertEqual(len(m.tables), 1)
                rows = [(r.cells[0].text, r.cells[1].text) for r in m.tables[0].rows[2:]]
                self.assertEqual(
                    [label for label, _ in rows][4:10],
                    ["Kriteria Kejayaan", "EMK / Nilai", "PAK21 / KBAT", "BBM",
                     "Pentaksiran / PBD", "Set Induksi"],
                )
                data = dict(rows)
                self.assertIn(" ".join(data["Kriteria Kejayaan"].split()), data["Refleksi"])
                self.assertIn("___ murid belum mencapai kriteria.", data["Refleksi"])
                raw = sci.document(record, "word", {"reflection": "Catatan guru."}).getvalue()
                self.assertEqual(Document(BytesIO(raw)).tables[0].rows[-1].cells[1].text,
                                 "Catatan guru.")
