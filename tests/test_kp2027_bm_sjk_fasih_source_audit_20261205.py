"""Fail-closed checks for the incomplete FASIH source audit (not a release bank)."""
import json
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "data/kp2027_bm_sjk_y1_fasih_source_audit_20261205.json"


class FasihSourceAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(SOURCE.read_text(encoding="utf-8"))

    def test_exact_printed_page_sequence_and_gaps(self):
        d = self.data
        bt = d["textbook_pages"]
        ba = d["activity_book_pages"]
        self.assertEqual([p["printed"] for p in bt], list(range(1, 83)))
        self.assertEqual([p["printed"] for p in ba], list(range(1, 77)))
        self.assertEqual([p["printed"] for p in bt if p["pdf"] is None], [28, 29, 66, 67])
        self.assertEqual(sum(p["pdf"] is not None for p in bt), 78)
        self.assertNotIn(21, [p["pdf"] for p in bt])
        self.assertNotIn(19, [p["pdf"] for p in ba])
        self.assertTrue(all(p["title"] and p["classification"] for p in ba))

    def test_all_66_anchors_are_unique_and_match_dk_skill(self):
        d = self.data
        bt = {p["printed"]: p for p in d["textbook_pages"]}
        ba = {p["printed"]: p for p in d["activity_book_pages"]}
        standards = d["dk"]["sp_by_skill"]
        anchors = d["lesson_anchor_candidates"]
        self.assertEqual(len(anchors), 66)
        self.assertEqual(len({a["bt_page"] for a in anchors}), 66)
        self.assertEqual({a["candidate_sp"] for a in anchors}, {s for codes in standards.values() for s in codes})
        for a in anchors:
            with self.subTest(page=a["bt_page"]):
                source = bt[a["bt_page"]]
                self.assertIsNotNone(source["pdf"])
                self.assertEqual(source["title"], a["title"])
                self.assertEqual(source["classification"], a["skill"])
                self.assertIn(a["candidate_sp"], standards[a["skill"]])
                self.assertTrue(all(ba[p]["chapter"] == a["chapter"] for p in a["ba_pages"]))
                self.assertTrue(all(bt[p]["chapter"] == a["chapter"] for p in a["additional_bt_pages"]))
                self.assertEqual(a["status"], "CANDIDATE_NOT_APPROVED")
        used_ba = {p for a in anchors for p in a["ba_pages"]}
        self.assertEqual(set(range(1, 76)) - used_ba, {27, 61, 62})

    def test_not_publishable(self):
        self.assertEqual(self.data["status"], "SOURCE_AUDIT_INCOMPLETE_NOT_RELEASEABLE")
        self.assertEqual(len(self.data["chapters"]), 16)


if __name__ == "__main__":
    unittest.main()
