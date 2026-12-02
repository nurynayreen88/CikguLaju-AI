import unittest
from web.production_converter_preflight import run_serial_preflights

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

if __name__=="__main__":
    unittest.main()
