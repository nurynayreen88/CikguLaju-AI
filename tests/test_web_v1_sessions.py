import unittest

from web_v1_sessions import issue_session_ticket, verify_session_ticket

SECRET = "test-only-session-secret-with-at-least-32-chars"


class WebSessionTests(unittest.TestCase):
    def test_valid_session(self):
        ticket = issue_session_ticket(12345, SECRET, now=1800000000)
        self.assertEqual(verify_session_ticket(ticket, SECRET, now=1800000010), 12345)

    def test_tampered_user_id(self):
        ticket = issue_session_ticket(12345, SECRET, now=1800000000)
        self.assertIsNone(verify_session_ticket(ticket.replace(".12345.", ".99999."), SECRET, now=1800000010))

    def test_expired_session(self):
        ticket = issue_session_ticket(12345, SECRET, now=1800000000)
        self.assertIsNone(verify_session_ticket(ticket, SECRET, now=1800050000))

    def test_future_session(self):
        ticket = issue_session_ticket(12345, SECRET, now=1800000000)
        self.assertIsNone(verify_session_ticket(ticket, SECRET, now=1799999999))

    def test_wrong_secret(self):
        ticket = issue_session_ticket(12345, SECRET, now=1800000000)
        self.assertIsNone(verify_session_ticket(ticket, "another-test-secret-with-at-least-32-chars", now=1800000010))

    def test_short_secret_is_rejected(self):
        with self.assertRaises(ValueError):
            issue_session_ticket(12345, "short", now=1800000000)

    def test_remembered_session_valid_for_14_days_only(self):
        issued = 1800000000
        ticket = issue_session_ticket(8000000000000000003, SECRET, now=issued, remember=True)
        self.assertTrue(ticket.startswith("v2."))
        self.assertEqual(verify_session_ticket(ticket, SECRET, now=issued+8*86400),
                         8000000000000000003)
        self.assertEqual(verify_session_ticket(ticket, SECRET, now=issued+14*86400),
                         8000000000000000003)
        self.assertIsNone(verify_session_ticket(ticket, SECRET, now=issued+14*86400+1))

    def test_remembered_option_cannot_be_added_to_legacy_ticket(self):
        issued = 1800000000
        normal = issue_session_ticket(12345, SECRET, now=issued)
        self.assertTrue(normal.startswith("v1."))
        self.assertIsNone(verify_session_ticket(normal, SECRET, now=issued+86400))
        claimed_remembered = normal.replace("v1.", "v2.", 1).replace(
            ".12345.", ".12345.remember.", 1)
        self.assertIsNone(verify_session_ticket(claimed_remembered, SECRET, now=issued+5))

    def test_remembered_ticket_tampering_invalidates_signature(self):
        ticket = issue_session_ticket(12345, SECRET, now=1800000000, remember=True)
        self.assertIsNone(verify_session_ticket(ticket.replace(".12345.", ".67890."),
                                                 SECRET, now=1800000001))
        self.assertIsNone(verify_session_ticket(ticket.replace(".remember.", ".normal."),
                                                 SECRET, now=1800000001))
        self.assertIsNone(verify_session_ticket(ticket, SECRET, now=1800000001,
                                                ttl_seconds=0))
        self.assertIsNone(verify_session_ticket(ticket, SECRET, now=1800000001,
                                                ttl_seconds=True))
        self.assertEqual(verify_session_ticket(ticket, SECRET, now=1800000002,
                                               ttl_seconds=3), 12345)
        self.assertIsNone(verify_session_ticket(ticket, SECRET, now=1800000004,
                                                ttl_seconds=3))

    def test_remember_flag_must_be_real_boolean(self):
        with self.assertRaises(ValueError):
            issue_session_ticket(12345, SECRET, remember="true")
        with self.assertRaises(ValueError):
            issue_session_ticket(12345, SECRET, remember=1)


import hashlib, hmac, os, re, time, unittest
from unittest.mock import patch
from flask import Flask
import web_v1_backup_owner_routes as routes
import web_v1_backup_owner_bridge as bridge
from web_v1_backup_owner_bridge import ORIGIN
ENV={'CIKGULAJU_D1_OWNER_PILOT':'1','CIKGULAJU_WEB_ADMIN_IDS':'100','CIKGULAJU_WEB_BOT_USERNAME':'synthetic_bot','CIKGULAJU_WEB_BOT_TOKEN':'synthetic-token','CIKGULAJU_D1_AUTH_APP_SECRET':'a'*64}
class TestOwnerBrokerClient(unittest.TestCase):
    def test_broker_identifies_client_and_keeps_redirects_disabled(self):
        # No live request or real app secret.
        with patch.object(bridge,'build_opener') as build:
            opener=build.return_value
            response=opener.open.return_value.__enter__.return_value
            response.status=200
            response.read.return_value=b'false'
            self.assertIs(bridge.broker_call('authorize',{'session':'f'*64,'scope':'app-login'},ENV),False)
            handler=build.call_args.args[0]
            self.assertIsInstance(handler,bridge.NoRedirect)
            self.assertIsNone(handler.redirect_request(None,None,302,None,{},'https://other.invalid'))
            req=opener.open.call_args.args[0]
            self.assertEqual(req.full_url,bridge.BROKER+'/authorize')
            self.assertEqual(req.get_method(),'POST')
            self.assertEqual(req.get_header('User-agent'),'CikguLaju-AuthBridge/1.0 (+https://cikgulaju-web.onrender.com)')
            self.assertEqual(opener.open.call_args.kwargs,{'timeout':6})


