from collections import Counter
from io import BytesIO
import unittest

from docx import Document
from docx.oxml.ns import qn

from tools.build_kp2027_english_y1_rph_candidates import load_records, render_word
from web.kp2027_english_sk_basic_house_order import group_word_master

def values(doc):
    return (
        Counter(doc.element.xpath(".//w:t/text()")),
        Counter(x.get(qn("w:fill")) for x in doc.element.xpath(".//w:shd")),
    )

class EnglishBasicLayoutTest(unittest.TestCase):
    def test_exact_source_all_151(self):
        for row in load_records():
            sink = BytesIO()
            teacher = {"Class": "1 Cemerlang", "Reflection": "Guide a second speaking round."}
            render_word(row, sink, teacher)
            source = sink.getvalue()
            old = Document(BytesIO(source))
            new = Document(BytesIO(group_word_master(source)))
            self.assertEqual([len(t.rows) for t in new.tables], [9,3,3], row["id"])
            self.assertEqual(values(old), values(new), row["id"])
            self.assertEqual(new.tables[-1].rows[-1].cells[-1].text, teacher["Reflection"])
            self.assertEqual(new.tables[0].rows[-1].cells[0].text, "Assessment")
            self.assertEqual(new.tables[1].rows[0].cells[0].text, "Set Induction")

    def test_refuse_another_template(self):
        sink = BytesIO()
        Document().save(sink)
        with self.assertRaises(ValueError):
            group_word_master(sink.getvalue())

if __name__ == "__main__":
    unittest.main()
