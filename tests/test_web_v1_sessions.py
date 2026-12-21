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
            self.assertIn(b"location.href='/menu/panduan'",r.data)
            csrf=self.c.get_cookie(routes.CSRF,domain='cikgulaju-web.onrender.com').value
            self.assertEqual(self.c.post('/log-masuk-semula/telegram',base_url=ORIGIN,json={},headers={'Origin':'https://other.invalid','X-CikguLaju-Challenge':csrf}).status_code,403)
            self.assertEqual(self.c.post('/log-masuk-semula/telegram',base_url=ORIGIN,json={},headers={'Origin':ORIGIN,'X-CikguLaju-Challenge':'wrong'}).status_code,403)
            self.assertFalse(login.called)
            good=self.c.post('/log-masuk-semula/telegram',base_url=ORIGIN,json={'id':'100'},headers={'Origin':ORIGIN,'X-CikguLaju-Challenge':csrf})
            self.assertEqual(good.status_code,200)
            self.assertIn('HttpOnly',' '.join(good.headers.getlist('Set-Cookie')))
            self.assertNotIn('cikgulaju_web_v1_session',' '.join(good.headers.getlist('Set-Cookie')))
            self.assertEqual(self.c.get('/log-masuk-semula/status',base_url=ORIGIN).status_code,200)



