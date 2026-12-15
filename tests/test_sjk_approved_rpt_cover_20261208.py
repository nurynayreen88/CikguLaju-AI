from hashlib import sha256
from io import BytesIO
import os
from unittest import TestCase
from unittest.mock import patch
import fitz
from docx import Document
from flask import Flask
from web import rpt_2027_all_http as http
from web import rpt_sjk_approved_cover_20261208 as m
from web_v1_sessions import issue_session_ticket
from web_v1_telegram_auth_routes import COOKIE

NOTE="Catatan dan rujukan daripada muka depan asal"
class SJKApproved(TestCase):
    def test_all_web_routes_and_original_content(self):
        app=Flask(__name__);app.testing=True
        app.register_blueprint(http.create_all_rpt_blueprint())
        c=app.test_client()
        secret="isolated SJK test session only".ljust(40,".")
        profiles={31:{"telegram_user_id":31,"authenticated":True,"free_remaining":10},
                  32:{"telegram_user_id":32,"authenticated":True,"rakan_pembangun":True}}
        cfg={"CIKGULAJU_WEB_SESSION_SECRET":secret,"account_backend":"supabase"}
        identity={"school":"Sekolah Ujian CikguLaju","teacher":"Nurul Maisarah Ahmad"}
        with patch.dict(os.environ,{m.FLAG:"1","CIKGULAJU_RPT_SJK_BM_REPEAT_HEADERS":"1","CIKGULAJU_RPT_SJK_BM_EXPANDED":"0"}), \
            patch("web_v1_telegram_auth_routes._config",return_value=cfg), \
            patch("web_v1_telegram_auth_routes._lookup",side_effect=lambda _,uid:profiles.get(uid)), \
            patch("web.rpt_school_cover.school_identity",return_value=identity):
            for key,(_,label,strips,pins) in m.ENTRIES.items():
                school,slug,year=key
                with self.subTest(key=key):
                    first=f"/api/rpt/2027/{school}/{slug}/{year}"
                    c.delete_cookie(COOKIE)
                    self.assertEqual(c.get(first+".pdf").status_code,401)
                    c.set_cookie(COOKIE,issue_session_ticket(31,secret))
                    for fmt in ("pdf","docx"):self.assertEqual(c.get(first+"."+fmt).status_code,403)
                    c.set_cookie(COOKIE,issue_session_ticket(32,secret))
                    for fmt in ("pdf","docx"):
                        with patch.dict(os.environ,{m.FLAG:"0"}):
                            base=c.get(first+"."+fmt)
                        updated=c.get(first+"."+fmt)
                        self.assertEqual(updated.status_code,200)
                        self.assertEqual(updated.headers["X-RPT-Original-Source-SHA256"],pins[fmt])
                        self.assertEqual(updated.headers["X-RPT-Source-SHA256"],sha256(updated.data).hexdigest())
                        self.assertEqual(updated.headers["Content-Disposition"],base.headers["Content-Disposition"])
                        if fmt=="pdf":
                            self.assertEqual(updated.headers["X-RPT-Personalization-Mode"],"server-unified-v1")
                            with fitz.open(stream=base.data,filetype="pdf") as a,fitz.open(stream=updated.data,filetype="pdf") as b:
                                front=" ".join(b[0].get_text().split())
                                self.assertIn(f"{label.upper()} TAHUN {year}",front)
                                self.assertIn(identity["school"],front)
                                self.assertIn(identity["teacher"],front)
                                self.assertEqual(len(a)+1,len(b))
                                self.assertEqual(a.get_toc(),b.get_toc())
                                for j in range(1,len(a)):
                                    self.assertEqual(a[j].get_text(),b[j].get_text())
                                    self.assertEqual(a[j].get_pixmap().digest,b[j].get_pixmap().digest)
                                abc=" ".join(b[-1].get_text().split())
                                self.assertIn(NOTE,abc)
                                for y0,y1 in strips:
                                    t=" ".join(a[0].get_textbox(fitz.Rect(30,y0,a[0].rect.width-30,y1)).split())
                                    self.assertIn(t,abc)
                        else:
                            x,y=Document(BytesIO(base.data)),Document(BytesIO(updated.data))
                            self.assertTrue(y.tables)
                            self.assertEqual([t._tbl.xml for t in x.tables[-len(y.tables):]],[t._tbl.xml for t in y.tables])
                            self.assertTrue(any(p.text==NOTE for p in y.paragraphs))

