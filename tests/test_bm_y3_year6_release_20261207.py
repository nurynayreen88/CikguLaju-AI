import io
import os
import unittest
from unittest.mock import patch
from docx import Document
from web import bm_y6_ordinary_release_20261207 as y6

class Empty:
    def list_bm_themes(self,y): return []
    def list_bm_units(self,y,t): return []
    def list_bm_topics(self,y,t,u): return []

class TestY6Catalogue(unittest.TestCase):
    def test_hierarchy_and_partition(self):
        source=Empty()
        with patch.dict(os.environ,{y6.FLAG:"1"}):
            seen=set()
            for t in y6.add_themes(source,6):
                for u in y6.add_units(source,6,t["value"]):
                    for label in y6.topics(source,6,t["value"],u["value"]):
                        options=y6.new_pdps(source,6,t["value"],u["value"],label["value"])
                        for x in options:
                            n=y6.resolve(6,u["value"],x["value"],source)
                            self.assertIn("BT m/s ",x["textbook_ref"])
                            self.assertEqual(x["pdp_no"],n)
                            self.assertNotIn(n,seen)
                            seen.add(n)
            self.assertEqual(seen,set(y6.APPROVED))
            self.assertEqual(len(seen),109)
            self.assertEqual(len(y6.PENDING),35)
            self.assertEqual(len(y6.HELD),21)
            for n in (y6.HELD | y6.PENDING):
                with self.assertRaises(ValueError):
                    y6.word(n,{})
            with self.assertRaises(ValueError):
                y6.resolve(3,"Unit 1: Saling Menyayangi","bm6rph-001",source)

    def test_word_format_and_teacher_profile(self):
        for n in (1,10,19):
            r=y6.APPROVED[n]
            doc=Document(io.BytesIO(y6.word(n,{"class":"6 Bestari","date":"2027-01-12","time":"08:00 - 09:00","students":"28"})))
            self.assertEqual([len(t.rows) for t in doc.tables],[1,8,3,2])
            self.assertEqual(doc.styles["Normal"].font.name,"Arial")
            self.assertIn("Tahun\t: 6",doc.tables[0].cell(0,0).text)
            self.assertIn(r["title"],doc.tables[0].cell(0,0).text)
            self.assertIn("6 Bestari",doc.tables[0].cell(0,1).text)
            self.assertIn("Selasa",doc.tables[0].cell(0,1).text)

class TestY6Http(unittest.TestCase):
    def test_protected_roundtrip(self):
        from flask import Flask, jsonify
        from web import unified_rph_web as api
        from web import authoritative_http_source as authoritative
        from web import rpt_word_master_remote as converter
        from test_bm_y3_release_http_20261207 import word_to_pdf, Source
        flask=Flask(__name__);flask.register_blueprint(api.create_blueprint());client=flask.test_client()
        q={"subject":"BM","year":6,"unit":y6.APPROVED[1]["unit"],"lesson":"bm6rph-001"}
        with patch.object(api,"_account",side_effect=lambda:(None,(jsonify({"code":"LOGIN_REQUIRED"}),401))):
            self.assertEqual(client.get("/api/web/rph/word",query_string=q).status_code,401)
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":1111},None)),patch.object(authoritative,"AuthoritativeHttpCurriculumSource",Source):
            with patch.object(api,"_has_paid_access",return_value=False):
                self.assertEqual(client.get("/api/web/rph/word",query_string=q).status_code,403)
            with patch.object(api,"_has_paid_access",return_value=True),patch.object(converter,"convert",side_effect=word_to_pdf):
                for ext in ("word","pdf"):
                    r=client.get("/api/web/rph/"+ext,query_string=q)
                    self.assertEqual(r.status_code,200,r.get_data(as_text=True) if r.status_code!=200 else "")
                    self.assertEqual(r.headers["X-RPH-Generator"],y6.SOURCE)
                held=client.get("/api/web/rph/word",query_string=dict(q,lesson="bm6rph-013"))
                self.assertEqual(held.status_code,503)
                self.assertEqual(held.get_json()["code"],"BM_Y6_RELEASE_NOT_AVAILABLE")
