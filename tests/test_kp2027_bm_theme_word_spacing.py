from io import BytesIO
import os
import unittest
from unittest.mock import patch
from docx import Document
from docx.oxml.ns import qn

from web.kp2027_bm_rph_web import _thematic_word


class ThemeBankLineSpacing(unittest.TestCase):
    def test_active_theme_word_preserves_all_text_and_structure(self):
        flag = "CIKGULAJU_RPH_LINE_SPACING_KP2027_BM_SK_THEME"
        for number in (1, 40, 89, 178):
            for fields in ({}, {"reflection_mode": "manual", "reflection": "Bimbing murid dalam kumpulan kecil."}):
                with patch.dict(os.environ, {flag: "0"}):
                    before = Document(BytesIO(_thematic_word(number, fields)))
                with patch.dict(os.environ, {flag: "1"}):
                    after = Document(BytesIO(_thematic_word(number, fields)))
                self.assertEqual(before.element.xpath(".//w:t/text()"), after.element.xpath(".//w:t/text()"))
                self.assertEqual([p._p.xml for p in before.paragraphs], [p._p.xml for p in after.paragraphs])
                self.assertEqual([len(t.rows) for t in after.tables], [1, 8, 3, 2])
                for table in after.tables:
                    for p in table._tbl.iter(qn("w:p")):
                        if any((n.text or "").strip() for n in p.iter(qn("w:t"))):
                            self.assertEqual(p.pPr.spacing.get(qn("w:line")), "360")
                            self.assertEqual(p.pPr.spacing.get(qn("w:lineRule")), "auto")


if __name__ == "__main__":
    unittest.main()
