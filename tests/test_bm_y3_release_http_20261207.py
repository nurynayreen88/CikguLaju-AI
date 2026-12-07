"""Full protected API tests using controlled local teacher fixtures, never real quotas."""
import io,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask,jsonify
from docx import Document
import fitz
from web import unified_rph_web as api
from web import bm_y3_ordinary_review_pilot_20261207 as bank
from web import authoritative_http_source as authoritative
from web import rpt_word_master_remote as pdf_remote

class Source:
    def __init__(self,*unused):pass
    def list_bm_themes(self,year):return []
    def list_bm_units(self,year,t):return []
    def list_bm_topics(self,year,t,u):return []

def word_to_pdf(data,n,timeout):
    assert n==1
    soffice=shutil.which("libreoffice") or shutil.which("soffice")
    with tempfile.TemporaryDirectory() as scratch:
        p=Path(scratch)
        (p/"master.docx").write_bytes(data)
        subprocess.run([soffice,"-env:UserInstallation="+(p/"profile").as_uri(),
             "--headless","--convert-to","pdf","--outdir",scratch,str(p/"master.docx")],
            check=True, timeout=timeout,capture_output=True)
        return (p/"master.pdf").read_bytes()

class BM3HTTP(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.register_blueprint(api.create_blueprint())
        self.client=self.app.test_client()
        a=patch.object(authoritative,"AuthoritativeHttpCurriculumSource",Source);a.start();self.addCleanup(a.stop)
        patcher=patch.dict(os.environ,{bank.FLAG:"1"});patcher.start();self.addCleanup(patcher.stop)
        self.args=dict(year="3",subject="BM",unit=bank.APPROVED[1]["unit"],lesson="bm3rph-001",
                       teacher_class="3 Bestari",teacher_date="2027-01-12",teacher_start="08:00",
                       teacher_end="09:00",teacher_students="28")
    def test_signed_out_cannot_fetch_any_format(self):
        with patch.object(api,"_account",side_effect=lambda:(None,(jsonify({"code":"LOGIN_REQUIRED"}),401))):
            for route in ("availability","word","pdf"):
                r=self.client.get("/api/web/rph/"+route,query_string=self.args)
                self.assertEqual(r.status_code,401)
                self.assertNotIn(r.mimetype,("application/pdf","application/vnd.openxmlformats-officedocument.wordprocessingml.document"))
    def test_paid_authenticated_word_pdf_and_time_metadata(self):
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":1111},None)),patch.object(api,"_has_paid_access",return_value=True),patch.object(pdf_remote,"convert",side_effect=word_to_pdf):
            availability=self.client.get("/api/web/rph/availability",query_string=self.args)
            self.assertEqual(availability.status_code,200,availability.get_data(as_text=True))
            self.assertEqual(availability.get_json()["generator"],bank.SOURCE)
            for ext in ("word","pdf"):
                r=self.client.post("/api/web/rph/"+ext,query_string=self.args,json={"reflection":"25 daripada 28 murid mencapai kriteria."})
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.headers.get("X-RPH-Generator"),bank.SOURCE)
                self.assertEqual(r.headers.get("X-RPH-Access-Mode"),"paid")
                self.assertNotIn("X-RPH-Trial-Remaining",r.headers)
                if ext=="word":
                    d=Document(io.BytesIO(r.data));self.assertEqual(len(d.tables),4)
                    txt="\n".join(c.text for t in d.tables for row in t.rows for c in row.cells)
                else:
                    with fitz.open(stream=r.data,filetype="pdf") as pdf:
                        self.assertEqual(len(pdf),1)
                        txt=pdf[0].get_text()
                for term in ("Suria Pagi","3 Bestari","12/01/2027","Selasa","08:00 - 09:00","25 daripada 28"):
                    self.assertIn(term,txt)
    def test_trial_exhausted_and_pk_jr_denied(self):
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":1111},None)),patch.object(api,"_has_paid_access",return_value=False):
            r=self.client.get("/api/web/rph/pdf",query_string=self.args)
            self.assertEqual(r.status_code,403)
            self.assertEqual(r.get_json()["code"],"FREE_TRIAL_EXHAUSTED")
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":1111},None)),patch.object(api,"_has_paid_access",return_value=True):
            for n in sorted(bank.HELD):
                r=self.client.get("/api/web/rph/word",query_string={**self.args,"lesson":f"bm3rph-{n:03d}"})
                self.assertEqual(r.status_code,503)
                self.assertEqual(r.get_json()["code"],"BM_Y3_PILOT_NOT_AVAILABLE")


    def test_later_and_activitybook_lessons_download_from_their_units(self):
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":1111},None)),patch.object(api,"_has_paid_access",return_value=True):
            for n in (6,54,165):
                row=bank.APPROVED[n]
                query=dict(self.args,unit=row["unit"],lesson=f"bm3rph-{n:03d}")
                r=self.client.get("/api/web/rph/word",query_string=query)
                self.assertEqual(r.status_code,200,r.get_data(as_text=True) if r.status_code!=200 else "")
                self.assertEqual(r.headers.get("X-RPH-Generator"),bank.SOURCE)
                doc=Document(io.BytesIO(r.data))
                self.assertIn(row["title"],doc.tables[0].cell(0,0).text)

if __name__=="__main__":unittest.main()
