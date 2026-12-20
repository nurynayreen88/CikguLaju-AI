import unittest
from unittest.mock import Mock, patch
from web_d1_pilot import create_d1_pilot, COOKIE

ORIGIN = "https://preview.example.invalid"
BROKER = "https://broker.example.invalid"
SECRET = "a"*64

class PilotScopeContractTest(unittest.TestCase):
    def test_entitlements_follow_the_real_broker_allowlist(self):
        for RAKAN in (True, False):
            with self.subTest(rakan=RAKAN):
                seen=[]
                def strict_broker(url, **kwargs):
                    self.assertEqual(url,BROKER+"/authorize")
                    self.assertFalse(kwargs["allow_redirects"])
                    self.assertEqual(kwargs["headers"]["Authorization"],"Bearer "+SECRET)
                    s=kwargs["json"]["scope"]
                    seen.append(s)
                    return Mock(status_code=200 if s in ("app-login","rakan-download") else 400,
                        json=Mock(return_value=True if s=="app-login" else RAKAN))
                with patch("web_d1_pilot.requests.post",side_effect=strict_broker):
                    c=create_d1_pilot(ORIGIN,BROKER,SECRET).test_client()
                    c.set_cookie(COOKIE,"b"*43,domain="preview.example.invalid")
                    result=c.get("/pilot/akses",base_url=ORIGIN)
                    self.assertEqual(result.status_code,200)
                    self.assertEqual(result.json,{"scopes":["rakan-download"] if RAKAN else []})
                    self.assertEqual(seen,["app-login","rakan-download"])

    def test_no_cookie_never_queries_the_broker(self):
        with patch("web_d1_pilot.requests.post") as broker:
            c=create_d1_pilot(ORIGIN,BROKER,SECRET).test_client()
            self.assertEqual(c.get("/pilot/akses",base_url=ORIGIN).status_code,401)
            broker.assert_not_called()

if __name__=="__main__":
    unittest.main()
