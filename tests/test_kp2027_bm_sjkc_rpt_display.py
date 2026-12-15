import io

import unittest
from unittest.mock import patch
from docx import Document

from web import kp2027_bm_sjkc_y1 as bank


def fixture_document():
    doc = Document()
    doc.add_paragraph("Rujukan PdP 001")
    table = doc.add_table(rows=1, cols=3)
    for cell, heading in zip(table.rows[0].cells, (
        "Minggu / tarikh", "PdP / tema dan tajuk", "Standard Pembelajaran",
    )):
        cell.text = heading
    for number in bank.APPROVED:
        date, lesson, standard = table.add_row().cells
        date.text = "01.02.2027"
        run = lesson.paragraphs[0].add_run(f"{number:03d}   60 minit")
        run.bold = True
        lesson.add_paragraph("Tema 1")
        standard.text = "1.1.1 Penerangan standard"
    return doc


class RptDisplayTest(unittest.TestCase):
    def test_only_display_sequence_removed(self):
        doc = fixture_document()
        bank._hide_rpt_sequence(doc)
        assert doc.paragraphs[0].text == "Rujukan PdP 001"
        assert doc.tables[0].rows[0].cells[1].text == "Tema, tajuk dan tempoh"
        for row in doc.tables[0].rows[1:]:
            date, lesson, standard = row.cells
            assert date.text == "01.02.2027"
            assert lesson.text == "60 minit\nTema 1"
            assert lesson.paragraphs[0].runs[0].bold is True
            assert standard.text == "1.1.1 Penerangan standard"

    def test_unexpected_source_uses_original_without_partial_edits(self):
        doc = fixture_document()
        doc.tables[0].rows[-1].cells[1].paragraphs[0].runs[0].text = "Unknown"
        buf = io.BytesIO()
        doc.save(buf)
        raw = buf.getvalue()
        with patch.object(bank, "_rebuild", return_value=raw), patch.object(bank, "_render", side_effect=lambda word, *_: word):
            assert bank.render_rpt() == raw
            with self.assertRaises(bank._UnexpectedTimetable):
                bank.render_rpt(_strict=True)


if __name__ == "__main__":
    unittest.main()
