import unittest
from web.production_converter_preflight import run_serial_preflights, select_kp2027_probes
from types import SimpleNamespace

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

class TestBoundedKP2027Preflight(unittest.TestCase):
    def setUp(self):
        self.subjects={
            "pi":SimpleNamespace(APPROVED=range(1,49),released=lambda n:n<=4),
            "moral":SimpleNamespace(APPROVED=range(1,114),released=lambda n:n<=48),
        }
    def test_default_smoke_not_full_bank(self):
        self.assertEqual(select_kp2027_probes(self.subjects),
                         [("pi",(1,4),"smoke"),("moral",(1,48),"smoke")])
    def test_requested_batch_precedes_smoke(self):
        self.assertEqual(select_kp2027_probes(self.subjects,'{"moral":[60,49]}'),
                         [("moral",(49,60),"batch"),("pi",(1,4),"smoke")])
    def test_invalid_plan(self):
        for raw in ('{"moral":[114]}','{"pi":[true]}','{"pi":[5,5]}','{"unknown":[1]}','[]','{"pi":[]}','{"pi":'+str(list(range(1,26)))+'}'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):select_kp2027_probes(self.subjects,raw)
    def test_does_not_release_requested_lessons(self):
        select_kp2027_probes(self.subjects,'{"pi":[5,6]}')
        self.assertFalse(self.subjects["pi"].released(5))

if __name__=="__main__":
    unittest.main()
