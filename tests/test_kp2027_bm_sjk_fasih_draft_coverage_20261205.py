"""Structural and source-anchor audit for BM SJK FASIH draft lessons."""
import json
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
PREFIX = "kp2027_bm_sjk_y1_fasih_"
def read(kind):
    return json.loads((DATA / f"{PREFIX}{kind}_20261205.json").read_text(encoding="utf-8"))

class FasihDraftCoverage(unittest.TestCase):
    def test_all_visible_anchors_only(self):
        src = read("source_audit")
        drafts = [read(k) for k in ("rph_candidates_bermain", "rph_candidates_tema1_3", "rph_candidates_tema4_6")]
        rows = [r for d in drafts for r in d["records"]]
        anchors = {r["bt_page"]: r for r in src["lesson_anchor_candidates"]}
        self.assertEqual(len(rows), 66)
        self.assertEqual(len({r["record_id"] for r in rows}), 66)
        self.assertEqual({r["textbook_pages"][0] for r in rows}, set(anchors))
        self.assertEqual(len({r["standard_code"] for r in rows}), 26)
        self.assertEqual([len(d["records"]) for d in drafts], [17, 25, 24])
        missing = set(src["textbook"]["missing_printed"])
        for r in rows:
            with self.subTest(record=r["record_id"]):
                a = anchors[r["textbook_pages"][0]]
                self.assertFalse(set(r["textbook_pages"]) & missing)
                self.assertEqual((r["title"], r["subtopic"], r["standard_code"], r["skill"]), (a["title"], a["chapter"], a["candidate_sp"], a["skill"]))
                self.assertEqual(r["activity_book_pages"], a["ba_pages"])
                self.assertEqual(r["status"], "DRAF_SEMAKAN_AKADEMIK")
                self.assertEqual(len(r["activities"]), 3)
                self.assertTrue(all(s["title"] and s["step"] for s in r["activities"]))
                self.assertIn(r["success_criteria"], r["reflection"])
                for key in ("objective", "induction", "closure", "assessment", "remedial", "enrichment", "bbm", "emk", "pak21"):
                    self.assertTrue(r[key], key)
        for d in drafts:
            self.assertEqual(d["status"], "DRAFT_NOT_RELEASEABLE")
if __name__ == "__main__":
    unittest.main()
