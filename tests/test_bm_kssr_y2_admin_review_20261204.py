import os
import unittest
from unittest.mock import patch
from flask import Flask
from web import bm_kssr_y2_admin_review_20261204 as review

class AdminReviewTests(unittest.TestCase):
    def setUp(self):
        app=Flask(__name__)
        app.register_blueprint(review.create_blueprint())
        self.client=app.test_client()
    def test_default_closed(self):
        with patch.dict(os.environ,{review.FLAG:"0"}):
            self.assertEqual(self.client.get(review.BASE+"/catalogue").status_code,404)
            self.assertEqual(self.client.get(review.BASE).status_code,404)
    def test_verified_admin_only(self):
        with patch.dict(os.environ,{review.FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=None):
            self.assertEqual(self.client.get(review.BASE+"/catalogue").status_code,401)
            self.assertEqual(self.client.get(review.BASE).status_code,401)
        with patch.dict(os.environ,{review.FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=123), patch.object(review,"allowed_admin_ids",return_value={456}):
            self.assertEqual(self.client.get(review.BASE+"/catalogue").status_code,403)
            self.assertEqual(self.client.get(review.BASE).status_code,403)
    def test_admin_draft_catalogue_and_word(self):
        with patch.dict(os.environ,{review.FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=123), patch.object(review,"allowed_admin_ids",return_value={123}), patch.object(review,"_lookup",return_value={"authenticated":True,"telegram_user_id":123}):
            page=self.client.get(review.BASE)
            self.assertEqual(page.status_code,200)
            self.assertIn("frame-ancestors 'none'",page.headers["Content-Security-Policy"])
            self.assertIn("no-store",page.headers["Cache-Control"])
            self.assertIn("Muat turun Word",page.get_data(as_text=True))
            self.assertIn("Muat turun PDF",page.get_data(as_text=True))
            r=self.client.get(review.BASE+"/catalogue")
            self.assertEqual(r.status_code,200)
            self.assertEqual([x["pdp"] for x in r.json["items"]],list(range(1,165)))
            self.assertFalse(r.json["public_release"])
            self.assertTrue(all(x["status"]=="DRAFT_HOLD" for x in r.json["items"]))
            self.assertEqual(self.client.post(review.BASE+"/download",json={"lesson":1,"format":"word"}).status_code,403)
            r=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":1,"format":"word","teacher_class":"2 Bestari"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["X-RPH-QA-Status"],"DRAFT-HOLD")
            self.assertTrue(r.data.startswith(b"PK"))
            self.assertEqual(self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":165,"format":"word"}).status_code,400)
            with patch("web.rpt_word_master_remote.convert",return_value=b"%PDF-"+b"x"*9000) as converter:
                r=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":164,"format":"pdf"})
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.mimetype,"application/pdf")
                self.assertEqual(converter.call_args.args[1],1)
                self.assertTrue(converter.call_args.args[0].startswith(b"PK"))
                self.assertNotIn("X-RPH-Trial-Remaining",r.headers)
            with patch("web.rpt_word_master_remote.convert",side_effect=RuntimeError("Unavailable")):
                r=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":164,"format":"pdf"})
                self.assertEqual(r.status_code,503)
                self.assertNotIn("X-RPH-Trial-Remaining",r.headers)
            self.assertEqual(self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":1,"format":"word","teacher_students":"201"}).status_code,400)


    def test_pkjr_automatic_integration_and_preservation(self):
        from io import BytesIO
        from docx import Document
        from tools.bm_kssr_y2_pkjr_print_candidate_20261205 import proposals
        post=lambda n,fmt="word",headers=None:self.client.post(review.BASE+"/pkjr-download",headers={"Origin":review.ORIGIN} if headers is None else headers,json={"lesson":n,"format":fmt})
        with patch.dict(os.environ,{review.FLAG:"1",review.PKJR_FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=123), patch.object(review,"allowed_admin_ids",return_value={123}), patch.object(review,"_lookup",return_value={"authenticated":True,"telegram_user_id":123}):
            with patch.dict(os.environ,{review.PKJR_FLAG:"0"}):
                self.assertFalse(any(x["pkjr_proposed"] for x in self.client.get(review.BASE+"/catalogue").json["items"]))
                self.assertEqual(post(5).status_code,404)
            rows=self.client.get(review.BASE+"/catalogue").json["items"]
            self.assertEqual([x["pdp"] for x in rows if x["pkjr_proposed"]],sorted(proposals()))
            self.assertEqual(len(rows),164)
            self.assertEqual(post(1).status_code,400)
            self.assertEqual(post(5,headers={}).status_code,403)
            with patch.object(review,"allowed_admin_ids",return_value={456}):
                self.assertEqual(post(5).status_code,403)
            result=post(5)
            self.assertEqual(result.status_code,200)
            self.assertIn("_PKJR_DRAF.docx",result.headers["Content-Disposition"])
            self.assertEqual(result.headers["X-RPH-QA-Status"],"DRAFT-HOLD")
            self.assertNotIn("X-RPH-Trial-Remaining",result.headers)
            d=Document(BytesIO(result.data))
            self.assertIn(proposals()[5]["criterion"],d.tables[1].rows[-1].cells[1].text)
            page=self.client.get(review.BASE).get_data(as_text=True)
            self.assertNotIn('id="variant"',page)
            self.assertIn('fetch(base+"/download"',page)
            for n in sorted(proposals()):
                auto=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":n,"format":"word","teacher_class":"2 Bestari"})
                self.assertEqual(auto.status_code,200)
                self.assertIn("_PKJR_DRAF.docx",auto.headers["Content-Disposition"])
                doc=Document(BytesIO(auto.data))
                self.assertIn("2 Bestari",doc.tables[0].cell(0,1).text)
                self.assertIn(proposals()[n]["criterion"],doc.tables[1].rows[-1].cells[1].text)
                self.assertEqual(auto.headers["X-RPH-QA-Status"],"DRAFT-HOLD")
            plain=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":1,"format":"word"})
            self.assertEqual(plain.status_code,200)
            self.assertNotIn("_PKJR_",plain.headers["Content-Disposition"])
            with patch.dict(os.environ,{review.PKJR_FLAG:"0"}):
                original=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":5,"format":"word"})
            self.assertEqual(original.status_code,200)
            old=Document(BytesIO(original.data))
            self.assertEqual(d.tables[2].cell(1,1).text,old.tables[2].cell(1,1).text)
            self.assertNotIn("Aktiviti PKJR (cadangan)",old.tables[2].cell(2,0).text)
            with patch("web.rpt_word_master_remote.convert",return_value=b"%PDF-"+b"x"*9000) as converter:
                pdf=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":5,"format":"pdf"})
                self.assertEqual(pdf.status_code,200)
                self.assertEqual(converter.call_args.args[1],1)
                self.assertIn("_PKJR_DRAF.pdf",pdf.headers["Content-Disposition"])


    def test_pdp098_source_correction_preserves_rpt_and_draft_gate(self):
        from io import BytesIO
        from docx import Document
        from tools import bm_kssr_y2_premium_print_candidate_20261204 as master
        from tools.bm_kssr_y2_pkjr_print_candidate_20261205 import proposals
        self.assertTrue(master.rpt_rows()[98]["sp"].startswith("5.2.1 (i) "))
        self.assertEqual(master.sources()[98]["sp"],"5.2.1 (i)")
        row=master.print_record(98)
        ref=master.print_reference(98)
        self.assertEqual(row["title"],"Kampung Pering")
        self.assertEqual(row["sp"],"3.3.1 (i)")
        self.assertTrue(ref["sp"].startswith("3.3.1 (i)"))
        self.assertEqual(ref["sk"],"3.3 Menghasilkan penulisan")
        self.assertIn("BA2 m/s 4–5",ref["refs"])
        self.assertNotIn(98,proposals())
        self.assertEqual(len(proposals()),17)
        self.assertEqual(master.render_numbers(),list(range(1,165)))
        doc=Document(BytesIO(master.draft_word(98)))
        body="\n".join(cell.text for table in doc.tables for line in table.rows for cell in line.cells)
        for expected in ("Kampung Pering","Menulis","3.3.1 (i)","BA2 m/s 4–5","enam ruang karangan","separa terkawal"):
            self.assertIn(expected,body)
        self.assertNotIn("kata dasar",body.lower())
        self.assertNotIn("belum diperiksa",body)
        self.assertIn("BUKAN UNTUK EDARAN",doc.sections[0].footer.paragraphs[0].text)
        with patch.dict(os.environ,{review.FLAG:"1",review.PKJR_FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=123), patch.object(review,"allowed_admin_ids",return_value={123}), patch.object(review,"_lookup",return_value={"authenticated":True,"telegram_user_id":123}):
            catalogue=self.client.get(review.BASE+"/catalogue").json
            self.assertFalse(catalogue["public_release"])
            item=catalogue["items"][97]
            self.assertEqual(item["pdp"],98)
            self.assertEqual(item["sp"],ref["sp"])
            self.assertEqual(item["status"],"DRAFT_HOLD")
            self.assertFalse(item["pkjr_proposed"])
            response=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":98,"format":"word"})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.headers["X-RPH-QA-Status"],"DRAFT-HOLD")
            self.assertNotIn("_PKJR_",response.headers["Content-Disposition"])

if __name__=="__main__":unittest.main()
