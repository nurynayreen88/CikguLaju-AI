from hashlib import sha256
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json
import os

from docx import Document
from flask import Flask
from web import kssr_bcsk_t2_reviewed as b
from web import unified_rph_web as u

STAGE = Path(os.environ.get("CIKGULAJU_BCSK_TEST_ASSETS", "/tmp/bcsk2-private-staging"))
TEACHER = dict.fromkeys(("class", "date", "time", "students"), "")
PARAMS = {"year": "2", "subject": b.SUBJECT, "unit": "u00", "lesson": "001"}


class ReviewedBCSK(TestCase):
    def tearDown(self):
        b._ready.cache_clear()

    def account(self, paid=True):
        return {"telegram_user_id": 555, "authenticated": True,
                "rakan_pembangun": paid, "free_remaining": 0}

    def client(self):
        app = Flask(__name__)
        app.testing = True
        app.register_blueprint(u.create_blueprint())
        return app.test_client()

    def load(self, name, limit):
        raw = (STAGE / name).read_bytes()
        self.assertLessEqual(len(raw), limit)
        return raw

    def test_curriculum_and_marker(self):
        units = b.choices()
        self.assertEqual(len(units), 13)
        self.assertEqual([a["value"] for k in units for a in b.choices(k["value"])],
                         [f"{i:03}" for i in range(1,97)])
        with patch.object(b, "_get", return_value=b'{}') as store:
            self.assertFalse(b.ready(2))
            self.assertFalse(b.ready(3))
            store.assert_called_once()
        with self.assertRaises(b.NativeRPHUnavailable):
            b.selection("u99","001")

    def test_guest_never_reads_store_and_no_wrong_selection(self):
        c = self.client()
        with patch.object(u, "_account", return_value=(None, ("Authentication required",401))), patch.object(b, "_get") as store:
            self.assertEqual(c.get("/api/web/rph/availability",query_string=PARAMS).status_code,401)
            self.assertEqual(c.get("/api/web/rph/word",query_string=PARAMS).status_code,401)
            self.assertEqual(c.get("/api/rpt/2027/bcsk/2/pdf").status_code,401)
            store.assert_not_called()
        with patch.object(u, "_account", return_value=(self.account(), None)), patch.object(b,"ready",return_value=True):
            self.assertEqual(c.get("/api/web/rph/availability",query_string={**PARAMS,"unit":"u12"}).status_code,400)
            self.assertEqual(c.get("/api/web/rph/availability",query_string={**PARAMS,"year":3}).status_code,400)
        with patch.object(u, "_account", return_value=(self.account(False), None)), patch.object(b,"ready",return_value=True), patch.object(b,"rpt_document") as read:
            self.assertEqual(c.get("/api/rpt/2027/bcsk/2/word").status_code,403)
            self.assertEqual(c.get("/api/web/rph/word",query_string=PARAMS).status_code,403)
            read.assert_not_called()

    def test_paid_download_links_and_no_credit_charge(self):
        if not (STAGE / "live.json").is_file():
            self.skipTest("Authorized offline assets not mounted")
        c = self.client()
        with patch.object(u, "_account",return_value=(self.account(),None)), patch.object(b, "_get",side_effect=self.load) as store:
            x=c.get("/api/web/rph/availability",query_string=PARAMS)
            self.assertEqual(x.status_code,200)
            self.assertTrue(x.json["download_allowed"])
            rows=c.get("/api/web/rph/extra-materials",query_string=PARAMS).json["items"]
            self.assertEqual([x["url"] for x in rows],["/api/rpt/2027/bcsk/2/word","/api/rpt/2027/bcsk/2/pdf"])
            for fmt,ext in b.FORMATS.items():
                r=c.get(f"/api/web/rph/{fmt}",query_string=PARAMS)
                self.assertEqual(r.status_code,200,r.get_data()[:300])
                self.assertEqual(sha256(r.data).hexdigest(),b.ROWS["001"]["assets"][ext]["sha256"])
                self.assertEqual(r.headers["X-RPH-Access-Mode"],"paid")
                self.assertNotIn("X-RPH-Trial-Remaining",r.headers)
                q=c.get(f"/api/rpt/2027/bcsk/2/{fmt}")
                self.assertEqual(q.status_code,200)
                self.assertEqual(set(q.headers["Cache-Control"].split(", ")), {"private","no-store"})
            self.assertEqual({t.args[0] for t in store.call_args_list},{"live.json","001.docx","001.pdf","rpt.docx","rpt.pdf"})

    def test_all_96_exact_assets_and_class_panel(self):
        if not (STAGE / "live.json").is_file():
            self.skipTest("Authorized offline assets not mounted")
        filled={**TEACHER,"class":"2 Cemerlang Integrasi","date":"2027-01-06","time":"09:30 - 10:00","students":"14"}
        with patch.object(b,"_get",side_effect=self.load):
            for n, row in b.ROWS.items():
                sel={"year":2,"subject":b.SUBJECT,"source":b.SOURCE,
                     "unit":row["unit"],"lesson":n,"teacher":TEACHER}
                for fmt,ext in b.FORMATS.items():
                    self.assertEqual(sha256(b.document(sel,fmt).getvalue()).hexdigest(),row["assets"][ext]["sha256"])
                sel["teacher"]=filled
                revised = Document(b.document(sel,"word"))
                self.assertEqual([p.text for p in revised.tables[0].cell(0,2).paragraphs],
                                 ["班级\t: 2 Cemerlang Integrasi","日期\t: 2027-01-06","星期\t: 星期三","时间\t: 09:30 - 10:00","人数\t: 14"])
            with patch.object(b,"_get",return_value=b"damaged"), self.assertRaises(b.NativeRPHUnavailable):
                b.document(sel,"word")

    def test_production_catalog_routes(self):
        from tools.run_web_v1_preview import app
        import web_v1_sessions as session
        import web_v1_telegram_auth_routes as auth
        c = app.test_client()
        with (patch.object(auth, "_config", return_value={"CIKGULAJU_WEB_SESSION_SECRET": "synthetic"}),
             patch.object(auth, "_lookup", return_value=self.account()),
             patch.object(session, "verify_session_ticket", return_value=555),
             patch.object(b, "ready", return_value=False)):
            self.assertEqual(c.get("/api/options",query_string={**PARAMS,"kind":"units"}).status_code,503)
        with (patch.object(auth, "_config", return_value={"CIKGULAJU_WEB_SESSION_SECRET": "synthetic"}),
             patch.object(auth, "_lookup", return_value=self.account()),
             patch.object(session, "verify_session_ticket", return_value=555),
             patch.object(b, "ready", return_value=True)):
            y=c.get("/api/options",query_string={**PARAMS,"kind":"units","curriculum":"kssr"})
            self.assertEqual(y.status_code,200)
            units=y.json;self.assertEqual(len(units),13)
            seen=[]
            for row in units:
                d=c.get("/api/options",query_string={**PARAMS,"kind":"pdp","unit":row["value"]})
                self.assertEqual(d.status_code,200)
                seen.extend(a["value"] for a in d.json)
            self.assertEqual(seen,[f"{i:03}" for i in range(1,97)])
            self.assertEqual(c.get("/api/options",query_string={**PARAMS,"kind":"pdp","curriculum":"sjkc"}).status_code,400)
