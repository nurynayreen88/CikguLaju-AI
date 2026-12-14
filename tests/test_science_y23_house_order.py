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
                outcome = data["Refleksi"].splitlines()
                self.assertEqual(outcome[1].strip(), "Bilangan murid menguasai:")
                self.assertEqual(outcome[2].strip(), "Bilangan murid belum menguasai:")
                self.assertTrue(outcome[3].startswith("Tindakan susulan: "))
                self.assertNotIn("_", data["Refleksi"])
                info, klass = m.tables[1].rows[0].cells[0], m.tables[1].rows[0].cells[-1]
                self.assertEqual(info.paragraphs[0].text, "Maklumat Subjek")
                self.assertEqual(klass.paragraphs[0].text, "Maklumat Kelas")
                self.assertTrue(all(p.text.endswith("\t:") for p in klass.paragraphs[1:]))
                for cell in (info, klass):
                    first_tabs = {p.paragraph_format.tab_stops[0].position
                                  for p in cell.paragraphs[1:]}
                    self.assertEqual(len(first_tabs), 1)
                filled = Document(BytesIO(sci.document(record, "word", {
                    "date": "2027-01-04", "class": "2 Cemerlang", "students": "31"
                }).getvalue()))
                filled_klass = filled.tables[1].rows[0].cells[-1].text
                self.assertIn("Hari\t:\tIsnin", filled_klass)
                self.assertIn("Bil. Murid\t:\t31", filled_klass)
                raw = sci.document(record, "word", {"reflection": "Catatan guru."}).getvalue()
                self.assertEqual(Document(BytesIO(raw)).tables[-1].rows[-1].cells[1].text,
                                 "Catatan guru.")


