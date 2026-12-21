import unittest, hashlib
import web_v1_backup_main_owner as m
from flask import Flask
from unittest.mock import patch
ENV={"CIKGULAJU_D1_OWNER_MAIN_PILOT":"1","CIKGULAJU_D1_OWNER_PILOT":"1","CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"1","CIKGULAJU_WEB_ADMIN_IDS":"100","CIKGULAJU_D1_AUTH_APP_SECRET":"a"*64}
GOOD={"subject":"100","rakan_pembangun":True,"subscription_known":True,"subscription_expires_at":None,"subscription_active":False,"free_remaining":7,"zip_daily_remaining":None}
class TestContext(unittest.TestCase):
 def app(self):
  app=Flask(__name__)
  @app.get('/')
  def preview():
   from pathlib import Path
   return (Path(__file__).resolve().parents[1] / 'web_v1_static_preview' / 'index.html').read_text(encoding='utf-8')
  m.install(app);return app.test_client()
 def test_disabled_bad_cookie_and_wrong_subject(self):
  with self.assertRaises(RuntimeError):m.resolve_context("a"*43,ENV,lambda *_:{**GOOD,"subject":"200"})
  def never(*_):raise AssertionError('unexpected contact')
  self.assertIsNone(m.resolve_context("a"*43,{**ENV,"CIKGULAJU_D1_OWNER_CONTEXT_PILOT":"0"},never))
  self.assertIsNone(m.resolve_context("a"*42,ENV,never))
 def test_context_read_only_and_redacted(self):
  def broker(op,data,env):
   self.assertEqual(op,"account-context");self.assertEqual(data,{"session":hashlib.sha256(b"a"*43).hexdigest()})
   return GOOD
  with patch.dict(m.os.environ,ENV),patch.object(m,'broker_call',broker):
   c=self.app()
   self.assertEqual(c.get(m.ROOT+'/session').status_code,401)
   c.set_cookie(m.COOKIE,"a"*43)
   r=c.get(m.ROOT+'/session');self.assertEqual(r.status_code,200)
   j=r.json;self.assertNotIn("subject",j);self.assertNotIn("session",j);self.assertTrue(j["account_context_verified"])
   self.assertFalse(j["rakan_download_available"]);self.assertIsNone(j["zip_daily_remaining"])
   self.assertIn("no-store",r.headers["Cache-Control"])
   body=c.get('/').get_data(as_text=True);self.assertIn('id="workspace" class="panel"',body);self.assertIn('Panduan Penggunaan',body);self.assertNotIn('<script',body)
 def test_denied_or_malformed_never_legacy_fallback(self):
  for result,code in [(False,401),({**GOOD,"subject":"200"},503),({**GOOD,"zip_daily_remaining":5},503),({**GOOD,"free_remaining":True},503)]:
   with patch.dict(m.os.environ,ENV),patch.object(m,'broker_call',lambda op,*_: result if op=="account-context" else self.fail('fallback')):
    c=self.app();c.set_cookie(m.COOKIE,"a"*43);self.assertEqual(c.get(m.ROOT+'/session').status_code,code)
if __name__=='__main__':unittest.main()
