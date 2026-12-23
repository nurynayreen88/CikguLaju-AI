import unittest
from flask import Flask, jsonify,request
from native_original_access import install, native_account_for_endpoint, render_original_shell,SESSION
MAIN='https://cikgulaju-web.onrender.com'
CTX={'subject':'123','rakan_pembangun':True,'scope':'native-read-only'}
ENV={'CIKGULAJU_NATIVE_RAKAN_ENABLED':'1','CIKGULAJU_NATIVE_ORIGINAL_SHELL_ENABLED':'1','CIKGULAJU_NATIVE_ORIGINAL_CATALOG_ENABLED':'1'}
class Test(unittest.TestCase):
 def setUp(self):
  self.env=dict(ENV);self.valid=CTX;self.revokes=[]
  app=Flask(__name__)
  app.add_url_rule('/api/auth/telegram/session','legacy_session',lambda:jsonify({'legacy':True}))
  app.add_url_rule('/api/auth/telegram/logout','legacy_logout',lambda:jsonify({'legacy':True}),methods=['POST'])
  def protected():
   return jsonify(native_account_for_endpoint() or {'legacy':True})
  app.add_url_rule('/api/options','options',protected)
  app.add_url_rule('/api/rpt/2027/catalog','all_rpt_2027_pdf.catalog',protected)
  app.add_url_rule('/api/web/rph/word','unified_rph_preview.word',protected,methods=['GET','POST'])
  app.add_url_rule('/api/admin','admin',protected)
  app.add_url_rule('/api/web/teacher/profile','teacher_profile',protected,methods=['GET','POST'])
  app.add_url_rule('/api/web/rph/timetable/word-bundle','unified_rph_preview.timetable_bundle',protected)
  def resolve(t,e):return self.valid
  def revoke(t,e):self.revokes.append(t);return True
  install(app,resolve,revoke,self.env)
  self.c=app.test_client()
 def get(self,p): return self.c.get(p,base_url=MAIN)
 def post(self,p,origin=MAIN):return self.c.post(p,base_url=MAIN,headers={'Origin':origin})
 def auth(self,t='b'*64):self.c.set_cookie(SESSION,t,domain='cikgulaju-web.onrender.com',secure=True)
 def test_legacy_unchanged(self):
  self.assertEqual(self.get('/api/options').json,{'legacy':True})
  self.auth();self.env['CIKGULAJU_NATIVE_ORIGINAL_SHELL_ENABLED']='0'
  self.assertEqual(self.get('/api/options').json,{'legacy':True})
 def test_dashboard_session(self):
  self.auth();r=self.get('/api/auth/telegram/session')
  self.assertTrue(r.json['authenticated']);self.assertEqual(r.json['rph_access_mode'],'unavailable')
  self.assertIsNone(r.json['rph_trial_remaining']);self.assertIn('Cookie',r.headers['Vary'])
 def test_auth_catalog_only(self):
  self.auth();self.assertTrue(self.get('/api/options').json['native_verified_member'])
  self.assertEqual(self.get('/api/options?rph_today=1').status_code,503)
  self.assertEqual(self.get('/api/rpt/2027/catalog').status_code,200)
  self.assertEqual(self.get('/api/web/rph/word').status_code,503)
 def test_material_flag(self):
  self.auth();self.env['CIKGULAJU_NATIVE_ORIGINAL_MATERIALS_ENABLED']='1'
  self.assertEqual(self.get('/api/auth/telegram/session').json['rph_access_mode'],'paid')
  self.assertEqual(self.get('/api/web/rph/word').status_code,200)
  self.assertEqual(self.post('/api/web/rph/word','https://foreign.invalid').status_code,403)
  self.assertEqual(self.get('/api/web/rph/word?rph_context=hari-ini').status_code,503)
 def test_no_admin_profile_bundle(self):
  self.auth();self.env['CIKGULAJU_NATIVE_ORIGINAL_MATERIALS_ENABLED']='1'
  for p in ['/api/admin','/api/web/teacher/profile','/api/web/rph/timetable/word-bundle']:
   self.assertEqual(self.get(p).status_code,503)
 def test_invalid_identity_fails_closed(self):
  self.auth();self.valid={**CTX,'admin':True}
  self.assertEqual(self.get('/api/options').status_code,401)
  self.valid=None;self.assertEqual(self.get('/api/options').status_code,401)
 def test_invalid_cookie(self):
  self.auth('bad');self.assertEqual(self.get('/api/options').status_code,401)
 def test_logout(self):
  self.auth();self.assertEqual(self.post('/api/auth/telegram/logout','https://bad.invalid').status_code,403)
  self.assertEqual(self.revokes,[]);self.assertEqual(self.post('/api/auth/telegram/logout').status_code,200)
  self.assertEqual(len(self.revokes),1);self.assertEqual(self.get('/api/options').json,{'legacy':True})
 def test_original_shell_not_rebuilt(self):
  p='<main>OLD LANDING</main><section id="workspace" class="panel" hidden><nav>RPH RPT PBD</nav><script>old()</script></section>'
  r=render_original_shell(p)
  self.assertIn('RPH RPT PBD',r);self.assertIn('old()',r);self.assertIn('OLD LANDING',r);self.assertIn('native-original-status',r)
  self.assertRaises(ValueError,render_original_shell,'wrong')

import re
from pathlib import Path

