"""Exercise the existing Web session verifier and admin allowlist with test accounts only."""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from flask import Flask
from test_kp2027_bc_sjkc_admin_review import fixture
from web import kp2027_bc_sjkc_admin_review as review
from web_v1_sessions import DEFAULT_SESSION_SECONDS, issue_session_ticket
from hashlib import sha256
from time import time

ROOT=Path(__file__).resolve().parents[1]
KEY="local-only-staging-test-secret-never-used-on-host"
COOKIE="staging-test-session"

def module(name, **attrs):
    mod=types.ModuleType(name)
    mod.__dict__.update(attrs)
    return mod

def load(name):
    spec=importlib.util.spec_from_file_location(name, ROOT / (name.replace(".","/")+".py"))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

class SignedSessionReview(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        pack=os.getenv("BC_REAL_TEST_ARCHIVE")
        if not pack:
            p=Path(tmp.name)/"synthetic.zip";fixture(p);data=p.read_bytes();pack=str(p)
            pin=patch.multiple(review,ARCHIVE_SIZE=len(data),ARCHIVE_SHA=sha256(data).hexdigest())
            pin.start();self.addCleanup(pin.stop)
        env=patch.dict(os.environ,{review.FLAG:"1",review.ARCHIVE:pack,"CIKGULAJU_WEB_ADMIN_IDS":"901,903"})
        env.start();self.addCleanup(env.stop)
        self.addCleanup(review._archive.cache_clear)
        self.lookups=[]
        self.conf={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":KEY}
        def lookup(config,uid):
            self.assertIs(config,self.conf)
            self.lookups.append(uid)
            if uid==904:raise RuntimeError("test account backend unavailable")
            return {"telegram_user_id":uid} if uid in {901,902} else None
        self.store=module("web.teacher_profile_store",ProfileConflict=RuntimeError,
            ProfileUnavailable=RuntimeError,ProfileValidation=ValueError,SUBJECT_CODE={},
            **{n:None for n in ("get_profile","get_schedule","normalize_timetable_subject","save_profile","save_schedule","save_subject_aliases")})
        stubs={m.__name__:m for m in [
            self.store, module("web.web_login_analytics",_NoRedirect=object),
            module("web_v1_telegram_auth_routes",COOKIE=COOKIE,_config=lambda:self.conf,_lookup=lookup)]}
        with patch.dict(sys.modules,stubs):
            self.profile=load("web.teacher_profile_routes")
            self.admin=load("web.admin_usage_web")
            self.app=Flask(__name__);self.app.testing=True
            with patch.dict(sys.modules,{m.__name__:m for m in (self.profile,self.admin)}):
                self.app.register_blueprint(review.create_blueprint())

    def client(self,uid=None,issued=None):
        client=self.app.test_client()
        if uid is not None:client.set_cookie(COOKIE,issue_session_ticket(uid,KEY,now=issued))
        return client

    def test_signed_cookie_admin_can_review_filter_and_download(self):
        c=self.client(901)
        page=c.get(review.BASE+"?unit=3")
        self.assertEqual(page.status_code,200)
        self.assertIn("Unit 3",page.get_data(as_text=True))
        for URL,prefix in [("/rph/7/docx",b"PK\x03\x04"),("/rph/7/pdf",b"%PDF-"),("/rpt/docx",b"PK\x03\x04"),("/rpt/pdf",b"%PDF-")]:
            r=c.get(review.BASE+URL)
            self.assertEqual(r.status_code,200)
            self.assertTrue(r.data.startswith(prefix))
            self.assertEqual(r.headers["Cache-Control"],"no-store, private")
            self.assertEqual(r.headers["X-RPH-QA-Status"],"DRAFT-HOLD")

    def test_teacher_missing_account_backend_missing_or_no_admin_permission(self):
        for role, expected in [(902,403),(903,403),(904,503)]:
            for suffix in ("","/rph/7/pdf","/rpt/pdf"):
                self.assertEqual(self.client(role).get(review.BASE+suffix).status_code,expected)
        with patch.dict(os.environ,{"CIKGULAJU_WEB_ADMIN_IDS":""}):
            self.assertEqual(self.client(901).get(review.BASE).status_code,403)
        with patch.dict(os.environ,{review.FLAG:"0"}):
            self.assertEqual(self.client(901).get(review.BASE).status_code,404)

    def test_no_ticket_or_expired_test_ticket_never_queries_accounts(self):
        for c in (self.client(),self.client(901,int(time())-DEFAULT_SESSION_SECONDS-30)):
            self.assertEqual(c.get(review.BASE+"/rph/7/pdf").status_code,401)
        self.assertEqual(self.lookups,[])

if __name__=="__main__":unittest.main()
