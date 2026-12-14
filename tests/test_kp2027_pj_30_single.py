from flask import Flask
from unittest import TestCase
from unittest.mock import patch, Mock
import os
from io import BytesIO
from docx import Document
from web import kp2027_pj_30_single as bank
from web import kp2027_pj_private_web as routes


def word_fixture():
    d = Document()
    a,b = d.add_table(rows=1,cols=2).rows[0].cells
    a.text='Subjek\t: Pendidikan Jasmani SK'
    b.paragraphs[0].add_run('Maklumat Kelas')
    for l in ('Kelas:', 'Tarikh:', 'Masa:', 'Bil. Murid:'):
        b.add_paragraph(l+' __________')
    k=d.add_table(rows=1,cols=2).rows[0].cells
    k[0].text='Kriteria Kejayaan'; k[1].text='Murid mengimbangi badan selama lima saat.'
    d.add_table(rows=1,cols=2)
    f=d.add_table(rows=1,cols=2).rows[0].cells
    f[0].text='Refleksi'; f[1].text='Tindakan susulan: latihan imbangan berpandu.'
    b=BytesIO();d.save(b);return b.getvalue()

BASE='/api/kp2027/sk/tahun-1/pendidikan-jasmani/lesson-30'
class SingleCatalogue(TestCase):
    def _rows(self):
        return [{'edition':bank.EDITION,'batch_index':int(i),'approval_status':'approved','archive_sha256':b['sha256'],'archive_bytes':b['bytes']} for i,b in bank.CATALOG['batches'].items()]
    def test_one_list_and_narrow_fields(self):
        c=bank.catalogue()
        self.assertEqual(c['lessons'],list(range(1,97)))
        self.assertEqual(len({i['id'] for i in c['items']}),96)
        self.assertNotIn('groups',c)
        self.assertTrue(all('windows' not in x and 'formats' not in x for x in c['items']))
        for fmt in ('zip',[],None):
            with self.assertRaises(bank.Unavailable):bank.selection(c['items'][0]['id'],fmt)
    def test_inventory_requires_every_approved_batch(self):
        rows=self._rows()
        bank._inventory.cache_clear()
        with patch.object(bank,'_rows',return_value=rows):self.assertTrue(bank._inventory(1,'x','y'))
        with patch.object(bank,'_rows',return_value=rows[:-1]):self.assertFalse(bank._inventory(2,'x','y'))
        rows[-1]['approval_status']='draft'
        with patch.object(bank,'_rows',return_value=rows):self.assertFalse(bank._inventory(3,'x','y'))

    def test_http_auth_single_format_and_quota_order(self):
        app=Flask(__name__)
        uid={'value':None}
        account={'telegram_user_id':1,'authenticated':True,'free_remaining':3}
        ready={'value':False}
        cfg={'account_backend':'supabase','CIKGULAJU_WEB_SESSION_SECRET':'fixture',
             'supabase_url':'https://fixture.invalid','supabase_key':'fixture'}
        docx=word_fixture();pdf=b'%PDF-mocked'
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
            self.assertEqual(resp.status_code,200)
            rendered=Document(BytesIO(resp.data))
            self.assertIn("Kelas\t:", rendered.tables[0].cell(0,1).text)
            self.assertIn(lesson+'.docx',resp.headers['Content-Disposition'])
            self.assertEqual(resp.headers['X-RPH-Trial-Remaining'],'2')
            self.assertEqual(resp.headers['Cache-Control'],'no-store, private')
            debit.assert_called_once()
            pair.side_effect=bank.Unavailable('fixture corrupt')
            self.assertEqual(c.post(BASE+'/download',json=data,headers=headers).status_code,503)
            debit.assert_called_once()

    def test_cached_pdf_only_for_blank_teacher_fields_and_original_fallback(self):
        raw, legacy = word_fixture(), b'%PDF-locked-source'
        bank._empty_teacher_pdf.cache_clear()
        teacher={"teacher_date":"2027-01-04","teacher_start":"08:00",
                 "teacher_end":"08:30","reflection_mode":"manual","reflection":"Manual teacher note."}
        with patch("web.rpt_word_master_remote.convert",return_value=b"%PDF-projected") as convert:
            self.assertEqual(bank.render_pair(raw,legacy,"pdf",{}), b"%PDF-projected")
            self.assertEqual(bank.render_pair(raw,legacy,"pdf",{}), b"%PDF-projected")
            self.assertEqual(convert.call_count,1)
            bank.render_pair(raw,legacy,"pdf",teacher)
            bank.render_pair(raw,legacy,"pdf",teacher)
            self.assertEqual(convert.call_count,3)
            personalized=Document(BytesIO(convert.call_args.args[0]))
            self.assertIn("Hari\t: Isnin",personalized.tables[0].cell(0,1).text)
            self.assertEqual(personalized.tables[-1].cell(0,1).text,"Manual teacher note.")
        bank._empty_teacher_pdf.cache_clear()
        with patch("web.rpt_word_master_remote.convert",side_effect=ValueError("Converter unavailable")):
            self.assertEqual(bank.render_pair(raw,legacy,"pdf",{}), legacy)
            with self.assertRaises(bank.Unavailable):
                bank.render_pair(raw,legacy,"pdf",teacher)
