from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

from recovery_pilot import create_pilot, URL

class TestRecovery(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t=1000
        app,self.issue,self.db=create_pilot(str(Path(tmp.name)/'pilot.db'),lambda:self.t)
        self.c=app.test_client()
        with self.db() as d:
            d.executemany('INSERT INTO account(subject,email,active) VALUES (?,?,?)',[
                ('partner','partner@example.test',1),('member','member@example.test',1),
                ('disabled','disabled@example.test',0)])
            d.executemany('INSERT INTO entitlement VALUES (?,?,?,?)',[
                ('partner','rakan',None,0),('partner','revoked',None,1),
                ('partner','expired',999,0)])
        self.password='Example-password-not-production_2026'

    def post(self,path,form,origin=URL):
        return self.c.post('/pilot/'+path,data=form,headers={'Origin':origin},base_url=URL)

    def login(self,email='partner@example.test'):
        return self.post('masuk',{'email':email,'password':self.password,'role':'admin'})

    def setup(self,token):
        return self.post('tetapkan',{'code':token,'password':self.password})

    def scopes(self):
        return self.c.get('/pilot/akses',base_url=URL)

    def test_verified_one_time_invite_keeps_existing_scope(self):
        self.assertEqual(self.login().status_code,401)
        token=self.issue('partner')
        self.assertEqual(self.setup(token).status_code,204)
        self.assertEqual(self.setup(token).status_code,403)
        got=self.login('Partner@Example.Test')
        self.assertEqual(got.status_code,204)
        for attr in ('Secure','HttpOnly','SameSite=Strict'):
            self.assertIn(attr,got.headers['Set-Cookie'])
        self.assertEqual(self.scopes().json,{'scopes':['rakan']})

    def test_wrong_origin_missing_and_expired_code(self):
        token=self.issue('partner')
        self.assertEqual(self.post('tetapkan',{'code':token,'password':self.password},
                                  origin='https://other.example.test').status_code,403)
        self.assertEqual(self.setup('z'*43).status_code,403)
        self.t+=901
        self.assertEqual(self.setup(token).status_code,403)

    def test_reissued_invite_revokes_old_one_and_password_reset_revokes_session(self):
        old=self.issue('partner')
        new=self.issue('partner')
        self.assertEqual(self.setup(old).status_code,403)
        self.assertEqual(self.setup(new).status_code,204)
        self.assertEqual(self.login().status_code,204)
        self.assertEqual(self.scopes().status_code,200)
        self.assertEqual(self.setup(self.issue('partner')).status_code,204)
        self.assertEqual(self.scopes().status_code,401)

    def test_disabled_and_unknown_accounts_cannot_claim_a_role(self):
        for s in ('disabled','unknown'):
            with self.assertRaises(ValueError):
                self.issue(s)
            self.assertEqual(self.login(s+'@example.test').status_code,401)
        self.assertEqual(self.setup(self.issue('member')).status_code,204)
        self.assertEqual(self.login('member@example.test').status_code,204)
        self.assertEqual(self.scopes().json,{'scopes':[]})

    def test_server_rechecks_expiry_disablement_and_scope_revocation(self):
        self.setup(self.issue('partner'))
        self.login()
        with self.db() as d:
            d.execute("UPDATE entitlement SET revoked=1 WHERE scope='rakan'")
        self.assertEqual(self.scopes().json,{'scopes':[]})
        self.t+=3601
        self.assertEqual(self.scopes().status_code,401)

    def test_limits_distinct_from_login_proof(self):
        for _ in range(8):
            self.assertEqual(self.login('unknown@example.test').status_code,401)
        self.assertEqual(self.login('unknown@example.test').status_code,429)

if __name__=='__main__':
    main()
