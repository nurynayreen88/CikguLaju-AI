from collections import Counter
from unicodedata import normalize
from hashlib import sha256
from io import BytesIO
import os
import unittest
from unittest.mock import patch

import fitz
from flask import Flask
from PIL import Image

from rpt_2027.matematik import sk_documents
from web import rpt_2027_all_http as http
from web import rpt_dpk_cover_20261208 as cover
from web_v1_sessions import issue_session_ticket
from web_v1_telegram_auth_routes import COOKIE


class DpkWebCoverTest(unittest.TestCase):
    def test_signed_web_routes_and_exact_body(self):
        app=Flask(__name__)
        app.testing=True
        app.register_blueprint(http.create_all_rpt_blueprint())
        client=app.test_client()
        secret="isolated regression fixture only".ljust(40,".")
        people={21:{"telegram_user_id":21,"authenticated":True,"free_remaining":10},
                22:{"telegram_user_id":22,"authenticated":True,"rakan_pembangun":True}}
        buf=BytesIO()
        Image.new("RGB",(90,120),(22,50,110)).save(buf,format="PNG")
        school="SEKOLAH KEBANGSAAN TAMAN SERI PERMAI INDAH DAN SETIA JAYA"
        teacher="Nurul Ain Maisarah binti Muhammad Syafiq Ahmad"
        identity={"school":school,"teacher":teacher,"logo":buf.getvalue()}
        config={"CIKGULAJU_WEB_SESSION_SECRET":secret,"account_backend":"supabase"}
        with patch.dict(os.environ,{cover.FLAG:"1","CIKGULAJU_RPT_DPK_WEEKLY_20261210":"0"}), \
             patch("web_v1_telegram_auth_routes._config",return_value=config), \
             patch("web_v1_telegram_auth_routes._lookup",side_effect=lambda _,uid:people.get(uid)), \
             patch("web.rpt_school_cover.school_identity",return_value=identity) as fetch_identity:
            for year in (2,3):
                url=f"/api/rpt/2027/all/matematik_dpk/{year}"
                raw=sk_documents.document_path(year,dpk=True).read_bytes()
                client.delete_cookie(COOKIE)
                self.assertEqual(client.get(url+".pdf").status_code,401)
                for uid in (21,22):
                    client.set_cookie(COOKIE,issue_session_ticket(uid,secret))
                    fetch_identity.reset_mock()
                    response=client.get(url+".pdf?school_name=WRONG&teacher=WRONG")
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.mimetype,"application/pdf")
                    self.assertEqual(response.headers["X-RPT-Source-SHA256"],sha256(response.data).hexdigest())
                    self.assertEqual(response.headers["X-RPT-Original-Source-SHA256"],sk_documents.DPK_DIGESTS[year])
                    self.assertEqual(response.headers["X-RPT-Personalization-Mode"],"server-unified-v1")
                    self.assertIn("no-store",response.headers["Cache-Control"])
                    self.assertIn(sk_documents.DPK_FILE_TEMPLATE % year,response.headers["Content-Disposition"])
                    self.assertEqual(response.headers["X-RPT-Personalization-Applied"],"1" if uid==22 else "0")
                    with fitz.open(stream=response.data,filetype="pdf") as out, fitz.open(stream=raw,filetype="pdf") as src:
                        self.assertEqual(len(out),len(src))
                        front=" ".join(normalize("NFKC",out[0].get_text()).split())
                        self.assertIn(f"MATEMATIK SK (DPK EDISI 3) TAHUN {year}",front)
                        self.assertNotIn("WRONG",front)
                        self.assertNotIn("Kumpulan",front)
                        removed=[]
                        for i in range(1,len(src)):
                            self.assertEqual(out[i].rect,src[i].rect)
                            self.assertEqual(out[i].get_links(),src[i].get_links())
                            old_words=src[i].get_text("words")
                            new_words=out[i].get_text("words")

                            def at_duration_column(w):
                                return abs(w[0]-147)<.1

                            def number(w):
                                return at_duration_column(w) and len(w[4])==3 and w[4].isdigit()

                            def key(w):
                                return tuple(round(v,1) for v in w[:2])+(w[4],)

                            removed.extend(int(w[4]) for w in old_words if number(w))
                            old=Counter(key(w) for w in old_words if not number(w)
                                        and not (at_duration_column(w) and w[4]=="Lesson"))
                            new=Counter(key(w) for w in new_words
                                        if not (at_duration_column(w) and w[4]=="Tempoh"))
                            self.assertEqual(old,new)
                            self.assertEqual(sum(at_duration_column(w) and w[4]=="Tempoh"
                                                 for w in new_words),1)
                        self.assertEqual(removed,list(range(1,118)))
                        if uid==22:
                            self.assertEqual(front.count(school),1)
                            self.assertEqual(front.count(teacher),1)
                            im,=out[0].get_image_info()
                            x0,y0,x1,y1=im["bbox"]
                            self.assertAlmostEqual((x0+x1)/2,out[0].rect.width/2,places=2)
                            self.assertTrue(y0>=75-.01 and y1<=143+.01)
                            fetch_identity.assert_called_once_with(config,22,allow_teacher_only=True)
                        else:
                            self.assertNotIn(school,front)
                            self.assertFalse(out[0].get_image_info())
                            fetch_identity.assert_not_called()
                    with patch.dict(os.environ,{cover.FLAG:"0"}):
                        self.assertEqual(client.get(url+".pdf").data,raw)
                        old_word_status=client.get(url+".docx").status_code
                    self.assertEqual(client.get(url+".docx").status_code,old_word_status)
                with patch("web.rpt_school_cover.school_identity",side_effect=OSError), self.assertLogs(cover.__name__,"WARNING"):
                    fallback=client.get(url+".pdf")
                self.assertEqual(fallback.data,raw)
                self.assertEqual(fallback.headers["X-RPT-Personalization-Allowed"],"1")
                self.assertNotIn("X-RPT-Personalization-Mode",fallback.headers)

    def test_unapproved_source_not_used(self):
        with patch.dict(os.environ,{cover.FLAG:"1","CIKGULAJU_RPT_DPK_WEEKLY_20261210":"0"}), patch("web.rpt_school_cover.school_identity") as fetch:
            self.assertIsNone(cover.approved_pdf(b"%PDF-unpinned",2,{"telegram_user_id":22},True))
            fetch.assert_not_called()


if __name__=="__main__":
    unittest.main()
