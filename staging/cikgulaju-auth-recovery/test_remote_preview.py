from types import SimpleNamespace
from unittest.mock import patch
import unittest
from werkzeug.security import generate_password_hash
from web_d1_pilot import create_d1_pilot
from preview_runtime import create_isolated_preview_from_env

STAGE='https://pilot.example.invalid'
BROKER='https://fictional-test-worker.example.workers.dev'
KEY='0'*64  # synthetic mock only
PASSWORD='synthetic-preview-only'
MAIL='owner-test@example.invalid'
def create(**kw):return create_d1_pilot(STAGE,BROKER,KEY,remote_preview_broker_origin=BROKER,**kw)
def send(c,route,**data):
    return c.post(route,base_url=STAGE,data=data,headers={'Origin':STAGE})
class SyntheticRemotePreviewTests(unittest.TestCase):
    def test_default_no_remote_browser_forms(self):
        c=create().test_client()
        assert c.get('/log-masuk-semula',base_url=STAGE).status_code==404
    def test_no_main_or_unapproved_transport(self):
        for origin, broker, fixture in [
            ('https://cikgulaju-web.onrender.com',BROKER,False),
            ('http://pilot.example.invalid',BROKER,False),
            (STAGE,'http://127.0.0.1',False),
            (STAGE,'https://other.example.invalid',False),
            (STAGE,BROKER,True),
        ]:
            with self.subTest(origin=origin,broker=broker,fixture=fixture):
                with self.assertRaises(ValueError):
                    create_d1_pilot(origin,broker,KEY,remote_preview=True,local_fixture=fixture,remote_preview_broker_origin=BROKER)

    def test_explicit_pilot_origin_required(self):
        with self.assertRaises(ValueError):
            create_d1_pilot(STAGE,BROKER,KEY,remote_preview=True)

    def test_preview_rejects_real_email_and_enrollment_before_network(self):
        c=create(remote_preview=True).test_client()
        with patch('web_d1_pilot.requests.post') as post:
            path='/pilot/tetapkan'
            assert c.get(path,base_url=STAGE).status_code==404
            assert send(c,path,code='a'*43,password=PASSWORD).status_code==404
            assert send(c,'/pilot/masuk',email='member@example.org',password=PASSWORD).status_code==401
            assert c.post('/pilot/masuk',base_url=STAGE,data={'email':MAIL,'password':PASSWORD}).status_code==403
            post.assert_not_called()
    def test_browser_to_https_broker_contract(self):
        c=create(remote_preview=True).test_client()
        assert b'Akaun rekaan sahaja' in c.get('/log-masuk-semula',base_url=STAGE).data
        mock_hash=generate_password_hash(PASSWORD)
        calls=[]
        def broker(endpoint,**kwargs):
            endpoint=endpoint.removeprefix(BROKER+'/')
            calls.append(endpoint)
            assert kwargs['allow_redirects'] is False and kwargs['headers']['Authorization']=='Bearer '+KEY
            if endpoint=='login':
                assert kwargs['json']['email']==MAIL
                value={'password_hash':mock_hash,'subject':'fictional','generation':0}
            elif endpoint=='session':
                assert kwargs['json']['subject']=='fictional'
                value=True
            elif endpoint=='authorize':
                value=kwargs['json']['scope']=='app-login'
            elif endpoint=='signout':
                value=True
            else:
                raise AssertionError(endpoint)
            return SimpleNamespace(status_code=200,json=lambda:value)
        with patch('web_d1_pilot.requests.post',side_effect=broker):
            r=send(c,'/pilot/masuk',email=MAIL,password=PASSWORD,preview='1')
            assert r.status_code==303 and r.headers['Location']=='/pilot/ruang-ujian'
            assert all(v in r.headers['Set-Cookie'] for v in ['Secure','HttpOnly','SameSite=Strict'])
            assert b'Anda sudah log masuk' in c.get(r.headers['Location'],base_url=STAGE).data
            assert c.get('/pilot/akses',base_url=STAGE).json=={'scopes':[]}
            assert send(c,'/pilot/keluar').status_code==204
            assert c.get('/pilot/akses',base_url=STAGE).status_code==401
        assert calls==['login','session','authorize','authorize','authorize','authorize','signout']

class PrivateRuntimeGateTests(unittest.TestCase):
    def settings(self):
        return {
            "CIKGULAJU_PILOT_MODE": "synthetic-preview",
            "CIKGULAJU_PILOT_ORIGIN": STAGE,
            "CIKGULAJU_PILOT_BROKER_ORIGIN": BROKER,
            "PILOT_BROKER_SECRET": "1" * 64,
            "CIKGULAJU_PILOT_OPERATOR_SECRET": "2" * 64,
        }

    def test_runtime_requires_opt_in_and_distinct_keys(self):
        for setting, bad in [
            ("CIKGULAJU_PILOT_MODE", ""),
            ("CIKGULAJU_PILOT_OPERATOR_SECRET", "1" * 64),
            ("CIKGULAJU_PILOT_OPERATOR_SECRET", "too-short"),
            ("PILOT_BROKER_SECRET", ""),
        ]:
            with self.subTest(setting=setting):
                with self.assertRaises(RuntimeError):
                    create_isolated_preview_from_env({**self.settings(), setting: bad})

    def test_operator_gate_and_transport(self):
        from werkzeug.test import Client
        from werkzeug.wrappers import Response
        app = create_isolated_preview_from_env(self.settings())
        client = Client(app, Response)
        route = "/log-masuk-semula"
        ok = ("pilot", "2" * 64)
        self.assertEqual(client.get(route, base_url=STAGE).status_code, 401)
        self.assertEqual(client.get(route, base_url=STAGE, auth=("pilot", "3" * 64)).status_code, 401)
        self.assertEqual(client.get(route, base_url="http://pilot.example.invalid", auth=ok,
                                    headers={"X-Forwarded-Proto":"https"}).status_code, 404)
        self.assertEqual(client.get(route, base_url="https://unrelated.example.invalid",
                                    auth=ok).status_code, 404)
        response = client.get(route, base_url=STAGE, auth=ok)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Akaun rekaan sahaja", response.data)
        self.assertEqual(response.headers.get("X-Robots-Tag"), "noindex, nofollow")



    def test_serves_operator_page_over_real_verified_tls(self):
        from pathlib import Path
        from subprocess import run
        from tempfile import TemporaryDirectory
        from threading import Thread
        from werkzeug.serving import make_server
        import requests

        with TemporaryDirectory() as root:
            cert, key = Path(root) / "localhost.pem", Path(root) / "localhost-key.pem"
            run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                 "-keyout", str(key), "-out", str(cert), "-days", "1", "-sha256",
                 "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"],
                capture_output=True, check=True, timeout=15)
            server = make_server("127.0.0.1", 0,
                                 create_isolated_preview_from_env(self.settings()),
                                 ssl_context=(str(cert), str(key)))
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"https://127.0.0.1:{server.server_port}/log-masuk-semula"
                with requests.Session() as browser:
                    browser.trust_env = False
                    headers = {"Host": "pilot.example.invalid"}
                    response = browser.get(url, verify=str(cert), timeout=3, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    response = browser.get(url, verify=str(cert), timeout=3, headers=headers,
                                           auth=("pilot", "2" * 64))
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("Akaun rekaan sahaja", response.text)
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()

if __name__ == "__main__":
    unittest.main()
