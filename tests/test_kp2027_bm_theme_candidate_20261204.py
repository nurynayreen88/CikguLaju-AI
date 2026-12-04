import unittest
from web import kp2027_bm_theme_candidate_20261204 as candidate
from web import kp2027_bm_rpt_aligned as bm

class TestThematicCandidate(unittest.TestCase):
    def test_catalogue_and_source_identity(self):
        items = candidate.candidate_catalogue()
        self.assertEqual([x["no"] for x in items], list(range(1,179)))
        self.assertEqual(len({x["unit"] for x in items}), 6)
        for theme, first, last, _ in candidate.SPECS:
            group = [x for x in items if x["theme_no"] == theme]
            self.assertEqual([x["no"] for x in group], list(range(first,last+1)))
            self.assertEqual({x["skill"] for x in group}, candidate.SKILLS)
        for item in items:
            n = item["no"]
            row = candidate.candidate_lesson(n)
            source = bm.lesson("A",n)
            for key in ("group","lesson","sk_code","sk","sp_code","sp","start","end","duration","source_page"):
                self.assertEqual(row[key], source[key])
            self.assertEqual((item["tajuk"],item["sp"]), (row["title"],row["sp_code"]))
            self.assertEqual(item["unit"],row["theme_label"])
            self.assertEqual(len(row["activities"]),3)
            self.assertNotEqual(row["closure"],source["closure"])
        self.assertEqual(len(bm.approved_source()["B"]),175)

    def test_returns_independent_copy(self):
        record = candidate.candidate_lesson(1)
        original = record["activities"][0]
        record["activities"][0] = "changed"
        self.assertEqual(candidate.candidate_lesson(1)["activities"][0],original)
        for invalid in (0,179,True,"1"):
            with self.assertRaises(bm.Unavailable):
                candidate.candidate_lesson(invalid)

if __name__ == "__main__":
    unittest.main()
