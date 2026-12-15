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


    def test_word_first_route_uses_optional_spacing_only_inside_tables(self):
        import os
        from unittest.mock import patch
        from web import kp2027_english_y1_rph_web as web
        class Captured(Exception):
            pass
        docs = []
        def converter(raw, pages, timeout):
            self.assertEqual(pages, 1)
            docs.append(Document(BytesIO(raw)))
            raise Captured
        for enabled in ("0", "1"):
            with patch.dict(os.environ, {
                "CIKGULAJU_RPH_ORDER_KP2027_EN_SK_BASIC": "1",
                "CIKGULAJU_RPH_LINE_SPACING_KP2027_EN_SK_BASIC": enabled,
            }), patch.object(web.rpt_word_master_remote, "convert", side_effect=converter):
                with self.assertRaises(Captured):
                    web.render_pair(1, {})
        before, after = docs
        self.assertEqual(values(before), values(after))
        self.assertEqual([p._p.xml for p in before.paragraphs], [p._p.xml for p in after.paragraphs])
        self.assertEqual([len(t.rows) for t in before.tables], [len(t.rows) for t in after.tables])
        self.assertEqual([x.xml for x in before.element.iter(qn("w:rPr"))],
                         [x.xml for x in after.element.iter(qn("w:rPr"))])
        for t in after.tables:
            for paragraph in t._tbl.iter(qn("w:p")):
                if any((x.text or "").strip() for x in paragraph.iter(qn("w:t"))):
                    self.assertEqual(paragraph.pPr.spacing.get(qn("w:line")), "300")
                    self.assertEqual(paragraph.pPr.spacing.get(qn("w:lineRule")), "auto")


if __name__ == "__main__":
    unittest.main()
