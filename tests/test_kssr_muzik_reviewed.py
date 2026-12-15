from unittest import TestCase
from unittest.mock import patch
from web import kssr_muzik_reviewed as m

class ReviewedMusic(TestCase):
    def test_exact_scope_and_total(self):
        with patch.object(m,"_rows",side_effect=lambda y:[{}]*9 if y==2 else []):
            self.assertTrue(m.ready(2))
            self.assertFalse(m.ready(3))
            self.assertFalse(m.ready(4))
            self.assertFalse(m.ready(7))
        for y in range(2,7):
            values=[x["value"] for u in m.choices(year=y) for x in m.choices(u["value"],y)]
            self.assertEqual(sorted(values),[f"{i:03d}" for i in range(1,36)])
            with self.assertRaises(m.NativeRPHUnavailable):
                m.selection("u99","001",y)
    def test_wrong_subject_is_rejected_before_storage(self):
        with patch.object(m,"_rows") as rows:
            with self.assertRaises(m.NativeRPHUnavailable):
                m.document({"year":2,"subject":"RBT","source":m.SOURCE},"word")
            rows.assert_not_called()
