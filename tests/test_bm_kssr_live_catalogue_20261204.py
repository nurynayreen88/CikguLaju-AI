import unittest
from tools.audit_bm_kssr_live_catalogue_20261204 import inspect_year, number, identity_status, reference_identities

class Source:
    def list_bm_themes(self,y):return [{"value":"t"}]
    def list_bm_units(self,y,t):return [{"value":"u"}]
    def list_bm_topics(self,y,t,u):return [{"value":"a"},{"value":"b"},{"value":"empty"}]
    def list_bm_pdps(self,y,t,u,p):
        return {"a":[{"value":"k1","label":"PdP 001 — A","skill":"Membaca"},
                     {"value":"k2","pdp_no":2,"skill_focus":"Menulis"}],
                "b":[{"value":"k1","pdp_no":1},
                     {"value":"k3","sequence_no":2},
                     {"value":"k4","label":"No number"},
                     {"value":"k5","lesson_no":170,"kemahiran":"Bertutur"}],
                "empty":[]}[p]

class AuditTests(unittest.TestCase):
    def test_reference_comparison_not_release(self):
        r=inspect_year(Source(),2,pace=0)
        self.assertEqual(r["reference_rpt_count"],164)
        self.assertEqual(r["unique_source_tokens"],5)
        self.assertEqual(r["numbered"],4)
        self.assertEqual(r["unnumbered"],1)
        self.assertEqual(r["duplicate_source_tokens"],1)
        self.assertEqual(r["duplicate_numbers"],[2])
        self.assertEqual(r["empty_topics"],1)
        self.assertEqual(r["missing_skill_metadata"],2)
        self.assertEqual(r["numbers_outside_reference"],[170])
        self.assertEqual(r["missing_reference_numbers"],list(range(3,165)))
        self.assertEqual(r["api_calls"],6)
        self.assertFalse(r["download_verified"])

    def test_reference_identity_and_mismatch(self):
        refs=reference_identities()
        self.assertEqual(len(refs),164)
        ref=refs[1]
        theme={"label":"Tema 1: Kekeluargaan"}
        unit={"label":"Unit 1: Hari Minggu dengan Keluarga"}
        row={"label":"PdP 001 — Ceria Pagi"}
        self.assertEqual(identity_status(ref,theme,unit,{},row)[0],"MATCH_METADATA")
        self.assertEqual(identity_status(ref,theme,unit,{},{"label":"PdP 001 — Tajuk lain"})[0],"REVIEW_REQUIRED")
        self.assertEqual(identity_status(ref,theme,{"label":"Unit 2: Tajuk lain"},{},row)[0],"REVIEW_REQUIRED")
        self.assertEqual(identity_status(ref,{},unit,{},row)[0],"REVIEW_REQUIRED")
        self.assertEqual(identity_status(ref,theme,unit,{"label":"Ceria Pagi"},{"label":"PdP 010 — Mendengar"})[0],"MATCH_METADATA")
        class Reordered:
            def list_bm_themes(self,y):return [dict(theme,value="t")]
            def list_bm_units(self,y,t):return [dict(unit,value="u")]
            def list_bm_topics(self,y,t,u):return [{"label":"Ceria Pagi","value":"p"}]
            def list_bm_pdps(self,y,t,u,p):return [{"label":"PdP 010 — Mendengar","value":"k","skill":"Mendengar"}]
        cross=inspect_year(Reordered(),2,pace=0,reference=refs)
        self.assertEqual(cross["identity_matches"],0)
        self.assertEqual(cross["identity_comparison"][0]["candidate_reference_pdps"],[1,2])
        self.assertEqual(cross["identity_comparison"][0]["cross_number_status"],"AMBIGUOUS")
        self.assertFalse(cross["download_verified"])
        result=inspect_year(Source(),2,pace=0,reference=refs)
        self.assertEqual(result["identity_matches"],0)
        self.assertEqual(len(result["identity_comparison"]),4)
        self.assertEqual(result["identity_comparison"][-1]["status"],"OUTSIDE_REFERENCE")
        self.assertFalse(result["download_verified"])

    def test_limits_and_numbering(self):
        with self.assertRaises(RuntimeError):
            inspect_year(Source(),2,max_calls=2,pace=0)
        self.assertIsNone(number({"pdp_no":True}))
        self.assertEqual(number({"label":"PdP 009 — Tajuk"}),9)

if __name__=="__main__":
    unittest.main()