class TestActualOriginal(unittest.TestCase):
 def test_real_dashboard_source_and_menus(self):
  p=(Path(__file__).resolve().parents[1]/"web_v1_static_preview"/"index.html").read_text()
  out=render_original_shell(p)
  menus=lambda h: re.findall(r'<a[^>]*data-web-view="([^"]+)"[^>]*href="([^"]+)"',h)
  self.assertGreaterEqual(len(menus(p)),18)
  self.assertEqual(menus(p),menus(out))
  self.assertIn('workspacePanel.hidden=false',out)
  self.assertIn('fetch("/api/auth/telegram/session"',out)
  self.assertIn('id="native-original-status"',out)
  original_code=re.findall(r'<script[^>]*>[\s\S]*?</script>',p)
  self.assertEqual(original_code,re.findall(r'<script[^>]*>[\s\S]*?</script>',out))
  # Only a status notice is inserted; reconstruct the exact original byte-for-byte.
  removed=re.sub(r'<div class="notice" id="native-original-status"[\s\S]*?</div>',"",out,count=1)
  self.assertEqual(removed,p)
  print("Exact original menus:",len(menus(p)),"All existing scripts unchanged.")


import importlib.util,unittest,sys,types,os,tempfile
from pathlib import Path
from unittest.mock import patch
from flask import Flask,jsonify
from native_original_access import SESSION,native_account_for_endpoint
ROOT=Path(__file__).parent
MAIN='https://cikgulaju-web.onrender.com'
import web_v1_native_rakan as N
import web.english_rpt_2027_http as R
CTX={'subject':'123','rakan_pembangun':True,'scope':'native-read-only'}
KEY={'CIKGULAJU_NATIVE_RAKAN_ENABLED':'1','CIKGULAJU_NATIVE_RAKAN_APP_KEY':'a'*64,'CIKGULAJU_NATIVE_ORIGINAL_SHELL_ENABLED':'1','CIKGULAJU_NATIVE_ORIGINAL_CATALOG_ENABLED':'1','CIKGULAJU_NATIVE_ORIGINAL_MATERIALS_ENABLED':'1'}
class TestIntegration(unittest.TestCase):
 def test_exact_dashboard_with_fixture_apis(self):
  page=(ROOT.parent/'web_v1_static_preview'/'index.html').read_text()
  with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,KEY,clear=True),patch.object(N,'resolve_member',return_value=CTX),patch.object(N,'bridge_call',return_value=True):
   # Existing exact original RPT download code served through the candidate adapter.
   pkg=types.ModuleType('web');pkg.__path__=[]
   dep=types.ModuleType('web.native_telegram_integrated_english_client');dep.integrated_enabled=lambda:False
   with patch.dict(sys.modules,{'web':pkg,'web.native_telegram_integrated_english_client':dep}):
    f=Path(tmp)/'RPT_ENGLISH_TAHUN_2_2027_UNTUK_GURU.pdf';f.write_bytes(b'%PDF-1.4\nverified-source-fixture\n%%EOF\n')
    app=Flask(__name__)
    @app.get('/')
    def preview():return page
    @app.get('/menu/<menu>')
    def menu(menu):return app.view_functions['preview']()
    app.register_blueprint(R.create_english_rpt_blueprint(Path(tmp)))
    app.add_url_rule('/api/auth/telegram/session','legacy_session',lambda:jsonify({'authenticated':False}))
    app.add_url_rule('/api/options','options',lambda:jsonify(native_account_for_endpoint() or {'legacy':True}))
    app.add_url_rule('/api/web/rph/word','unified_rph_preview.word',lambda:jsonify(native_account_for_endpoint() or {'legacy':True}),methods=['GET','POST'])
    app.add_url_rule('/api/admin/data','admin',lambda:jsonify({'leak':True}))
    N.install(app);c=app.test_client()
    self.assertEqual(c.get('/',base_url=MAIN).get_data(as_text=True),page.replace('<div class="landing-actions"><a class="landing-primary" href="'+N.PORTAL_ORIGIN+'/transisi/rakan"','<div class="landing-actions"><a class="landing-primary" href="'+N.ROOT+'">Log masuk web utama (Rakan Pembangun)</a><a class="landing-primary" href="'+N.PORTAL_ORIGIN+'/transisi/rakan"',1))
    c.set_cookie(SESSION,'b'*64,secure=True,domain='cikgulaju-web.onrender.com')
    r=c.get('/menu/sediakan-rph',base_url=MAIN);self.assertEqual(r.status_code,200);html=r.get_data(as_text=True)
    self.assertIn('native-original-status',html);self.assertIn('RPH Pantas',html);self.assertIn('Rekod PBD',html);self.assertIn('workspacePanel.hidden=false',html)
    self.assertNotIn('default-src \'none\'',r.headers.get('Content-Security-Policy',''))
    self.assertEqual(c.get('/api/auth/telegram/session',base_url=MAIN).json['rph_access_mode'],'paid')
    self.assertEqual(c.get('/api/options',base_url=MAIN).json['telegram_user_id'],123)
    self.assertEqual(c.get('/api/web/rph/word',base_url=MAIN).json['telegram_user_id'],123)
    self.assertFalse(c.get('/api/rpt/2027/english',base_url=MAIN).json['personalization_allowed'])
    doc=c.get('/api/rpt/2027/english/2.pdf',base_url=MAIN);self.assertEqual(doc.status_code,200);self.assertEqual(doc.data,f.read_bytes());doc.close()
    self.assertEqual(c.get('/api/admin/data',base_url=MAIN).status_code,503)
    self.assertEqual(c.get('/menu/pusat-admin',base_url=MAIN).status_code,303)
    self.assertIsNone(c.get_cookie('cikgulaju_web_v1_session',domain='cikgulaju-web.onrender.com'))

if __name__=="__main__":unittest.main()
