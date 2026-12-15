import io
from collections import Counter
from unittest import TestCase
from unittest.mock import patch
from docx import Document
from web import rpt_kp27_existing_tidy as tidy
from web import kp2027_year1_rpt_revised_combined as bank

class TidyRPT(TestCase):
    def test_source_and_new_single_date_blocks(self):
        for subject,(num,count) in tidy.CODES.items():
            with self.subTest(subject=subject):
                raw=bank.document(subject,"docx")[0]
                before=Document(io.BytesIO(raw)).tables[0]
                after=Document(io.BytesIO(tidy._master(subject))).tables[0]
                self.assertEqual(len(after.rows),num+1)
                self.assertEqual([tuple(c.text for c in r.cells[1:]) for r in before.rows[1:]],
                                 [tuple(c.text for c in r.cells[1:]) for r in after.rows[1:]])
                self.assertEqual({int(r.cells[0].text) for r in after.rows[1:]},set(range(1,count+1)))
                self.assertTrue(any(c.xpath("./w:tcPr/w:vMerge") for c in after._tbl.xpath(".//w:tc")))
    def test_never_call_the_converter_for_out_of_scope_or_unconfigured(self):
        self.assertIsNone(tidy.document("matematik","pdf",("","","",None)))
        with patch("web.rpt_word_master_remote.configured",return_value=False):
            self.assertIsNone(tidy.document("pendidikan_islam","pdf",("","","",None)))
