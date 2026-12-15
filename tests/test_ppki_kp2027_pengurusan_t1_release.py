import unittest
from unittest.mock import patch
from flask import Flask
from web import ppki_kp2027_pengurusan_t1_release as w
from web import ppki_kp2027_adm_t1_release as parent
from io import BytesIO
from zipfile import ZipFile
from hashlib import sha256
buf=BytesIO()
with ZipFile(buf,'w') as z:
 for n in w.inventory()['files']:
  z.writestr(n,(b'%PDF' if n.endswith('.pdf') else b'PK\x03\x04')+b'x'*9000)
blob=buf.getvalue()
with ZipFile(BytesIO(blob)) as z:
 fixture_pins={n:{'bytes':len(z.read(n)),'sha256':sha256(z.read(n)).hexdigest()} for n in z.namelist()}

class Release(unittest.TestCase):
 def test_all(self):
  app=Flask(__name__);app.register_blueprint(parent.create_blueprint())
  c=app.test_client();url=w.PREFIX+'/rph';url2=w.PREFIX+'/available'
  with patch.dict(w.inventory()['files'],fixture_pins,clear=True),patch.object(w,'archive',return_value=blob),patch.object(w,'_config',return_value={'account_backend':'supabase','CIKGULAJU_WEB_SESSION_SECRET':'fixture','supabase_url':'fixture','supabase_key':'fixture'}),patch.object(w,'verify_session_ticket',return_value=None) as t,patch.object(w,'_lookup',return_value={'authenticated':True,'telegram_user_id':1,'free_remaining':1}),patch.object(w,'has_active_paid_access',return_value=True) as paid,patch.object(w,'authorize_rendered_document',return_value={'allowed':True,'remaining':0}) as debit:
   self.assertEqual(c.get(url2).status_code,401)
   t.return_value=1
   self.assertEqual(len(c.get(url2).json['items']),45)
   self.assertEqual(c.post(url,json={'lesson':1,'format':'pdf'}).status_code,403)
   for row in w.inventory()['items']:
    for fmt in ['pdf','docx']:
     r=c.post(url,headers={'Origin':w.ORIGIN},json={'lesson':row['id'],'format':fmt})
     self.assertEqual(r.status_code,200)
     self.assertEqual(r.data[:4],b'%PDF' if fmt=='pdf' else b'PK\x03\x04')
   debit.assert_not_called()
   paid.return_value=False
   self.assertEqual(c.post(url,headers={'Origin':w.ORIGIN},json={'lesson':46,'format':'docx'}).status_code,404)
   self.assertEqual(c.post(url,headers={'Origin':w.ORIGIN},json={'lesson':1,'format':'pdf'}).headers['X-RPH-Trial-Remaining'],'0')
   debit.assert_called_once()
