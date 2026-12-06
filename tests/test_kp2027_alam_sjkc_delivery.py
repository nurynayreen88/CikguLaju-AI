import os
import unittest
from io import BytesIO
from unittest.mock import patch, Mock
from flask import Flask
from web import kp2027_alam_sjkc_y1 as alam
from web import kp2027_moral_y1_rph_web as delivery

class AlamSjkcDelivery(unittest.TestCase):
    def test_inventory(self):
        rows=alam.inventory()
        self.assertEqual(list(rows),list(range(1,94)))
        self.assertEqual(len({r["standards"][0]["code"] for r in rows.values()}),83)
        self.assertEqual(len(alam.public_items(rows)),93)

    def test_private_gate(self):
        app=Flask(__name__)
        app.register_blueprint(delivery.create_blueprint(alam_sjkc=True))
        c=app.test_client()
        base="/api/kp2027/sjkc/tahun-1/alam-dan-manusia-sjkc"
        with patch.dict(os.environ,{alam.FLAG:"0"}):
            self.assertEqual(c.get(base+"/available").status_code,503)
        with patch.dict(os.environ,{alam.FLAG:"1"}):
            self.assertEqual(c.post(base+"/download",json={"lesson":1,"format":"word"}).status_code,403)
            with patch.object(delivery,"_config",return_value=None):
                self.assertEqual(c.get(base+"/available").status_code,503)

    def test_auth_and_quota_fail_closed(self):
        app=Flask(__name__)
        app.register_blueprint(delivery.create_blueprint(alam_sjkc=True))
        c=app.test_client()
        base="/api/kp2027/sjkc/tahun-1/alam-dan-manusia-sjkc"
        config={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test-only",
                "supabase_url":"https://example.invalid","supabase_key":"test-only"}
        headers={"Origin":delivery.ORIGIN}
        with patch.dict(os.environ,{alam.FLAG:"1"}), patch.object(delivery,"_config",return_value=config):
            with patch.object(delivery,"verify_session_ticket",return_value=None):
                self.assertEqual(c.get(base+"/available").status_code,401)
            account={"authenticated":True,"telegram_user_id":7,"free_remaining":1}
            with patch.object(delivery,"verify_session_ticket",return_value=7),patch.object(delivery,"_lookup",return_value=account),patch.object(delivery,"has_active_paid_access",return_value=False):
                result=c.get(base+"/available")
                self.assertEqual(result.status_code,200)
                self.assertEqual(result.get_json()["lessons"],list(range(1,94)))
                with patch.object(alam,"render_pair",side_effect=ValueError("QA")) as render,patch.object(delivery,"authorize_rendered_document") as debit:
                    response=c.post(base+"/download",json={"lesson":1,"format":"pdf"},headers=headers)
                    self.assertEqual(response.status_code,503)
                    debit.assert_not_called()
                account["free_remaining"]=0
                with patch.object(alam,"render_pair") as render:
                    response=c.post(base+"/download",json={"lesson":1,"format":"pdf"},headers=headers)
                    self.assertEqual(response.status_code,403)
                    render.assert_not_called()
                self.assertEqual(c.post(base+"/download",json={"lesson":94,"format":"pdf"},headers=headers).status_code,404)

    def test_personalized_word(self):
        from docx import Document
        row=alam.inventory()[48]
        out=BytesIO()
        alam.word_builder().rph_word(row,out,{"Kelas":"1 QA","Refleksi":"Refleksi ujian."})
        d=Document(BytesIO(out.getvalue()))
        text="\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
        for v in (alam.LABEL,"1 QA","Refleksi ujian.",row["standards"][0]["code"],"Aktiviti 3:"):
            self.assertIn(v,text)
        self.assertNotIn("Kumpulan A",text)

    def test_metadata_import_without_docx(self):
        import subprocess,sys
        subprocess.run([sys.executable,"-c",'import sys; sys.modules["docx"]=None; from web import kp2027_alam_sjkc_y1 as p; assert p.LABEL=="Alam dan Manusia SJKC"'],check=True)

if __name__=="__main__":
    unittest.main()
