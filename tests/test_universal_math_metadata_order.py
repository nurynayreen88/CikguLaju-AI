from unittest import TestCase

from docx import Document
from web.universal_math_rph import _order_reviewed_math_fields


class ReviewedMathOrderTests(TestCase):
    def test_reorders_only_the_three_existing_metadata_rows(self):
        for prior in (False, True):
            d = Document()
            d.add_table(rows=1, cols=2)
            labels = ["Standard Kandungan", "Standard Pembelajaran", "Objektif Pembelajaran", "Kriteria Kejayaan"]
            if prior:
                labels.append("Pengetahuan Sedia Ada")
            labels += ["Bahan Bantu Mengajar", "EMK / NILAI", "KBAT / PAK21", "Pentaksiran"]
            body = d.add_table(rows=len(labels), cols=2)
            for i, name in enumerate(labels):
                body.cell(i, 0).text = name
                body.cell(i, 1).text = f"unchanged data {i}"
            d.add_table(rows=4, cols=2)
            d.add_table(rows=2, cols=2)
            old = {r.cells[0].text: r.cells[1]._tc.xml for r in body.rows}
            untouched = [t._tbl.xml for t in [d.tables[0], *d.tables[2:]]]
            _order_reviewed_math_fields(d)
            _order_reviewed_math_fields(d)
            self.assertEqual([r.cells[0].text for r in body.rows][-4:],
                             ["EMK / NILAI", "KBAT / PAK21", "Bahan Bantu Mengajar", "Pentaksiran"])
            self.assertEqual(old, {r.cells[0].text: r.cells[1]._tc.xml for r in body.rows})
            self.assertEqual(untouched, [t._tbl.xml for t in [d.tables[0], *d.tables[2:]]])

    def test_unknown_shape_is_not_rewritten(self):
        doc = Document()
        doc.add_table(rows=3, cols=2).cell(0, 0).text = "unexpected layout"
        before = doc.element.xml
        _order_reviewed_math_fields(doc)
        self.assertEqual(doc.element.xml, before)
