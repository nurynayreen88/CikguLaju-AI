from flask import Flask
from unittest import TestCase
from unittest.mock import patch, Mock
import os
from web import kp2027_pj_30_single as bank
from web import kp2027_pj_private_web as routes

BASE='/api/kp2027/sk/tahun-1/pendidikan-jasmani/lesson-30'
class SingleCatalogue(TestCase):
    def test_one_list_and_narrow_fields(self):
        c=bank.catalogue()
        self.assertEqual(c['lessons'],list(range(1,97)))
        self.assertEqual(len({i['id'] for i in c['items']}),96)
        self.assertNotIn('groups',c)
        self.assertTrue(all('windows' not in x and 'formats' not in x for x in c['items']))
        for fmt in ('zip',[],None):
            with self.assertRaises(bank.Unavailable):bank.selection(c['items'][0]['id'],fmt)
    def test_inventory_requires_all_private_drive_files(self):
        with patch.object(bank.drive,'snapshot',side_effect=bank.drive.Unavailable):
            self.assertFalse(bank.ready({}))
        with patch.object(bank.drive,'snapshot',return_value=(b'rph',b'word',b'pdf')):
            self.assertTrue(bank.ready({}))

    def test_http_auth_single_format_and_quota_order(self):
        app=Flask(__name__)
        uid={'value':None}
        account={'telegram_user_id':1,'authenticated':True,'free_remaining':3}
        ready={'value':False}
        cfg={'account_backend':'supabase','CIKGULAJU_WEB_SESSION_SECRET':'fixture',
             'supabase_url':'https://fixture.invalid','supabase_key':'fixture'}
        docx=b'PK\x03\x04mocked';pdf=b'%PDF-mocked'
        debit=Mock(return_value={'allowed':True,'remaining':2})
        lesson=next(iter(bank.ITEMS))
        with patch.dict(os.environ,{routes.FEATURE_FLAG:'1'}), \
             patch('web_v1_telegram_auth_routes._config',return_value=cfg), \
             patch('web_v1_telegram_auth_routes._lookup',return_value=account), \
             patch('web_v1_sessions.verify_session_ticket',side_effect=lambda *_:uid['value']), \
             patch('web.rph_delivery_quota.has_active_paid_access',return_value=False), \
             patch('web.rph_delivery_quota.authorize_rendered_document',debit), \
             patch.object(bank,'ready',side_effect=lambda cfg:ready['value']), \
             patch.object(bank,'private_pair',return_value=(docx,pdf)) as pair:
            app.register_blueprint(routes.create_blueprint()); c=app.test_client()
            headers={'Origin':routes.ORIGIN}
            data={'lesson_id':lesson,'format':'word'}
            self.assertEqual(c.get(BASE+'/available').status_code,401)
            self.assertEqual(c.post(BASE+'/download',json=data).status_code,403)
            self.assertEqual(c.post(BASE+'/download',json=data,headers=headers).status_code,401)
            uid['value']=1
            self.assertEqual(c.get(BASE+'/available').status_code,503)
            self.assertEqual(c.post(BASE+'/download',json=data,headers=headers).status_code,503)
            ready['value']=True
            self.assertEqual(len(c.get(BASE+'/available').json['items']),96)
            self.assertEqual(c.post(BASE+'/download',json={**data,'group':'A'},headers=headers).status_code,400)
            self.assertEqual(c.post(BASE+'/download',json={**data,'format':'zip'},headers=headers).status_code,404)
            self.assertEqual(c.post(BASE+'/download',json={**data,'teacher_start':'08:00','teacher_end':'09:00'},headers=headers).status_code,400)
            debit.assert_not_called()
            resp=c.post(BASE+'/download',json=data,headers=headers)
            self.assertEqual((resp.status_code,resp.data),(200,docx))
            self.assertIn(lesson+'.docx',resp.headers['Content-Disposition'])
            self.assertEqual(resp.headers['X-RPH-Trial-Remaining'],'2')
            self.assertEqual(resp.headers['Cache-Control'],'no-store, private')
            debit.assert_called_once()
            pair.side_effect=bank.Unavailable('fixture corrupt')
            self.assertEqual(c.post(BASE+'/download',json=data,headers=headers).status_code,503)
            debit.assert_called_once()