class TestOwnerWeb(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__); self.app.register_blueprint(routes.bp)
        self.c=self.app.test_client()
    def test_disabled_default_and_ambiguous_admin(self):
        with patch.dict(os.environ,{},clear=True):self.assertEqual(self.c.get('/log-masuk-semula',base_url=ORIGIN).status_code,404)
        with patch.dict(os.environ,{**ENV,'CIKGULAJU_WEB_ADMIN_IDS':'100,200'},clear=True):self.assertEqual(self.c.get('/log-masuk-semula',base_url=ORIGIN).status_code,404)
    def test_owner_widget_csp_nonce_is_fresh_and_route_scoped(self):
        with patch.dict(os.environ,ENV,clear=True):
            first=self.c.get('/log-masuk-semula',base_url=ORIGIN)
            self.assertEqual(first.status_code,200)
            policy=first.headers['Content-Security-Policy']
            scripts=next(p.strip().split() for p in policy.split(';') if p.strip().startswith('script-src '))
            nonce=re.fullmatch(r"'nonce-([A-Za-z0-9_-]{43})'",scripts[1]).group(1)
            self.assertIn("'unsafe-eval'",scripts)
            self.assertNotIn("'unsafe-inline'",scripts)
            self.assertEqual(set(scripts[2:]),{"'unsafe-eval'","https://telegram.org","https://oauth.telegram.org"})
            self.assertEqual(first.data.count(('<script nonce="'+nonce+'">').encode('ascii')),1)
            self.assertNotIn(b'<script>',first.data)
            self.assertIn(b'src="https://telegram.org/js/telegram-widget.js?22"',first.data)
            self.assertIn(b'data-onauth="onTelegramAuth(user)"',first.data)
            csrf=self.c.get_cookie(routes.CSRF,domain='cikgulaju-web.onrender.com').value
            self.assertNotEqual(nonce,csrf)
            self.assertIn(("'X-CikguLaju-Challenge':'"+csrf+"'").encode('ascii'),first.data)
            second=self.c.get('/log-masuk-semula',base_url=ORIGIN)
            self.assertNotIn("'nonce-"+nonce+"'",second.headers['Content-Security-Policy'])
            self.assertEqual(second.headers['Cross-Origin-Opener-Policy'],'same-origin-allow-popups')
            self.assertEqual(second.headers['Cache-Control'],'no-store')
            self.assertIn("frame-ancestors 'none'",policy)
            self.assertIn("base-uri 'none'",policy)
            with patch.object(routes,'authorize',return_value=False):
                status=self.c.get('/log-masuk-semula/status',base_url=ORIGIN)
                self.assertEqual(status.status_code,401)
                self.assertNotIn("'unsafe-eval'",status.headers.get('Content-Security-Policy',''))
            callback=self.c.post('/log-masuk-semula/telegram',base_url=ORIGIN,json={})
            self.assertEqual(callback.status_code,403)
            self.assertNotIn("'unsafe-eval'",callback.headers.get('Content-Security-Policy',''))
    def test_owner_route_requires_bound_same_origin_challenge(self):
        with patch.dict(os.environ,ENV,clear=True),patch.object(routes,'login',return_value='a'*43) as login,patch.object(routes,'authorize',return_value=True):
            r=self.c.get('/log-masuk-semula',base_url=ORIGIN)
            self.assertEqual(r.status_code,200)
            self.assertIn(b'synthetic_bot',r.data)
            csrf=self.c.get_cookie(routes.CSRF,domain='cikgulaju-web.onrender.com').value
            self.assertEqual(self.c.post('/log-masuk-semula/telegram',base_url=ORIGIN,json={},headers={'Origin':'https://other.invalid','X-CikguLaju-Challenge':csrf}).status_code,403)
            self.assertEqual(self.c.post('/log-masuk-semula/telegram',base_url=ORIGIN,json={},headers={'Origin':ORIGIN,'X-CikguLaju-Challenge':'wrong'}).status_code,403)
            self.assertFalse(login.called)
            good=self.c.post('/log-masuk-semula/telegram',base_url=ORIGIN,json={'id':'100'},headers={'Origin':ORIGIN,'X-CikguLaju-Challenge':csrf})
            self.assertEqual(good.status_code,200)
            self.assertIn('HttpOnly',' '.join(good.headers.getlist('Set-Cookie')))
            self.assertNotIn('cikgulaju_web_v1_session',' '.join(good.headers.getlist('Set-Cookie')))
            self.assertEqual(self.c.get('/log-masuk-semula/status',base_url=ORIGIN).status_code,200)



if __name__ == "__main__":
    unittest.main()
