from hashlib import sha256
from io import BytesIO
from pathlib import Path
from unittest import TestCase,skipUnless
from unittest.mock import patch
import os,shutil
import fitz
from docx import Document
from flask import Flask
from web import rpt_2027_all_http as http
from web import rpt_sjk_approved_cover_20261208 as cover
from web import rpt_sjk_bm_expanded_20261209 as expanded
from web_v1_sessions import issue_session_ticket
from web_v1_telegram_auth_routes import COOKIE

class SJKExpanded(TestCase):
    def test_date_and_body_preservation(self):
        for year,count in expanded._ROWS.items():
            root=Path(http.ROOT)/"sjkc"/"bahasa_melayu"
            p=root/f"RPT_2027_Bahasa_Melayu_SJK_Tahun_{year}.docx"
            raw=p.read_bytes()
            self.assertEqual(sha256(raw).hexdigest(),cover.ENTRIES["sjkc","bahasa-melayu",year][3]["docx"])
            draft=expanded.build(raw,year,expanded._data("standards.json",expanded._CATALOG_SHA),
                expanded._data("page-breaks.json",expanded._SPLIT_SHA))
            d=Document(BytesIO(draft))
            ts=[t for t in d.tables if t.rows[0].cells[0].text=="Unit dan tajuk"]
            self.assertEqual(sum(1 for t in ts for r in t.rows[1:] if len(r._tr.tc_lst)==4),count)
            self.assertEqual(sum(1 for t in ts for r in t.rows[1:] if len(r._tr.tc_lst)==1),44)
            self.assertEqual(sum(p.text.startswith("Cuti ") for p in d.paragraphs),5)
            self.assertTrue(all("Standard Kandungan dan Standard Pembelajaran" in t.rows[0].cells[1].text for t in ts))

    @skipUnless(shutil.which("soffice") or shutil.which("libreoffice"),"requires matching LibreOffice")
    def test_download_pair_after_access_check(self):
        app=Flask(__name__);app.testing=True
        app.register_blueprint(http.create_all_rpt_blueprint())
        c=app.test_client()
        secret="local expanded SJK RPT test".ljust(40,".")
        profiles={31:{"telegram_user_id":31,"authenticated":True,"free_remaining":10},
                  32:{"telegram_user_id":32,"authenticated":True,"rakan_pembangun":True}}
        cfg={"CIKGULAJU_WEB_SESSION_SECRET":secret,"account_backend":"supabase"}
        with patch.dict(os.environ,{cover.FLAG:"1","CIKGULAJU_RPT_SJK_BM_REPEAT_HEADERS":"1","CIKGULAJU_RPT_SJK_BM_EXPANDED":"1"}), \
             patch("web_v1_telegram_auth_routes._config",return_value=cfg), \
             patch("web_v1_telegram_auth_routes._lookup",side_effect=lambda _,uid:profiles.get(uid)), \
             patch("web.rpt_school_cover.school_identity",return_value={"school":"Sekolah Ujian","teacher":"Guru Ujian"}):
            for y,pages in expanded._EXPECTED_PAGES.items():
                url=f"/api/rpt/2027/sjkc/bahasa-melayu/{y}"
                c.delete_cookie(COOKIE)
                self.assertEqual(c.get(url+".pdf").status_code,401)
                c.set_cookie(COOKIE,issue_session_ticket(31,secret))
                self.assertEqual(c.get(url+".docx").status_code,403)
                c.set_cookie(COOKIE,issue_session_ticket(32,secret))
                with patch.dict(os.environ,{"CIKGULAJU_RPT_SJK_BM_EXPANDED":"0"}):
                    original=c.get(url+".pdf")
                    self.assertNotIn("X-RPT-BM-SJK-Layout",original.headers)
                for fmt in ("docx","pdf"):
                    r=c.get(url+"."+fmt)
                    self.assertEqual(r.status_code,200)
                    self.assertEqual(r.headers.get("X-RPT-BM-SJK-Layout"),"grouped-standards-v1")
                    self.assertEqual({x.strip() for x in r.headers["Cache-Control"].split(",")},{"private","no-store"})
                    if fmt=="pdf":
                        with fitz.open(stream=r.data,filetype="pdf") as book:
                            self.assertEqual(len(book),pages)
                            self.assertIn("Guru Ujian",book[0].get_text())
                    else:
                        self.assertTrue(any(p.text.strip()=="Cuti persekolahan 2027" for p in Document(BytesIO(r.data)).paragraphs))
