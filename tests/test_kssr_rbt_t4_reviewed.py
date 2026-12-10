import unittest
from unittest.mock import patch
from web import kssr_rbt_t4_reviewed as rbt

class ReviewedRBT(unittest.TestCase):
    def test_exact_scope_and_catalogue(self):
        with patch.object(rbt,"_rows",return_value=[{}]*8):
            self.assertTrue(rbt.ready(4))
            self.assertTrue(rbt.ready(5))
            self.assertTrue(rbt.ready(6))
            self.assertFalse(rbt.ready(3))
        items=[x for u in rbt.choices() for x in rbt.choices(u["value"])]
        self.assertEqual(len(items),32)
        self.assertEqual(len({x["value"] for x in items}),32)
        with self.assertRaises(rbt.NativeRPHUnavailable):
            rbt.selection("u99","001")

    def test_draft_or_error_keeps_legacy(self):
        with patch.object(rbt,"_rows",side_effect=lambda year:[{}]*8 if year==4 else []):
            self.assertTrue(rbt.ready(4))
            self.assertFalse(rbt.ready(5))
            self.assertFalse(rbt.ready(6))
        with patch.object(rbt,"_rows",side_effect=ValueError("mismatched pin")):
            self.assertFalse(rbt.ready(4))

    def test_wrong_subject_is_rejected_before_storage(self):
        with patch.object(rbt,"_rows") as rows:
            with self.assertRaises(rbt.NativeRPHUnavailable):
                rbt.document({"year":4,"subject":"MUZIK","source":rbt.SOURCE},"word")
            rows.assert_not_called()
