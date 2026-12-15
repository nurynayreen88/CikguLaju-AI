from io import BytesIO
import os
from unittest.mock import patch
from docx.oxml.ns import qn
import unittest
from docx import Document
from web.kp2027_math_sjkc_y1 import inventory, word_builder
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from web.kp2027_math_sjkc_bm_layout import word_master

class MathSJKCBMLayoutTest(unittest.TestCase):
    def test_locked_bank_and_bm_geometry(self):
        bank=inventory()
        self.assertEqual(len(bank),125)
        for n,row in bank.items():
            original=BytesIO()
            word_builder().rph_word(row,original)
            fields={"teacher_class":"1 Cemerlang","reflection_mode":"manual",
                    "reflection":"Semak semula keseimbangan.\nBerikan panduan ringkas."}
            master=word_master(original.getvalue(),row,parse_teacher_fields(fields))
            d=Document(BytesIO(master))
            def clean(x):return " ".join(x.split())
            txt=clean(" ".join(d.element.xpath(".//w:t/text()")))
            self.assertEqual([len(t.rows) for t in d.tables],[1,8,3,2],n)
            self.assertIn("1 Cemerlang",d.tables[0].cell(0,1).text,n)
            self.assertEqual(d.tables[-1].cell(1,1).text,fields["reflection"],n)
            self.assertEqual(d.tables[1].rows[-1].cells[0].text,"Pentaksiran / PBD",n)
            for key in ("objective","success_criteria","bbm"):
                self.assertIn(clean(row[key]),txt,(n,key))
            self.assertIn("hlm. "+row["textbook_pages"],txt,n)
            for sp in row["standards"]:
                self.assertIn(clean(sp["code"]+" "+sp["text"]),txt,n)

    def test_spacing_keeps_table_contents_and_spacing_between_tables(self):
        lesson = next(iter(inventory().values()))
        raw = BytesIO()
        word_builder().rph_word(lesson, raw)
        fields = parse_teacher_fields({})
        with patch.dict(os.environ, {"CIKGULAJU_RPH_LINE_SPACING_KP2027_MATH_SJKC": "0"}):
            before = Document(BytesIO(word_master(raw.getvalue(), lesson, fields)))
        with patch.dict(os.environ, {"CIKGULAJU_RPH_LINE_SPACING_KP2027_MATH_SJKC": "1"}):
            after = Document(BytesIO(word_master(raw.getvalue(), lesson, fields)))
        self.assertEqual([p._p.xml for p in before.paragraphs], [p._p.xml for p in after.paragraphs])
        self.assertEqual(before.element.xpath(".//w:t/text()"), after.element.xpath(".//w:t/text()"))
        for table in after.tables:
            for paragraph in table._tbl.iter(qn("w:p")):
                if any((node.text or "").strip() for node in paragraph.iter(qn("w:t"))):
                    self.assertEqual(paragraph.pPr.spacing.get(qn("w:line")), "276")
                    self.assertEqual(paragraph.pPr.spacing.get(qn("w:lineRule")), "auto")

if __name__=="__main__":
    unittest.main()
