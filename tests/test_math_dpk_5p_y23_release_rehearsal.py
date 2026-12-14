"""Production-route rehearsal using simulated approval only. No production writes."""
import unittest
from unittest.mock import patch
from flask import Flask
from web import math_dpk_5p_y23_release as release
from web import math_dpk_5p_y23_private as bank
from web import math_dpk_5p_y23_private_web as route
from web import math_dpk_5p_y23_private_selection as selection
from web_v1_sessions import issue_session_ticket
from io import BytesIO
from docx import Document
import fitz

SECRET="test-only-y23-release-rehearsal-fixture-not-production"
UNIT="d"+"a"*24
LESSON="SK27-DPK3-MATH-Y2-L001"

def fixture(lesson):
    source,c,item=bank.candidate(lesson)
    return {"schema":"math-dpk-y23-5p-release-v1","status":"APPROVED","records":[{"lesson_id":lesson,"year":item["year"],"academic_review":True,"print_review":True,"native_authenticated_review":True,"approved":True,"fingerprint":release.fingerprint(source,c,item)}]}

class ReleaseRehearsal(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.testing=True
        self.client=self.app.test_client()
        self.account={"telegram_user_id":42,"authenticated":True,"rakan_pembangun":True,"free_remaining":10}
        for p in (patch.object(route,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":SECRET,"supabase_url":"https://example.invalid","supabase_key":"test-only"}),patch.object(route,"_lookup",return_value=self.account),patch.dict("os.environ",{route.FLAG:"1"})):
            p.start()
            self.addCleanup(p.stop)
        p=patch.object(route,"debit_shared_trial",return_value={"ok":True,"remaining":9})
        self.debit=p.start()
        self.addCleanup(p.stop)
        self.app.register_blueprint(route.create_blueprint(published=True))
        self.client.set_cookie(route.COOKIE,issue_session_ticket(42,SECRET))
    def post(self,lesson=LESSON,fmt="pdf",**kw):
        payload={"year":int(lesson.split("-")[3][1:]),"subject":"MATH_DPK3","unit":UNIT,"lesson":lesson,"format":fmt,"rph_variant":"5p",**kw}
        return self.client.post("/api/kssr/sk/math-dpk/5p/download",json=payload,headers={"Origin":route.ORIGIN})
    def test_real_manifest_empty_even_if_flag_on(self):
        with patch.dict("os.environ",{release.FLAG:"1"}):
            self.assertEqual(release._manifest()["records"],[])
            self.assertFalse(release.is_released(2,LESSON))
            self.assertEqual(self.post().status_code,404)
            self.debit.assert_not_called()
    def test_rehearsal_approval_fingerprint_and_download(self):
        for lesson in (LESSON,"SK27-DPK3-MATH-Y3-L007"):
            data=fixture(lesson)
            item=bank.candidate(lesson)[2]
            with patch.dict("os.environ",{release.FLAG:"0"}),patch.object(release,"_manifest",return_value=data):
                self.assertEqual(self.post(lesson).status_code,404)
            with patch.dict("os.environ",{release.FLAG:"1"}),patch.object(release,"_manifest",return_value=data),patch.object(route,"select_private",return_value=item):
                for fmt in ("word","pdf"):
                    resp=self.post(lesson,fmt,teacher_class="Amanah",reflection_mode="manual",reflection="Semak hasil murid.")
                    self.assertEqual(resp.status_code,200)
                    self.assertEqual(resp.headers["X-RPH-QA-Status"],"INTERNAL-REVIEWED")
                    if fmt=="word":
                        doc=Document(BytesIO(resp.data))
                        self.assertNotIn("DRAF QA"," ".join([*(c.text for t in doc.tables for row in t.rows for c in row.cells),*(p.text for p in doc.paragraphs)]))
                    else:
                        with fitz.open(stream=resp.data,filetype="pdf") as doc:
                            self.assertEqual(len(doc),1)
                            self.assertNotIn("DRAF QA",doc[0].get_text())
                self.debit.assert_not_called()
                self.account["rakan_pembangun"]=False
                self.assertEqual(self.post(lesson).status_code,200)
                self.debit.assert_called_once()
                self.debit.reset_mock()
                self.account["rakan_pembangun"]=True
                data["records"][0]["fingerprint"]="0"*64
                self.assertEqual(self.post(lesson).status_code,404)
                self.debit.assert_not_called()
                data["records"][0]["fingerprint"]=fixture(lesson)["records"][0]["fingerprint"]
                data["records"][0]["academic_review"]=False
                self.assertEqual(self.post(lesson).status_code,404)
                self.debit.assert_not_called()
