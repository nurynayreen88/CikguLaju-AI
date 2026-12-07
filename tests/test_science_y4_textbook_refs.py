import copy
import os
import unittest
from unittest.mock import patch
from web import science_y4_textbook_refs as b


class ReferenceAudit(unittest.TestCase):
    def test_every_proposal_preserves_choice_and_original_refs(self):
        rows=[{"value":r["id"],"label":"PdP 51 • "+r["title"],"origin_unit":r["unit_token"]}
              for r in b._bank().values()]
        orig=copy.deepcopy(rows)
        rows.append({"value":"ST4-PDP-085","textbook_ref":"Buku Teks m/s 16–19"})
        with patch.dict(os.environ,{b.FLAG:"0"}):
            self.assertIs(b.add_references(4,"SCIENCE","ordinary",rows),rows)
        with patch.dict(os.environ,{b.FLAG:"1"}):
            for scope in [(3,"SCIENCE","ordinary"),(4,"SCIENCE_DLP","ordinary"),(4,"SCIENCE","5P")]:
                self.assertIs(b.add_references(*scope,rows),rows)
            got=b.add_references(4,"SCIENCE","ordinary",rows)
            self.assertEqual(rows[:-1],orig)
            self.assertEqual(got[-1],rows[-1])
            self.assertEqual(sum("rujukan sokongan" in r["textbook_ref"] for r in got[:-1]),17)
            for source,final in zip(rows[:-1],got[:-1]):
                self.assertEqual({k:v for k,v in final.items() if k!="textbook_ref"},source)
                self.assertNotIn("science_copy_pages",final)
            for bad in [{"origin_unit":"u"+"0"*24},{"label":"PdP • changed"},{"textbook_ref":"Existing"}]:
                candidate={**rows[0],**bad}
                self.assertEqual(b.add_references(4,"SCIENCE","ordinary",[candidate]),[candidate])
