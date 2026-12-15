import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from flask import Flask, jsonify
from web import teacher_workspace as tw

class TeacherWorkspace(unittest.TestCase):
    def setUp(self):
        app=Flask(__name__)
        app.register_blueprint(tw.bp)
        self.client=app.test_client()
        self.base="/api/web/teacher-workspace/records"
        self.host="https://cikgulaju-web.onrender.com"
        self.auth=patch.object(tw,"_auth",side_effect=lambda **kw: ({"supabase_url":"mock"},{"telegram_user_id":123,"authenticated":True,"rakan_pembangun":True} if kw.get("return_account") else 123,None))
        self.auth.start()
        self.addCleanup(self.auth.stop)
    def payload(self,kind="report"):
        return {"kind":kind,"title":"Program & Murid","event_date":"2027-01-12","status":"pending","details":["Ujian <data>"]*len(tw.TYPES[kind][1])}
    def test_all_templates_word(self):
        for kind in tw.TYPES:
            with self.subTest(kind=kind):
                data=self.payload(kind)
                if kind=="certificate":data["details"][2]="Ali\nMei"
                data=tw.clean(data)
                with ZipFile(tw.word_document(data)) as z:
                    root=ET.fromstring(z.read("word/document.xml"))
                    text="".join(root.itertext())
                    self.assertIn("Program & Murid",text)
                    if kind=="certificate":
                        self.assertIn("Ali", text);self.assertIn("Mei",text)
                        self.assertEqual(z.read("word/document.xml").count(b'w:type="page"'),1)
    def test_wrong_origin_and_owner(self):
        payload=self.payload()
        with patch.object(tw,"store") as store:
            res=self.client.post(self.base,base_url=self.host,json=payload,headers={"Origin":"https://evil.example"})
            self.assertEqual(res.status_code,400)
            payload["teacher_id"]=456
            res=self.client.post(self.base,base_url=self.host,json=payload,headers={"Origin":self.host})
            self.assertEqual(res.status_code,400)
            store.assert_not_called()
    def test_free_account_cannot_create_or_export(self):
        with patch.object(tw,"_auth",side_effect=lambda **kw: ({},{"telegram_user_id":123,"authenticated":True,"rakan_pembangun":False} if kw.get("return_account") else 123,None)),patch.object(tw,"store") as store,patch.dict("os.environ",{"CIKGULAJU_TEACHER_TASK_ACCESS":"paid"}):
            res=self.client.post(self.base,base_url=self.host,json=self.payload(),headers={"Origin":self.host})
            self.assertEqual(res.status_code,403)
            res=self.client.get(self.base+"/a/word",base_url=self.host)
            self.assertEqual(res.status_code,403)
            store.assert_not_called()
    def test_save_scope_and_version(self):
        from uuid import uuid4
        payload=self.payload()
        with patch.object(tw,"store",return_value=[{"id":"ok"}]) as store:
            r=self.client.post(self.base,base_url=self.host,json=payload,headers={"Origin":self.host})
            self.assertEqual(r.status_code,201);self.assertEqual(store.call_args.args[1],123)
            record,version=str(uuid4()),str(uuid4())
            r=self.client.put(self.base+"/"+record,base_url=self.host,json=payload,headers={"Origin":self.host,"X-Record-Version":version})
            self.assertEqual(r.status_code,200)
            self.assertEqual(store.call_args.args[3],{"id":"eq."+record,"version":"eq."+version})
            self.assertNotIn("teacher_id",store.call_args.args[4])
    def test_unauthorized(self):
        with patch.object(tw,"_auth",return_value=(None,None,(jsonify_stub(),401))),patch.object(tw,"store") as store:
            self.assertEqual(self.client.get(self.base,base_url=self.host).status_code,401)
            store.assert_not_called()
    def test_list_and_conflict(self):
        with patch.object(tw,"store",return_value=[]) as store:
            r=self.client.get(self.base+"?date=2027-01-12",base_url=self.host)
            self.assertEqual(r.status_code,200)
            self.assertEqual(store.call_args.args[1],123)
            self.assertEqual(store.call_args.args[3]["event_date"],"eq.2027-01-12")
            from uuid import uuid4
            r=self.client.put(self.base+"/"+str(uuid4()),base_url=self.host,json=self.payload(),headers={"Origin":self.host,"X-Record-Version":str(uuid4())})
            self.assertEqual(r.status_code,409)
    def test_shell_extension(self):
        source=(tw.ROOT/"index.html").read_text()
        page=tw.extend_page(source)
        self.assertNotEqual(source,page)
        self.assertEqual(page.count('id="view-daily-dashboard"'),1)
        self.assertIn('showWebView("guide");',page)
        self.assertNotIn('showWebView("daily-dashboard");',page)
        self.assertEqual(page.count('data-web-view="daily-dashboard"'),1)
        more=page.index('<div class="sidebar-more-list">')
        dashboard=page.index('data-web-view="daily-dashboard"')
        self.assertLess(more,dashboard)
        self.assertLess(dashboard,page.index('</details>',more))
        self.assertIn('["teacher-tasks","view-teacher-tasks"]',page)
        self.assertIn('id="view-guide"',page)
        self.assertEqual(tw.extend_page(page),page)
        self.assertEqual(tw.extend_page("<html></html>"),"<html></html>")
    def test_invalid_input(self):
        for changes in ({"status":"fake"},{"event_date":"2027-02-30"},{"details":[]},{"title":""}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                tw.clean({**self.payload(),**changes})
    def test_owner_filter_transport(self):
        from unittest.mock import MagicMock
        fake=MagicMock()
        fake.open.return_value.__enter__.return_value.read.return_value=b'[]'
        with patch.object(tw,"_settings",return_value=("https://example.com","secret")),patch.object(tw,"build_opener",return_value=fake):
            tw.store({},123,"GET",{"teacher_id":"eq.456"})
            req=fake.open.call_args.args[0]
            self.assertIn("teacher_id=eq.123",req.full_url)
            self.assertNotIn("eq.456",req.full_url)

def jsonify_stub():
    return {"error":"unauthorized"}

if __name__=="__main__":unittest.main()
