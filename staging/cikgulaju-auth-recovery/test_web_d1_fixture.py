import os
import requests
import unittest

from web_d1_pilot import create_d1_pilot
from recovery_pilot import COOKIE

ORIGIN='https://cikgulaju-web.onrender.com'
URL=os.environ['FIXTURE_BROKER_URL']
SECRET=os.environ['FIXTURE_BROKER_SECRET']
CODE=os.environ['FIXTURE_INVITE']
PASS='Synthetic-lab-secret-2026'

class WebJourney(unittest.TestCase):
    def test_full_journey(self):
        app=create_d1_pilot(ORIGIN,URL,SECRET,local_fixture=True)
        web=app.test_client()
        def post(p,data,origin=ORIGIN):
            return web.post('/pilot/'+p,data=data,base_url=ORIGIN,headers={'Origin':origin})
        def get(client=web):
            return client.get('/pilot/akses',base_url=ORIGIN)
        self.assertEqual(requests.post(URL+'login',json={},timeout=3).status_code,404)
        self.assertEqual(requests.post(URL+'login',json={},headers={'Authorization':'Bearer '+'0'*64},timeout=3).status_code,404)
        self.assertEqual(get().status_code,401)
        rendered=web.get("/log-masuk-semula",base_url=ORIGIN)
        self.assertIn(b'action="/pilot/masuk"', rendered.data)
        self.assertIn(b'autocomplete="current-password"', rendered.data)
        self.assertNotIn(b"supabase",rendered.data.lower())
        self.assertEqual(web.get("/pilot/ruang-ujian",base_url=ORIGIN).location,"/log-masuk-semula")
        self.assertEqual(post('tetapkan',{'code':CODE,'password':PASS},origin='https://unrelated.invalid').status_code,403)
        self.assertEqual(post('tetapkan',{'code':CODE,'password':PASS}).status_code,204)
        self.assertEqual(post('tetapkan',{'code':CODE,'password':PASS+'-2'}).status_code,403)
        email={'email':'rakan@example.invalid'}
        self.assertEqual(post('masuk',{**email,'password':'wrong'}).status_code,401)
        entered=post('masuk',{**email,'password':PASS,'preview':'1'})
        self.assertEqual(entered.status_code,303)
        self.assertEqual(entered.location,'/pilot/ruang-ujian')
        self.assertIn(b'Anda sudah log masuk',web.get(entered.location,base_url=ORIGIN).data)
        for attr in ('HttpOnly','Secure','SameSite=Strict'):
            self.assertIn(attr,entered.headers['Set-Cookie'])
        self.assertEqual(get().json,{'scopes':['rakan-download']})
        # Exact Cloudflare pilot contract: administrative scopes cannot be requested.
        invalid = requests.post(URL+'authorize', json={'session':'0'*64,'scope':'admin-review'},
            headers={'Authorization':'Bearer '+SECRET}, timeout=3)
        self.assertEqual(invalid.status_code,400)
        other=app.test_client()
        cookie=web.get_cookie(COOKIE,domain='cikgulaju-web.onrender.com')
        other.set_cookie(COOKIE,cookie.value,domain='cikgulaju-web.onrender.com')
        self.assertEqual(post('keluar',{}).status_code,204)
        self.assertEqual(get(other).status_code,401)
        for _ in range(6):
            self.assertEqual(post('masuk',{**email,'password':'wrong'}).status_code,401)
        self.assertEqual(post('masuk',{**email,'password':PASS}).status_code,429)
        offline=create_d1_pilot(ORIGIN,'http://127.0.0.1:1',SECRET,local_fixture=True).test_client()
        self.assertEqual(offline.post('/pilot/masuk',data={**email,'password':PASS},base_url=ORIGIN,headers={'Origin':ORIGIN}).status_code,503)

if __name__=='__main__':
    unittest.main()
