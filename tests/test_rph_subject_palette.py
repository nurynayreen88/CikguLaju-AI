import os
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from web import rph_subject_palette as colors


def fixture():
    document = b"""<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:pPr><w:shd w:fill="E9F2FB"/></w:pPr><w:r><w:rPr><w:b/><w:color w:val="123ABC"/></w:rPr><w:t>E9F2FB</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:tcPr><w:shd w:fill="e9f2fb"/></w:tcPr><w:p/></w:tc><w:tc><w:tcPr><w:shd w:val="clear" w:fill="F7F9FC"/></w:tcPr><w:p/></w:tc><w:tc><w:tcPr><w:shd w:fill="E9F2FB" w:themeFill="accent2"/></w:tcPr><w:p/></w:tc></w:tr></w:tbl></w:body></w:document>"""
    out=BytesIO()
    with ZipFile(out,'w') as z:
        z.writestr('word/document.xml',document)
        z.writestr('word/styles.xml',b'untouched')
    return out.getvalue(),document


class TestSubjectPalette(unittest.TestCase):
    def test_subject_is_independent_of_year_and_school_stream(self):
        for aliases in (
            ("BM","BAHASA_MELAYU_PPKI","Bahasa Melayu SJKC"),
            ("ENGLISH","Bahasa Inggeris SJKT","BAHASA_INGGERIS_PPKI"),
            ("MATH","DLP_MATH","MATEMATIK_PPKI","Matematik SJKC"),
            ("SAINS","DLP_SCIENCE","SCIENCE_DLP"), 
            ("ALAM","Alam dan Manusia SJKC"),
        ):
            self.assertEqual(1,len(set(map(colors.subject_color,aliases))))
            self.assertIsNotNone(colors.subject_color(aliases[0]))
        self.assertEqual("E7EFF7",colors.subject_color("BM"))
        self.assertEqual(len(colors.SUBJECT_COLORS),len(set(colors.SUBJECT_COLORS.values())))

    def test_only_reviewed_direct_cell_shading_changes(self):
        data,base=fixture()
        with patch.dict(os.environ,{colors.FLAG:"1"}):
            result=colors.recolor_rph(data,"BAHASA_INGGERIS_PPKI",("E9F2FB",))
            self.assertEqual(result,colors.recolor_rph(result,"ENGLISH",("E9F2FB",)))
            self.assertIs(data,colors.recolor_rph(data,"UNREVIEWED SUBJECT",("E9F2FB",)))
        with ZipFile(BytesIO(result)) as z:
            self.assertEqual(base.replace(b'w:fill="e9f2fb"',b'w:fill="DDF1EF"'),z.read('word/document.xml'))
            self.assertEqual(b'untouched',z.read('word/styles.xml'))

    def test_rollout_disabled_by_default(self):
        data,_=fixture()
        with patch.dict(os.environ,{colors.FLAG:""}):
            self.assertIs(data,colors.recolor_rph(data,"ENGLISH",("E9F2FB",)))

    def test_rolled_out_only_for_exact_production_service_and_branch(self):
        with patch.dict(os.environ, {
            "RENDER_SERVICE_ID":"srv-dbm5go8u01pc738f40cg",
            "RENDER_GIT_BRANCH":"production/cikgulaju-web-20261105",
        }, clear=True):
            self.assertTrue(colors.enabled())
            with patch.dict(os.environ, {colors.FLAG:"0"}):
                self.assertFalse(colors.enabled())
            with patch.dict(os.environ, {"RENDER_GIT_BRANCH":"preview"}):
                self.assertFalse(colors.enabled())
            with patch.dict(os.environ, {"RENDER_SERVICE_ID":"srv-staging"}):
                self.assertFalse(colors.enabled())
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(colors.enabled())
