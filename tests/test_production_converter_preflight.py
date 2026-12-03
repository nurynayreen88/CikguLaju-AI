import unittest
from web.production_converter_preflight import run_serial_preflights, select_kp2027_probe_lessons

class TestSerialPreflights(unittest.TestCase):
    def test_order_and_failure_isolation(self):
        events=[]
        def moral():
            events.append("moral-start")
            events.append("moral-end")
        def english():
            events.append("english")
            raise TimeoutError("synthetic")
        def math():
            events.append("math")
        run_serial_preflights([("moral",moral),("english",english),("math",math)])
        self.assertEqual(events,["moral-start","moral-end","english","math"])

    def test_bounded_smoke_and_full_mode(self):
        for total in (113,151):
            bank=range(1,total+1)
            self.assertEqual(select_kp2027_probe_lessons(bank,full=False),[1,(total+1)//2,total])
            self.assertEqual(select_kp2027_probe_lessons(bank),list(bank))
        self.assertEqual(select_kp2027_probe_lessons([2],full=False),[2])
        self.assertEqual(select_kp2027_probe_lessons([8,2],full=False),[2,8])
        with self.assertRaises(ValueError):
            select_kp2027_probe_lessons([],full=False)

    def test_sample_never_claims_full_verification(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        for subject in ("pi","arabic","moral","english"):
            source=(root/"web"/f"kp2027_{subject}_y1_rph_web.py").read_text()
            probe=source.split("def check_production(",1)[1].split("def create_blueprint",1)[0]
            self.assertIn("full=True",probe)
            self.assertIn("select_kp2027_probe_lessons(APPROVED, full=full)",probe)
            self.assertIn("if full:",probe)
            self.assertIn("_SMOKE_PASS",probe)
            self.assertIn("_SMOKE_VERIFIED",probe)
            self.assertIn("_PILOT_VERIFIED",probe)
        startup=(root/"tools/run_web_production.py").read_text()
        self.assertIn('os.environ.get("CIKGULAJU_KP2027_FULL_PREFLIGHT") == "1"',startup)
        self.assertEqual(startup.count("full=_kp2027_full_preflight"),4)

if __name__=="__main__":
    unittest.main()