class TestBackupOwnerMainIntegration(unittest.TestCase):
    """The pilot does not become a substitute account or entitlement adapter."""
    def setUp(self):
        import web_v1_backup_main_owner as main
        self.main=main
        self.env={**ENV,"CIKGULAJU_D1_OWNER_MAIN_PILOT":"1","CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"0"}
        self.ticket="t"*43
        self.digest=hashlib.sha256(self.ticket.encode("ascii")).hexdigest()
        self.app=Flask(__name__)
        # Mirror the deployed order: preview assigns its actual shared policy,
        # production's later registration only sets a default (Flask reverse order).
        @self.app.after_request
        def preview_policy(response):
            response.headers["Referrer-Policy"]=main.preview_referrer_policy(routes.request.blueprint)
            return response
        @self.app.after_request
        def production_policy(response):
            response.headers.setdefault("Referrer-Policy","strict-origin-when-cross-origin")
            return response
        @self.app.get("/", endpoint="preview")
        def preview():
            if main.context_enabled(os.environ):
                from pathlib import Path
                return (Path(__file__).resolve().parents[1] / 'web_v1_static_preview' / 'index.html').read_text(encoding='utf-8')
            return '<!doctype html><html><body><p>Portal asal</p></body></html>'
        @self.app.get("/menu/<name>")
        def menu(name):
            return self.app.view_functions["preview"]()
        @self.app.get("/legacy-protected")
        def protected():
            # Existing normal route would require its own verified signed ticket.
            from web_v1_sessions import verify_session_ticket
            uid=verify_session_ticket(routes.request.cookies.get("cikgulaju_web_v1_session"),SECRET)
            return ("legacy protected",200) if uid else ("",401)
        self.app.register_blueprint(routes.bp)
        main.install(self.app)
        self.client=self.app.test_client()
        self.client.set_cookie(main.COOKIE,self.ticket,domain="cikgulaju-web.onrender.com",secure=True)
        self.status=main.ROOT+"/session"
        self.logout=main.ROOT+"/logout"

    def test_main_owner_flag_explicitly_closed_and_public_shell_unchanged(self):
        with patch.dict(os.environ,{**ENV,"CIKGULAJU_D1_OWNER_MAIN_PILOT":"0"},clear=True),patch.object(self.main,"broker_call") as call:
            response=self.client.get("/",base_url=ORIGIN)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.data,b'<!doctype html><html><body><p>Portal asal</p></body></html>')
            self.assertEqual(self.client.get(self.status,base_url=ORIGIN).status_code,404)
            self.assertFalse(call.called)
        public=self.app.test_client()
        with patch.dict(os.environ,self.env,clear=True),patch.object(self.main,"broker_call") as call:
            self.assertNotIn(b'backup-owner-main-status',public.get("/",base_url=ORIGIN).data)
            self.assertEqual(public.get(self.status,base_url=ORIGIN).status_code,401)
            self.assertFalse(call.called)

    def test_owner_d1_proof_on_same_main_and_menu_shell_never_grants_legacy_access(self):
        with patch.dict(os.environ,self.env,clear=True),patch.object(self.main,"broker_call",return_value={"subject":"100"}) as call:
            for path in ("/","/menu/panduan"):
                response=self.client.get(path,base_url=ORIGIN)
                self.assertIn(b'Portal asal',response.data)
                self.assertIn(b'Sesi sandaran pemilik disahkan',response.data)
                self.assertIn(b'Log keluar sesi sandaran',response.data)
                self.assertNotIn('cikgulaju_web_v1_session',' '.join(response.headers.getlist('Set-Cookie')))
                self.assertEqual(response.headers["Cache-Control"],"no-store, private")
            response=self.client.get(self.status,base_url=ORIGIN)
            self.assertEqual(response.status_code,200)
            snapshot=response.get_json()
            self.assertTrue(snapshot["authenticated"])
            self.assertTrue(snapshot["main_shell_only"])
            self.assertFalse(snapshot["legacy_account_session_issued"])
            self.assertFalse(snapshot["rakan_download_available"])
            self.assertFalse(snapshot["subscription_download_available"])
            self.assertFalse(snapshot["zip_quota_verified"])
            self.assertIsNone(snapshot["zip_daily_remaining"])
            self.assertNotIn("subject",snapshot)
            self.assertNotIn("telegram_user_id",snapshot)
            self.assertNotIn("email",snapshot)
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)
            for call_arg in call.call_args_list:
                self.assertEqual(call_arg.args[:2],("authorize",{"session":self.digest,"scope":"app-login"}))

    def test_revoked_wrong_owner_broker_outage_no_fallback(self):
        with patch.dict(os.environ,self.env,clear=True):
            for result in (False,{"subject":"200"},None,{"subject":100}):
                with self.subTest(result=result),patch.object(self.main,"broker_call",return_value=result):
                    status=self.client.get(self.status,base_url=ORIGIN)
                    self.assertIn(status.status_code,(401,503))
                    self.assertFalse(status.get_json()["authenticated"])
                    self.assertNotIn(b'Sesi sandaran pemilik disahkan',self.client.get("/",base_url=ORIGIN).data)
            with patch.object(self.main,"broker_call",side_effect=OSError):
                self.assertEqual(self.client.get(self.status,base_url=ORIGIN).status_code,503)
                response=self.client.get("/",base_url=ORIGIN)
                self.assertIn(b'backup-owner-main-unavailable',response.data)
                self.assertNotIn(b'Sesi sandaran pemilik disahkan',response.data)
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)

    def test_signout_csrf_revoke_and_replay_denied(self):
        active=True
        def broker(op,data,env):
            nonlocal active
            self.assertEqual(data["session"],self.digest)
            if op=="authorize":
                self.assertEqual(data["scope"],"app-login")
                return {"subject":"100"} if active else False
            self.assertEqual(op,"signout")
            active=False
            return True
        with patch.dict(os.environ,self.env,clear=True),patch.object(self.main,"broker_call",side_effect=broker) as call:
            self.client.get("/",base_url=ORIGIN)
            csrf=self.client.get_cookie(self.main.SIGNOUT_CSRF,domain="cikgulaju-web.onrender.com").value
            initial_calls=call.call_count
            for origin,value in (("https://other.invalid",csrf),(ORIGIN,"wrong")):
                response=self.client.post(self.logout,base_url=ORIGIN,data={"csrf":value},headers={"Origin":origin})
                self.assertEqual(response.status_code,403)
            self.assertEqual(call.call_count,initial_calls)
            response=self.client.post(self.logout,base_url=ORIGIN,data={"csrf":csrf},headers={"Origin":ORIGIN})
            self.assertEqual(response.status_code,303)
            self.assertEqual(response.headers["Location"],"/")
            self.assertFalse(active)
            self.assertIsNone(self.client.get_cookie(self.main.COOKIE,domain="cikgulaju-web.onrender.com"))
            self.assertIsNone(self.client.get_cookie(self.main.SIGNOUT_CSRF,domain="cikgulaju-web.onrender.com"))
            # Replay stolen former ticket cannot pass broker after signout.
            self.client.set_cookie(self.main.COOKIE,self.ticket,domain="cikgulaju-web.onrender.com",secure=True)
            self.assertEqual(self.client.get(self.status,base_url=ORIGIN).status_code,401)

    def test_signout_not_claimed_when_broker_still_authorizes(self):
        with patch.dict(os.environ,self.env,clear=True),patch.object(self.main,"broker_call",return_value={"subject":"100"}):
            self.client.get("/",base_url=ORIGIN)
            csrf=self.client.get_cookie(self.main.SIGNOUT_CSRF,domain="cikgulaju-web.onrender.com").value
            result=self.client.post(self.logout,base_url=ORIGIN,data={"csrf":csrf},headers={"Origin":ORIGIN})
            self.assertEqual(result.status_code,503)
            self.assertIsNotNone(self.client.get_cookie(self.main.COOKIE,domain="cikgulaju-web.onrender.com"))


    def test_owner_context_uses_existing_same_web_and_redacts_identity(self):
        env={**self.env,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"1"}
        good={"subject":"100","rakan_pembangun":True,"subscription_known":True,
              "subscription_expires_at":None,"subscription_active":False,
              "free_remaining":7,"zip_daily_remaining":None}
        with patch.dict(os.environ,env,clear=True),patch.object(self.main,"broker_call",return_value=good) as call:
            public=self.app.test_client()
            self.assertEqual(public.get(self.status,base_url=ORIGIN).status_code,401)
            self.assertFalse(call.called)
            response=self.client.get(self.status,base_url=ORIGIN)
            self.assertEqual(response.status_code,200)
            got=response.get_json()
            self.assertTrue(got["account_context_verified"])
            self.assertTrue(got["rakan_pembangun"])
            self.assertEqual(got["free_remaining"],7)
            self.assertFalse(got["rakan_download_available"])
            self.assertIsNone(got["zip_daily_remaining"])
            self.assertNotIn("subject",got)
            self.assertNotIn("session",got)
            self.assertEqual(response.headers["Cache-Control"],"no-store, private")
            shell=self.client.get("/",base_url=ORIGIN)
            self.assertIn(b'id="workspace" class="panel"',shell.data)
            self.assertIn(b'Panduan Penggunaan',shell.data)
            self.assertNotIn(b'<script',shell.data)
            self.assertNotIn(b'/api/auth/telegram/session',shell.data)
            self.assertNotIn(b'href="/menu/pusat-admin"',shell.data)
            self.assertIn("form-action 'self'",shell.headers["Content-Security-Policy"])
            profile=self.client.get("/menu/profil",base_url=ORIGIN)
            self.assertIn(b'Rakan Pembangun',profile.data)
            self.assertIn(b'Belum disahkan',profile.data)
            catalogue=self.client.get("/menu/set-zip-rph",base_url=ORIGIN)
            self.assertIn(b'Bright Minds',catalogue.data)
            self.assertIn(b'Belum diaktifkan',catalogue.data)
            self.assertNotIn(b'<script',catalogue.data)
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)
            for invoked in call.call_args_list:
                self.assertEqual(invoked.args[:2],("account-context",{"session":self.digest}))
        for result,status in ((False,401),({**good,"subject":"200"},503),
                              ({**good,"zip_daily_remaining":5},503),
                              ({**good,"free_remaining":True},503)):
            with patch.dict(os.environ,env,clear=True),patch.object(self.main,"broker_call",return_value=result) as call:
                self.assertEqual(self.client.get(self.status,base_url=ORIGIN).status_code,status)
                self.assertEqual(call.call_count,1)
                self.assertEqual(call.call_args.args[:2],("account-context",{"session":self.digest}))



    def test_existing_owner_opt_in_defaults_to_context_and_explicit_overrides(self):
        good={"subject":"100","rakan_pembangun":True,"subscription_known":True,
              "subscription_expires_at":None,"subscription_active":False,
              "free_remaining":7,"zip_daily_remaining":None}
        # Legacy owner pilot was the only flag configured in production.
        # The optional flags need not be added; the main stage and context
        # defaults are still conditional on the existing owner-only opt-in.
        self.assertNotIn("CIKGULAJU_D1_OWNER_MAIN_PILOT",ENV)
        self.assertNotIn("CIKGULAJU_D1_OWNER_CONTEXT_PILOT",ENV)
        with patch.dict(os.environ,ENV,clear=True),patch.object(self.main,"broker_call",return_value=good) as call:
            self.assertTrue(self.main.enabled(os.environ))
            self.assertTrue(self.main.context_enabled(os.environ))
            response=self.client.get(self.status,base_url=ORIGIN)
            self.assertEqual(response.status_code,200)
            self.assertTrue(response.get_json()["account_context_verified"])
            self.assertFalse(response.get_json()["rakan_download_available"])
            self.assertIsNone(response.get_json()["zip_daily_remaining"])
            self.assertEqual(call.call_args.args[:2],("account-context",{"session":self.digest}))
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)
        for override in ({"CIKGULAJU_D1_OWNER_PILOT":"0"},
                         {"CIKGULAJU_D1_OWNER_MAIN_PILOT":"0"},
                         {"CIKGULAJU_D1_OWNER_MAIN_PILOT":""}):
            with patch.dict(os.environ,{**ENV,**override},clear=True),patch.object(self.main,"broker_call") as call:
                self.assertEqual(self.client.get(self.status,base_url=ORIGIN).status_code,404)
                self.assertFalse(call.called)
        with patch.dict(os.environ,{**ENV,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"0"},clear=True),patch.object(self.main,"broker_call",return_value={"subject":"100"}) as call:
            response=self.client.get(self.status,base_url=ORIGIN)
            self.assertEqual(response.status_code,200)
            self.assertNotIn("account_context_verified",response.get_json())
            self.assertEqual(call.call_args.args[:2],("authorize",{"session":self.digest,"scope":"app-login"}))



    def test_d1_owner_real_local_catalogue_without_legacy_api_or_download(self):
        from web_v1_backup_owner_catalogue import load_bank
        load_bank.cache_clear()
        env={**self.env,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"1",
             "CIKGULAJU_KP2027_ENGLISH_Y1_V2_ENABLED":"1"}
        good={"subject":"100","rakan_pembangun":True,"subscription_known":True,
              "subscription_expires_at":None,"subscription_active":False,
              "free_remaining":7,"zip_daily_remaining":None}
        with patch.dict(os.environ,env,clear=True),patch.object(self.main,"broker_call",return_value=good) as call:
            page=self.client.get("/menu/sediakan-rph",base_url=ORIGIN)
            self.assertEqual(page.status_code,200)
            self.assertIn(b'id="view-backup-rph"',page.data)
            self.assertIn(b'name="curriculum"',page.data)
            self.assertNotIn(b'name="bank"',page.data)
            stage=self.client.get("/menu/sediakan-rph",base_url=ORIGIN,query_string={
                "curriculum":"kp2027","stream":"sk","subject":"ENGLISH","year":"1"})
            self.assertEqual(stage.status_code,200)
            self.assertIn(b'name="version"',stage.data)
            self.assertIn(b'Bright Minds',stage.data)
            choice=self.client.get("/menu/sediakan-rph",base_url=ORIGIN,query_string={
                "bank":"kp27-en-y1-bright","unit":"Unit 1: Hello, Friends!","lesson":"1"})
            self.assertEqual(choice.status_code,200)
            self.assertIn(b'150 PdP',choice.data)
            self.assertIn(b'Hello and good morning',choice.data)
            self.assertIn(b'2.2.1',choice.data)
            self.assertIn(b'disabled>Muat turun Word',choice.data)
            self.assertNotIn(b'<script',choice.data)
            self.assertNotIn(b'/api/auth/telegram/session',choice.data)
            bad=self.client.get("/menu/sediakan-rph",base_url=ORIGIN,query_string={
                "bank":"kp27-en-y1-bright","unit":"Unit 1: Hello, Friends!","lesson":"150"})
            self.assertIn(b'PdP tidak sepadan',bad.data)
            self.assertNotIn(b'disabled>Muat turun Word',bad.data)
            self.assertEqual(self.client.get("/menu/sediakan-rph?bank=x&bank=y",base_url=ORIGIN).status_code,400)
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)
            for invocation in call.call_args_list:
                self.assertEqual(invocation.args[:2],("account-context",{"session":self.digest}))
        load_bank.cache_clear()



    def test_d1_owner_category_chain_and_unsupported_aliran(self):
        from web_v1_backup_owner_catalogue import load_bank
        load_bank.cache_clear()
        env={**self.env,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"1",
             "CIKGULAJU_KP2027_ENGLISH_Y1_V2_ENABLED":"1"}
        good={"subject":"100","rakan_pembangun":True,"subscription_known":True,
              "subscription_expires_at":None,"subscription_active":False,
              "free_remaining":7,"zip_daily_remaining":None}
        with patch.dict(os.environ,env,clear=True),patch.object(self.main,"broker_call",return_value=good):
            path="/menu/sediakan-rph"
            first=self.client.get(path,base_url=ORIGIN)
            self.assertIn(b'name="curriculum"',first.data)
            self.assertNotIn(b'name="bank"',first.data)
            aliran=self.client.get(path,base_url=ORIGIN,query_string={"curriculum":"kp2027"})
            for label in (b'SK (Sekolah Kebangsaan)',b'SJKC',b'SJKT',b'PPKI'):
                self.assertIn(label,aliran.data)
            unsupported=self.client.get(path,base_url=ORIGIN,query_string={
                "curriculum":"kp2027","stream":"ppki","subject":"ENGLISH","year":"1","version":"bright"})
            self.assertIn(b'Aliran ini belum disambungkan',unsupported.data)
            self.assertNotIn(b'name="subject"',unsupported.data)
            self.assertNotIn(b'Muat turun Word',unsupported.data)
            q={"curriculum":"kp2027","stream":"sk","subject":"ENGLISH","year":"1"}
            stage=self.client.get(path,base_url=ORIGIN,query_string=q)
            self.assertIn(b'name="version"',stage.data)
            self.assertIn(b'Dokumen Kurikulum',stage.data)
            self.assertIn(b'Bright Minds',stage.data)
            q.update({"version":"bright","unit":"Unit 1: Hello, Friends!","lesson":"1"})
            actual=self.client.get(path,base_url=ORIGIN,query_string=q)
            self.assertEqual(actual.status_code,200)
            for key in ("curriculum","stream","subject","year","version","unit","lesson"):
                self.assertIn(('name="'+key+'"').encode(),actual.data)
            self.assertIn(b'Hello and good morning',actual.data)
            self.assertIn(b'2.2.1',actual.data)
            self.assertIn(b'disabled>Muat turun Word',actual.data)
            self.assertNotIn(b'name="bank"',actual.data)
            bad=self.client.get(path,base_url=ORIGIN,query_string={**q,"lesson":"150"})
            self.assertIn(b'PdP tidak sepadan',bad.data)
            self.assertNotIn(b'disabled>Muat turun Word',bad.data)
            self.assertEqual(self.client.get(path+"?curriculum=kp2027&curriculum=kssr",base_url=ORIGIN).status_code,400)
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)
        load_bank.cache_clear()



    def test_d1_owner_extended_exact_local_sources_and_verified_category(self):
        from web_v1_backup_owner_catalogue import load_bank
        from web import (kp2027_math_canary_web as math, kp2027_alam_private_web as alam,
                         kp2027_pj_private_web as pj, kp2027_pj_30_single as pj30)
        load_bank.cache_clear()
        env={**self.env,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"1",
             "CIKGULAJU_KP2027_PI_Y1_RPH_ENABLED":"1",
             "CIKGULAJU_KP2027_MORAL_Y1_RPH_ENABLED":"1",
             "CIKGULAJU_KP2027_ARABIC_Y1_RPH_ENABLED":"1",
             "CIKGULAJU_KP2027_BM_THEME_V1_ENABLED":"1",
             "CIKGULAJU_KP2027_MATH_CANARY_ENABLED":"1",
             "CIKGULAJU_KP2027_ALAM_CANARY_ENABLED":"1",
             "CIKGULAJU_KP2027_PJ_PRIVATE_ENABLED":"1"}
        good={"subject":"100","rakan_pembangun":True,"subscription_known":True,
              "subscription_expires_at":None,"subscription_active":False,
              "free_remaining":7,"zip_daily_remaining":None}
        with patch.dict(os.environ,env,clear=True),patch.object(self.main,"broker_call",return_value=good) as broker, \
             patch.object(math,"fetch_approved_catalog",side_effect=AssertionError("storage must not be called")), \
             patch.object(alam,"fetch_approved_lessons",side_effect=AssertionError("storage must not be called")), \
             patch.object(pj,"approved_inventory",side_effect=AssertionError("storage must not be called")), \
             patch.object(pj30,"ready",side_effect=AssertionError("storage must not be called")):
            path="/menu/sediakan-rph"
            initial=self.client.get(path,base_url=ORIGIN)
            self.assertEqual(initial.status_code,200)
            self.assertIn(b'name="curriculum"',initial.data)
            self.assertNotIn(b'name="stream"',initial.data)
            self.assertNotIn(b'name="bank"',initial.data)
            categories=self.client.get(path,base_url=ORIGIN,query_string={"curriculum":"kp2027","stream":"sk"})
            for label in (b'Bahasa Melayu',b'Bahasa Inggeris',b'Matematik',b'Alam dan Manusia',
                          b'Pendidikan Islam',b'Pendidikan Moral',b'Bahasa Arab',b'Pendidikan Jasmani'):
                self.assertIn(label,categories.data)
            # Actual checked-in pinned source metadata. No storage readiness
            # probe, no file delivery; native flags/released predicates used.
            expected={"kp27-bm-y1":178,"kp27-math-y1":125,"kp27-alam-y1":64,
                      "kp27-pj-y1":96,"kp27-pi-y1":4,"kp27-moral-y1":12,"kp27-arab-y1":4}
            for bank,count in expected.items():
                with self.subTest(bank=bank):
                    rows=load_bank(bank)
                    self.assertEqual(len(rows),count)
                    first=rows[0]
                    selected=self.client.get(path,base_url=ORIGIN,query_string={
                        "curriculum":"kp2027","stream":"sk","subject":bank.split("-")[1].upper(),
                        "year":"1","unit":first["unit"],"lesson":str(first["no"])})
                    self.assertEqual(selected.status_code,200)
                    self.assertIn((str(count)+" PdP").encode(),selected.data)
                    self.assertIn(b'disabled>Muat turun Word',selected.data)
                    self.assertNotIn(b'name="version"',selected.data)
                    self.assertNotIn(b'<script',selected.data)
            for year,count in ((2,147),(3,137),(4,142),(5,142),(6,144)):
                with self.subTest(year=year):
                    rows=load_bank(f"kssr-bm-y{year}")
                    self.assertEqual(len(rows),count)
                    self.assertTrue(all("pkjr" not in r["title"].casefold() for r in rows))
                    first=rows[0]
                    selected=self.client.get(path,base_url=ORIGIN,query_string={
                        "curriculum":"kssr","stream":"sk","subject":"BM","year":str(year),
                        "unit":first["unit"],"lesson":str(first["no"])})
                    self.assertIn((str(count)+" PdP").encode(),selected.data)
                    self.assertIn(b'disabled>Muat turun Word',selected.data)
            # Full KSSR Matematik/Sains/PI source hierarchy not yet proven.
            denied=self.client.get(path,base_url=ORIGIN,query_string={
                "curriculum":"kssr","stream":"sk","subject":"MATH","year":"2"})
            self.assertIn(b'belum disambungkan',denied.data)
            self.assertNotIn(b'disabled>Muat turun Word',denied.data)
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)
            for invocation in broker.call_args_list:
                self.assertEqual(invocation.args[:2],("account-context",{"session":self.digest}))
        load_bank.cache_clear()
        with patch.dict(os.environ,{"CIKGULAJU_KP2027_PI_Y1_RPH_ENABLED":"0"},clear=True):
            self.assertEqual(load_bank("kp27-pi-y1"),())
        load_bank.cache_clear()



    def test_owner_native_form_referrer_policy_is_only_verified_workspace(self):
        env={**self.env,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"1"}
        good={"subject":"100","rakan_pembangun":True,"subscription_known":True,
              "subscription_expires_at":None,"subscription_active":False,
              "free_remaining":7,"zip_daily_remaining":None}
        public=self.app.test_client()
        # Request-controlled headers must never mark the server-side context.
        headers={"X-Cikgulaju-Verified-Owner-Forms":"true"}
        with patch.dict(os.environ,env,clear=True),patch.object(self.main,"broker_call",return_value=good):
            self.assertEqual(public.get("/",base_url=ORIGIN,headers=headers).headers["Referrer-Policy"],"no-referrer")
            self.assertEqual(public.get("/menu/sediakan-rph",base_url=ORIGIN).headers["Referrer-Policy"],"no-referrer")
            page=self.client.get("/menu/sediakan-rph",base_url=ORIGIN)
            self.assertIn(b'Sesi sandaran pemilik disahkan',page.data)
            self.assertEqual(page.headers["Referrer-Policy"],"same-origin")
            self.assertEqual(page.headers["Cache-Control"],"no-store, private")
            self.assertEqual(self.client.get(self.status,base_url=ORIGIN).headers["Referrer-Policy"],"no-referrer")
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).headers["Referrer-Policy"],"no-referrer")
        for answer in (False,{"subject":"200"},None):
            with patch.dict(os.environ,env,clear=True),patch.object(self.main,"broker_call",return_value=answer):
                response=self.client.get("/menu/sediakan-rph",base_url=ORIGIN)
                self.assertEqual(response.headers["Referrer-Policy"],"no-referrer")
        with self.app.test_request_context():
            self.assertEqual(self.main.preview_referrer_policy("transisi_guest"),"same-origin")
            self.assertEqual(self.main.preview_referrer_policy("transisi_guest.support"),"same-origin")
            self.assertEqual(self.main.preview_referrer_policy("other"),"no-referrer")

    def test_owner_individual_pending_cookie_bound_to_ticket_and_expiry(self):
        token=self.main.individual_pending(self.ticket,1800000000)
        self.assertTrue(self.main.valid_individual_pending(self.ticket,token,1800000150))
        self.assertFalse(self.main.valid_individual_pending(self.ticket,token,1800000151))
        self.assertFalse(self.main.valid_individual_pending(self.ticket,token,1799999999))
        self.assertFalse(self.main.valid_individual_pending("a"*43,token,1800000001))
        self.assertFalse(self.main.valid_individual_pending(self.ticket,token+"x",1800000001))

    def test_owner_individual_archive_and_member_pin(self):
        from web import bright_drive_client as drive
        from io import BytesIO
        from zipfile import ZipFile
        m=self.main
        fixture=b"synthetic original Word bytes"
        def blob(path,duplicate=False):
            stream=BytesIO()
            with ZipFile(stream,"w") as z:
                z.writestr(path,fixture)
                if duplicate:
                    import warnings
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        z.writestr(path,fixture)
            return stream.getvalue()
        with patch.object(m,"INDIVIDUAL_BYTES",len(fixture)),patch.object(m,"INDIVIDUAL_SHA",hashlib.sha256(fixture).hexdigest()):
            data=blob(m.INDIVIDUAL_MEMBER)
            with patch.object(drive,"SIZE",len(data)),patch.object(drive,"DIGEST",hashlib.sha256(data).hexdigest()):
                self.assertEqual(m.individual_member(data),fixture)
                with self.assertRaises(ValueError):m.individual_member(data[:-1]+bytes([data[-1]^1]))
                with patch.object(m,"INDIVIDUAL_SHA","0"*64):
                    with self.assertRaises(ValueError):m.individual_member(data)
            for bad in (blob("wrong.docx"),blob(m.INDIVIDUAL_MEMBER,True)):
                with patch.object(drive,"SIZE",len(bad)),patch.object(drive,"DIGEST",hashlib.sha256(bad).hexdigest()):
                    with self.assertRaises(ValueError):m.individual_member(bad)

    def test_owner_individual_separate_authorized_demand_and_revocation(self):
        from web import bright_drive_client as drive
        from web_v1_backup_owner_catalogue import load_bank
        load_bank.cache_clear()
        m=self.main
        env={**self.env,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"1",
             "CIKGULAJU_KP2027_ENGLISH_Y1_V2_ENABLED":"1"}
        good={"subject":"100","rakan_pembangun":True,"subscription_known":True,
              "subscription_expires_at":None,"subscription_active":False,
              "free_remaining":7,"zip_daily_remaining":None}
        active=True
        paid=True
        wrong=False
        def broker(op,body,_env):
            self.assertEqual(body["session"],self.digest)
            if op=="account-context":
                return {**good,"rakan_pembangun":paid} if active else False
            self.assertEqual(op,"authorize")
            self.assertEqual(body["scope"],"rakan-download")
            return {"subject":"200" if wrong else "100"} if active and paid else False
        route=m.INDIVIDUAL
        result=route+"/result"
        with patch.dict(os.environ,env,clear=True),patch.object(drive,"enabled",return_value=True),patch.object(m,"broker_call",side_effect=broker) as call,patch.object(drive,"preparation",return_value="preparing") as prep,patch.object(drive,"read_archive",return_value=b"archive") as read,patch.object(m,"individual_member",return_value=b"synthetic docx") as member:
            # Optional stage switch can explicitly disable even an existing owner pilot.
            os.environ["CIKGULAJU_D1_OWNER_INDIVIDUAL_PILOT"]="0"
            self.assertEqual(self.client.get(result,base_url=ORIGIN).status_code,404)
            self.assertEqual(self.client.post(route,base_url=ORIGIN).status_code,404)
            call.assert_not_called()
            prep.assert_not_called()
            del os.environ["CIKGULAJU_D1_OWNER_INDIVIDUAL_PILOT"]
            # The existing explicit owner opt-in is sufficient; disabling any
            # prerequisite still gates before broker or private relay work.
            self.assertTrue(m.individual_enabled(os.environ))
            for flag in ("CIKGULAJU_D1_OWNER_PILOT","CIKGULAJU_D1_OWNER_MAIN_PILOT",
                         "CIKGULAJU_D1_OWNER_CONTEXT_PILOT","CIKGULAJU_KP2027_ENGLISH_Y1_V2_ENABLED"):
                with patch.dict(os.environ,{flag:"0"}):
                    self.assertFalse(m.individual_enabled(os.environ))
                    self.assertEqual(self.client.get(result,base_url=ORIGIN).status_code,404)
            with patch.object(drive,"enabled",return_value=False):
                self.assertFalse(m.individual_enabled(os.environ))
                self.assertEqual(self.client.post(route,base_url=ORIGIN).status_code,404)
            call.assert_not_called()
            prep.assert_not_called()
            row=load_bank("kp27-en-y1-bright")[0]
            query={"bank":"kp27-en-y1-bright","unit":row["unit"],"lesson":"1"}
            selected=self.client.get("/menu/sediakan-rph",base_url=ORIGIN,query_string=query)
            self.assertIn(b'action="/api/auth/backup-owner/individual-rph"',selected.data)
            self.assertNotIn(b'<script',selected.data)
            csrf=self.client.get_cookie(m.INDIVIDUAL_CSRF,domain="cikgulaju-web.onrender.com").value
            self.assertIn(csrf.encode(),selected.data)
            self.assertEqual(self.client.get(result,base_url=ORIGIN).status_code,403)
            self.assertEqual(self.client.post(route,base_url=ORIGIN,data={"csrf":csrf}).status_code,403)
            self.assertEqual(self.client.post(route,base_url=ORIGIN,data={"csrf":csrf},headers={"Origin":"null"}).status_code,403)
            self.assertEqual(self.client.post(route,base_url=ORIGIN,data={"csrf":csrf},headers={"Origin":"https://outside.invalid"}).status_code,403)
            self.assertEqual(self.client.post(route,base_url=ORIGIN,data={"csrf":"x"*43},headers={"Origin":ORIGIN}).status_code,403)
            prep.assert_not_called()
            paid=False
            self.assertEqual(self.client.post(route,base_url=ORIGIN,data={"csrf":csrf},headers={"Origin":ORIGIN}).status_code,403)
            paid=True;wrong=True
            self.assertEqual(self.client.post(route,base_url=ORIGIN,data={"csrf":csrf},headers={"Origin":ORIGIN}).status_code,503)
            wrong=False
            prep.assert_not_called()
            a=self.client.post(route,base_url=ORIGIN,data={"csrf":csrf},headers={"Origin":ORIGIN})
            self.assertEqual(a.status_code,202)
            self.assertIn(b'http-equiv="refresh"',a.data)
            self.assertIn(b'Muat turun Word',a.data)
            self.assertEqual(prep.call_args.kwargs,{"start":True})
            self.assertEqual(self.client.get(result,base_url=ORIGIN).status_code,202)
            self.assertEqual(prep.call_args.kwargs,{})
            read.assert_not_called()
            active=False
            self.assertEqual(self.client.get(result,base_url=ORIGIN).status_code,401)
            read.assert_not_called()
            active=True
            prep.return_value="ready"
            def revoke_after_extract(blob):
                nonlocal active
                active=False
                return b"synthetic docx"
            member.side_effect=revoke_after_extract
            blocked=self.client.get(result,base_url=ORIGIN)
            self.assertEqual(blocked.status_code,401)
            self.assertNotIn(b"synthetic docx",blocked.data)
            self.assertNotIn("Content-Disposition",blocked.headers)
            active=True
            member.side_effect=None
            ok=self.client.get(result,base_url=ORIGIN)
            self.assertEqual(ok.status_code,200)
            self.assertEqual(ok.data,b"synthetic docx")
            self.assertIn(m.INDIVIDUAL_FILENAME,ok.headers["Content-Disposition"])
            self.assertEqual(ok.headers["Cache-Control"],"no-store, private")
            self.assertIsNone(self.client.get_cookie(m.INDIVIDUAL_PENDING,domain="cikgulaju-web.onrender.com"))
            self.assertEqual(self.client.get(result,base_url=ORIGIN).status_code,403)
            self.assertEqual(self.client.get("/legacy-protected",base_url=ORIGIN).status_code,401)
            other=load_bank("kp27-en-y1-bright")[1]
            selected=self.client.get("/menu/sediakan-rph",base_url=ORIGIN,query_string={"bank":"kp27-en-y1-bright","unit":other["unit"],"lesson":str(other["no"])})
            self.assertIn(b'disabled>Muat turun Word',selected.data)
            self.assertNotIn(b'action="/api/auth/backup-owner/individual-rph"',selected.data)
        load_bank.cache_clear()


if __name__ == "__main__":
    unittest.main()
