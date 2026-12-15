from importlib import import_module
from io import BytesIO
import os
import unittest
from unittest.mock import patch

from docx import Document
from docx.oxml.ns import qn


class Captured(Exception):
    pass


class ExactOrdinarySKExportSpacing(unittest.TestCase):
    def test_word_bytes_sent_to_the_pdf_converter(self):
        cases = (
            ("kp2027_arabic_y1_rph_web", "BA", True),
            ("kp2027_pi_y1_rph_web", "PI", True),
            ("kp2027_moral_y1_rph_web", "MORAL_SK", False),
        )
        for name, suffix, rtl in cases:
            with self.subTest(subject=suffix):
                module = import_module("web." + name)
                word = []

                def capture(raw, *args, **kwargs):
                    word.append(Document(BytesIO(raw)))
                    raise Captured

                for order, spacing in (("1","0"), ("1","1"), ("0","1")):
                    flags = {
                        "CIKGULAJU_RPH_ORDER_KP2027_"+suffix: order,
                        "CIKGULAJU_RPH_LINE_SPACING_KP2027_"+suffix: spacing,
                    }
                    with patch.dict(os.environ, flags), patch.object(
                            module.rpt_word_master_remote, "convert", side_effect=capture):
                        with self.assertRaises(Captured):
                            module.render_pair(1, {})
                old, new, disabled = word
                self.assertEqual([len(t.rows) for t in old.tables], [9, 3, 3])
                self.assertNotEqual([len(t.rows) for t in disabled.tables], [9, 3, 3])
                self.assertEqual(old.element.xpath(".//w:t/text()"), new.element.xpath(".//w:t/text()"))
                self.assertEqual([p._p.xml for p in old.paragraphs], [p._p.xml for p in new.paragraphs])
                for a,b in zip(old.tables,new.tables,strict=True):
                    self.assertEqual(a._tbl.tblPr.xml, b._tbl.tblPr.xml)
                    if rtl:
                        self.assertIsNotNone(b._tbl.tblPr.find(qn("w:bidiVisual")))
                    for p in b._tbl.iter(qn("w:p")):
                        if any((x.text or "").strip() for x in p.iter(qn("w:t"))):
                            self.assertEqual(p.pPr.spacing.get(qn("w:line")), "336")
                            self.assertEqual(p.pPr.spacing.get(qn("w:lineRule")), "auto")


if __name__ == "__main__":
    unittest.main()
