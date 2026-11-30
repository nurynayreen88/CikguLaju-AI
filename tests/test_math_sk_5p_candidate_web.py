"""Isolated Math SK 5P delivery tests; no real sessions or quota writes."""
import json
import unittest
from unittest.mock import patch
from contextlib import ExitStack
from io import BytesIO
from flask import Flask
from docx import Document
import fitz
from web import math_sk_5p_candidate_web as candidate
from web import math_sk_5p_candidate_selection as selection
from web.math_sk_5p_batch_expansion import NEW_IDS, record_for, UNIT_NAMES
from web.math_sk_5p_hour_batch import HOUR_IDS, record_for as hour_record_for
from web_v1_sessions import issue_session_ticket

SECRET="test-only-math-sk-5p-candidate-not-production"
UNIT="m"+"a"*24

class CandidateTest(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.testing=True
        self.app.register_blueprint(candidate.create_blueprint())
        self.app.register_blueprint(candidate.create_blueprint(published=True))
        self.client=self.app.test_client()
        self.records=json.loads(selection.BANK.read_text())["records"]+[record_for(x) for x in sorted(NEW_IDS)]
        self.records.extend(hour_record_for(lesson) for lesson in sorted(HOUR_IDS))
        self.assertEqual(len({r["lesson_id"] for r in self.records}),117)
        self.account={"telegram_user_id":42,"authenticated":True,"free_remaining":10,"rakan_pembangun":True}
        stack=ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(candidate,"_config",return_value={
            "account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":SECRET,
            "supabase_url":"https://example.invalid","supabase_key":"test-only"}))
        stack.enter_context(patch.object(candidate,"_lookup",return_value=self.account))
        self.debit=stack.enter_context(patch.object(candidate,"debit_shared_trial",return_value={"ok":True,"remaining":9}))
        self.native=stack.enter_context(patch.object(selection.native,"_read",side_effect=self.identity))
        stack.enter_context(patch.object(selection.native,"verified_native_sequence_available",return_value=True))
    def identity(self,endpoint,args,**kwargs):
        r=next(x for x in self.records if x["lesson_id"]==args["lesson"])
        return {"available":True,"year":4,"subject":"MATH","unit":args["unit"],"token":r["lesson_id"],
                "unit_title":UNIT_NAMES[r["sp_codes"][0][0]],
                "topic":r["title"],"standards":[{"sk":s.rsplit(".",1)[0],"sp":s} for s in r["sp_codes"]]}
    def payload(self,r,fmt="word",**updates):
        return {"year":4,"subject":"MATH","unit":UNIT,"lesson":r["lesson_id"],"format":fmt,"rph_variant":"5p",**updates}
    def post(self,r,fmt="word",**updates):
        return self.client.post(candidate.URL,json=self.payload(r,fmt,**updates),headers={"Origin":candidate.ORIGIN})
    def login(self):
        self.client.set_cookie(candidate.COOKIE,issue_session_ticket(42,SECRET))
    def test_all_117_personalized_downloads(self):
        self.login()
        for r in self.records:
            for fmt in ("word","pdf"):
                response=self.post(r,fmt,teacher_class="4 Amanah",teacher_students="30",teacher_start="08:00",teacher_end="09:00" if r["duration_minutes"] == 60 else "08:30",reflection_mode="manual",reflection="Semakan hasil kerja individu.")
                self.assertEqual(response.status_code,200,(r["lesson_id"],fmt,response.get_json(silent=True)))
                if fmt=="word":
                    doc=Document(BytesIO(response.data))
                    self.assertIn("4 Amanah",doc.tables[0].cell(1,0).text)
                    self.assertEqual(doc.tables[0].cell(20,1).text,"Semakan hasil kerja individu.")
                else:
                    with fitz.open(stream=response.data,filetype="pdf") as doc:
                        self.assertEqual(len(doc),1)
                        self.assertIn("4 Amanah",doc[0].get_text())
                self.assertEqual(response.headers["Cache-Control"],"no-store, private")
        self.debit.assert_not_called()
    def test_auth_quota_and_drift(self):
        r=self.records[0]
        self.assertEqual(self.post(r).status_code,401)
        self.login()
        self.assertEqual(self.client.post(candidate.URL,json=self.payload(r)).status_code,403)
        self.account.update(rakan_pembangun=False)
        self.assertEqual(self.post(r,teacher_students="999").status_code,400)
        self.debit.assert_not_called()
        self.assertEqual(self.post(r).status_code,200)
        self.debit.assert_called_once()
        self.account["free_remaining"]=0
        self.assertEqual(self.post(r).status_code,403)
        self.account["free_remaining"]=10
        self.native.side_effect=lambda *a,**kw: {"available":False}
        self.assertEqual(self.post(r).status_code,503)
        self.debit.assert_called_once()
        self.app.testing=False
        self.assertEqual(self.post(r).status_code,404)


    def test_published_117_only_and_no_charge_on_denial(self):
        from web.math_sk_5p_release import FLAG, is_released
        self.login()
        url="/api/kssr/sk/math/5p/download"
        available="/api/kssr/sk/math/5p/available"
        def post(r,fmt="word",**updates):
            return self.client.post(url,json=self.payload(r,fmt,**updates),headers={"Origin":candidate.ORIGIN})
        with patch.dict("os.environ",{FLAG:"1"}):
            for r in self.records:
                self.assertTrue(is_released(4,r["lesson_id"]))
                params={k:v for k,v in self.payload(r).items() if k in ("year","subject","unit","lesson")}
                resp=self.client.get(available,query_string=params)
                self.assertEqual(resp.status_code,200)
                self.assertEqual(resp.get_json()["status"],"INTERNAL-REVIEWED")
                for fmt in ("word","pdf"):
                    response=post(r,fmt,teacher_class="4 Amanah",teacher_students="30",reflection_mode="manual",reflection="Semakan hasil kerja individu.")
                    self.assertEqual(response.status_code,200,(r["lesson_id"],fmt,response.get_json(silent=True)))
                    self.assertEqual(response.headers["X-RPH-QA-Status"],"INTERNAL-REVIEWED")
                    self.assertNotIn("DRAF_QA",response.headers["Content-Disposition"])
                    if fmt=="word":
                        doc=Document(BytesIO(response.data))
                        self.assertNotIn("DRAF QA", " ".join(p.text for p in doc.paragraphs))
                    else:
                        with fitz.open(stream=response.data,filetype="pdf") as doc:
                            self.assertEqual(len(doc),1)
                            self.assertNotIn("DRAF QA",doc[0].get_text())
            self.assertEqual(post(self.records[0],lesson="SK27-MATH-Y4-L118").status_code,404)
            self.assertEqual(post(self.records[0],year=5).status_code,404)
            self.debit.assert_not_called()
            self.account.update(rakan_pembangun=False)
            self.assertEqual(post(self.records[0]).status_code,200)
            self.debit.assert_called_once()
        with patch.dict("os.environ",{FLAG:"0"}):
            self.assertEqual(post(self.records[0]).status_code,404)
            self.debit.assert_called_once()

if __name__=="__main__":
    unittest.main()
