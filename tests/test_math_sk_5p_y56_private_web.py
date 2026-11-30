"""Test all 234 private identity selections and representative delivery paths."""
import unittest
from unittest.mock import patch, Mock
from io import BytesIO
from flask import Flask
from docx import Document
import fitz
from web import math_sk_5p_y56_private_web as route
from web import math_sk_5p_y56_private_selection as selection
from web import math_sk_5p_y56_private as bank
from web_v1_sessions import issue_session_ticket

SECRET="test-only-math-sk-y56-private-secret"
UNIT="m"+"a"*24

class DeliveryTest(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.testing=True
        self.account={"telegram_user_id":42,"authenticated":True,"free_remaining":10,"rakan_pembangun":True}
        self.authorize=Mock(side_effect=lambda a,u,d:{"allowed":True,"remaining":None if a["rakan_pembangun"] else a["free_remaining"]-1})
        self.app.register_blueprint(route.create_blueprint(account_config=lambda:{"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":SECRET},account_lookup=lambda config,uid:self.account,authorize=self.authorize))
        self.client=self.app.test_client()
        self.identity=Mock(side_effect=self.native_identity)
        for p in (patch.object(selection.native,"_read",self.identity),patch.object(selection.native,"verified_native_sequence_available",return_value=True)):
            p.start()
            self.addCleanup(p.stop)
    def native_identity(self,endpoint,args,**kwargs):
        source,_,item=bank.candidate(args["lesson"])
        y=item["year"]
        unit=int(item["sp_codes"][0].split(".")[0])
        return {"available":True,"year":y,"subject":"MATH","unit":args["unit"],"token":item["lesson_id"],"topic":item["title"],"unit_title":"Pengurusan data dan kebolehjadian" if (y,unit)==(6,8) else selection.UNITS[unit],"standards":[{"sk":source["sk"].split()[0],"sp":sp} for sp in item["sp_codes"]]}
    def login(self):
        self.client.set_cookie(route.COOKIE,issue_session_ticket(42,SECRET))
    def payload(self,lesson,fmt="word",**changes):
        return {"year":int(lesson.split("-")[2][1:]),"subject":"MATH","unit":UNIT,"lesson":lesson,"format":fmt,"rph_variant":"5p",**changes}
    def post(self,lesson,fmt="word",**changes):
        return self.client.post(route.URL,json=self.payload(lesson,fmt,**changes),headers={"Origin":route.ORIGIN})
    def test_all_available(self):
        self.login()
        for lesson in sorted(bank.IDS):
            p=self.payload(lesson)
            response=self.client.get(route.AVAILABILITY_URL,query_string={k:p[k] for k in ("year","subject","unit","lesson")})
            self.assertEqual(response.status_code,200,lesson)
            self.assertEqual(response.json["status"],"DRAFT-NOT-FOR-TEACHING")
        self.authorize.assert_not_called()
    def test_four_slot_year_combinations(self):
        self.login()
        for year in (5,6):
            for minutes in (30,60):
                lesson=next(k for k in sorted(bank.IDS) if f"Y{year}" in k and bank.candidate(k)[2]["duration_minutes"]==minutes)
                for fmt in ("word","pdf"):
                    resp=self.post(lesson,fmt,teacher_class=f"{year} Amanah",teacher_students="30",teacher_start="08:00",teacher_end="08:30" if minutes==30 else "09:00",reflection_mode="manual",reflection="Semak hasil murid.")
                    self.assertEqual(resp.status_code,200,(lesson,fmt,resp.get_json(silent=True)))
                    self.assertIn("_DRAF_QA",resp.headers["Content-Disposition"])
                    self.assertEqual(resp.headers["Cache-Control"],"no-store, private")
                    if fmt=="word":
                        doc=Document(BytesIO(resp.data))
                        self.assertEqual(doc.tables[0].cell(20,1).text,"Semak hasil murid.")
                    else:
                        with fitz.open(stream=resp.data,filetype="pdf") as doc:
                            self.assertEqual(len(doc),1)
                            self.assertIn("DRAF QA DALAMAN",doc[0].get_text())
    def test_access_fail_closed(self):
        lesson="SK27-MATH-Y5-L001"
        self.assertEqual(self.post(lesson).status_code,401)
        self.login()
        self.assertEqual(self.client.post(route.URL,json=self.payload(lesson)).status_code,403)
        self.assertEqual(self.post(lesson,teacher_students="999").status_code,400)
        self.assertEqual(self.post(lesson,year=6).status_code,503)
        self.authorize.assert_not_called()
        self.account.update(rakan_pembangun=False,free_remaining=0)
        self.assertEqual(self.post(lesson).status_code,403)
        self.account["free_remaining"]=10
        self.identity.side_effect=lambda *a,**k:{"available":False}
        self.assertEqual(self.post(lesson).status_code,503)
        self.authorize.assert_not_called()
        self.identity.side_effect=self.native_identity
        self.assertEqual(self.post(lesson).headers["X-RPH-Trial-Remaining"],"9")
        self.authorize.assert_called_once()
        self.app.testing=False
        self.assertEqual(self.post(lesson).status_code,404)
        self.app.testing=True
        with patch.dict("os.environ",{"RENDER_SERVICE_ID":"fake"}):
            self.assertEqual(self.post(lesson).status_code,404)
        self.authorize.assert_called_once()
