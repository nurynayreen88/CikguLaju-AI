import os
import unittest
from unittest.mock import patch
from flask import Flask
from web_v1_email_auth_ui import LOGIN_MARKER, install

class LoginNoticeTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        @self.app.get('/')
        def home():
            return '<html><body><section aria-label="Log masuk">'+LOGIN_MARKER+'</section></body></html>'
        @self.app.get('/other')
        def other():
            return home()
        install(self.app)
        self.client=self.app.test_client()

    def get(self, path='/', enable='1', key=''):
        with patch.dict(os.environ,{'CIKGULAJU_LOGIN_NOTICE':enable,'SUPABASE_PUBLISHABLE_KEY':key}):
            return self.client.get(path)

    def test_off_default_untouched(self):
        data=self.get(enable='',key='fixture').data
        self.assertIn(b'email-auth-form',data)
        self.assertNotIn(b'cl-login-info-dialog',data)

    def test_notice_independent_of_supabase_and_no_login_link_until_ready(self):
        self.app.extensions['cikgulaju_recovery_ready']=True
        out=self.get()
        self.assertIn(b'cl-login-info-dialog',out.data)
        self.assertIn(b'Log masuk biasa sedang terganggu',out.data)
        self.assertNotIn(b'id="cl-login-alternative"',out.data)
        self.assertNotIn(b'name="password"',out.data)
        self.assertIn('no-store',out.headers['Cache-Control'])
        self.assertNotIn(b'cl-login-info-dialog',self.get('/other').data)

    def test_both_readiness_and_exact_route_required(self):
        @self.app.get('/log-masuk-semula',endpoint='cikgulaju_recovery_form')
        def fixture():
            return '<h1>Ruang log masuk baharu</h1>'
        self.assertNotIn(b'id="cl-login-alternative"',self.get().data)
        self.app.extensions['cikgulaju_recovery_ready']=True
        html=self.get(key='fixture').data
        self.assertEqual(html.count(b'id="cl-login-info-dialog"'),1)
        self.assertIn(b'href="/log-masuk-semula"',html)
        self.assertIn(b'email-auth-form',html)
        self.assertEqual(self.client.get('/log-masuk-semula').status_code,200)

if __name__=='__main__':
    unittest.main()
