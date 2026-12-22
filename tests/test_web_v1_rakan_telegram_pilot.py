import hashlib,hmac,json,time,unittest
from unittest.mock import patch
from flask import Flask
import web_v1_rakan_telegram_pilot as b
class TestBridge(unittest.TestCase):
 def setUp(self):
  a=Flask('test');a.register_blueprint(b.bp);self.c=a.test_client()
  self.env=patch.dict('os.environ',{"CIKGULAJU_RAKAN_PILOT_BRIDGE_ENABLED":"1",
    "CIKGULAJU_WEB_BOT_TOKEN":"fixture-test-token","CIKGULAJU_WEB_BOT_USERNAME":"CikguLajuFixtureBot",
    "CIKGULAJU_RAKAN_PILOT_TELEGRAM_ATTEST_KEY":"3"*64,"CIKGULAJU_RAKAN_PILOT_OWNER_SUBJECT":"801355"},clear=True);self.env.start();self.addCleanup(self.env.stop)
 def prepare(self):
  p=self.c.get(b.ROOT,base_url=b.ORIGIN)
  self.assertEqual(p.status_code,200)
  self.assertEqual(p.headers['Cache-Control'],'no-store')
  self.assertEqual(p.headers['Referrer-Policy'],'no-referrer')
  self.assertIn("frame-ancestors 'none'",p.headers['Content-Security-Policy'])
  csrf=self.c.get_cookie(b.COOKIE,domain='cikgulaju-web.onrender.com')
  self.assertTrue(csrf.secure and csrf.http_only and csrf.same_site=='Strict')
  self.headers={'Origin':b.ORIGIN,'X-CikguLaju-Challenge':csrf.value}
 def post(self,tg=None,state='4'*64,headers=None):
  return self.c.post(b.ROOT,base_url=b.ORIGIN,json={'state':state,'telegram':tg or {'id':2}},
                     headers=self.headers if headers is None else headers)
 def signed(self,auth_age=0):
  data={'id':801355,'auth_date':int(time.time())-auth_age,'first_name':'Test Fixture'}
  key=hashlib.sha256(b'fixture-test-token').digest()
  data['hash']=hmac.new(key,'\n'.join(f'{k}={v}' for k,v in sorted(data.items())).encode(),hashlib.sha256).hexdigest()
  return data
 def test_gate_default_off(self):
  with patch.dict('os.environ',{'CIKGULAJU_RAKAN_PILOT_BRIDGE_ENABLED':'0'}):
   self.assertEqual(self.c.get(b.ROOT,base_url=b.ORIGIN).status_code,404)
 def test_gate_disallows_shared_key(self):
  with patch.dict('os.environ',{'CIKGULAJU_D1_AUTH_APP_SECRET':'3'*64}):
   self.assertEqual(self.c.get(b.ROOT,base_url=b.ORIGIN).status_code,404)
 def test_invalid_signature(self):
  self.prepare()
  with patch.object(b,'exchange') as exchange:
   self.assertEqual(self.post().status_code,403);exchange.assert_not_called()
 def test_expired_signature(self):
  self.prepare()
  with patch.object(b,'exchange') as exchange:
   self.assertEqual(self.post(self.signed(301)).status_code,403);exchange.assert_not_called()
 def test_wrong_origin_and_csrf(self):
  self.prepare()
  self.assertEqual(self.post(self.signed(),headers={**self.headers,'Origin':'https://invalid.test'}).status_code,403)
  self.assertEqual(self.post(self.signed(),headers={'Origin':b.ORIGIN}).status_code,403)
 def test_invalid_state(self):
  self.prepare();self.assertEqual(self.post(self.signed(),'bad').status_code,400)
 def test_valid_telegram_via_only_expected_broker(self):
  self.prepare();data=self.signed()
  with patch.object(b,'exchange',return_value='5'*64) as exchange:
   r=self.post(data)
   self.assertEqual(r.status_code,200)
   self.assertEqual(r.get_json(),{'proof':'5'*64})
   self.assertIn('Max-Age=0',r.headers['Set-Cookie'])
   self.assertEqual(exchange.call_args.args,('3'*64,'4'*64,801355,data['auth_date'],data['hash']))
 def test_denies_another_valid_account(self):
  self.prepare()
  with patch.dict('os.environ',{'CIKGULAJU_RAKAN_PILOT_OWNER_SUBJECT':'801356'}),patch.object(b,'exchange') as exchange:
   self.assertEqual(self.post(self.signed()).status_code,403);exchange.assert_not_called()
 def test_missing_owner_fail_closed(self):
  with patch.dict('os.environ',{'CIKGULAJU_RAKAN_PILOT_OWNER_SUBJECT':''}):
   self.assertEqual(self.c.get(b.ROOT,base_url=b.ORIGIN).status_code,404)
 def test_pilot_destinations(self):
  self.assertEqual(b.EXCHANGE,'https://cikgulaju-rakan-auth-pilot.nurynayreen88-44f.workers.dev/rakan-telegram-claim')
  self.assertEqual(b.CHECKOUT,'https://cikgulaju-rakan-zip-pilot.nurynayreen88-44f.workers.dev')
  self.prepare();p=self.c.get(b.ROOT,base_url=b.ORIGIN)
  self.assertIn(b.CHECKOUT.encode(),p.data)
  self.assertNotIn(b'cikgulaju-transisi-checkout',p.data)
 def test_broker_down_fail_closed(self):
  self.prepare()
  with patch.object(b,'exchange',side_effect=OSError):
   self.assertEqual(self.post(self.signed()).status_code,503)
if __name__=='__main__':unittest.main()
