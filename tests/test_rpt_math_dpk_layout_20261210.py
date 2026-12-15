import json
import os
import unittest
from hashlib import sha256
from io import BytesIO
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from flask import Flask

from rpt_2027.matematik import sk_documents
from web import rpt_2027_all_http as http
from web import rpt_math_dpk_layout_20261210 as dpk

PDF = b"%PDF-1.4\n" + b"fixture" * 12000
DOCX = b"PK\x03\x04" + b"fixture editable slot" * 9000
CONFIG = {"account_backend": "supabase", "supabase_url": "https://soxakntcanbycjoygrcx.supabase.co",
          "supabase_key": "sb_secret_" + "fixture-" * 4}
ACCOUNT = {"telegram_user_id": 22, "authenticated": True}


class PrivateBody(BytesIO):
    status = 200


def rows_for(blob):
    return [{"ordinal": i // dpk.CHUNK, "content": r"\x" + blob[i:i+dpk.CHUNK].hex()}
            for i in range(0,len(blob),dpk.CHUNK)]


class DpkWeeklyTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.testing = True
        app.register_blueprint(http.create_all_rpt_blueprint())
        self.client = app.test_client()
        self.url = "/api/rpt/2027/all/matematik_dpk/2"
        self.addCleanup(patch.stopall)
        self.flags = patch.dict(os.environ,{dpk.FLAG:"1","CIKGULAJU_RPT_DPK_APPROVED_COVER":"0"})
        self.flags.start()
        patch("web_v1_telegram_auth_routes._config", return_value=CONFIG).start()

    def test_fetch_exact_format_and_fails_closed(self):
        pins = {2: {"pdf":(sha256(PDF).hexdigest(),len(PDF))}}
        rows = rows_for(PDF)
        def open_request(req, timeout):
            self.assertEqual(parse_qs(urlsplit(req.full_url).query),{
                "school_year":["eq.2"],"format":["eq.pdf"],"select":["ordinal,content"],
                "order":["ordinal.asc"],"limit":["3"],
            })
            self.assertEqual(req.get_header("Apikey"),CONFIG["supabase_key"])
            self.assertEqual(timeout,5)
            return PrivateBody(json.dumps(rows).encode())
        with patch.object(dpk,"PINS",pins):
            self.assertEqual(dpk._fetch(2,"pdf",CONFIG,opener=open_request),PDF)
            # Same-size substitution must never pass the SHA pin.
            rows[0]["content"] = rows[0]["content"][:-2] + "00"
            with self.assertRaises(ValueError):
                dpk._fetch(2,"pdf",CONFIG,opener=open_request)
        with patch.object(dpk,"PINS",pins):
            with self.assertRaisesRegex(Exception,"storage"):
                dpk._fetch(2,"pdf",{**CONFIG,"supabase_url":"https://elsewhere.invalid"},opener=open_request)

    def test_guest_and_signed_in_free(self):
        app = self.client.application
        with app.app_context():
            denied=(app.json.response({"error":"not signed in"}),401)
            with patch.object(http,"_account",return_value=(None,denied)), patch.object(dpk,"_fetch") as fetch:
                self.assertEqual(self.client.get(self.url+".pdf").status_code,401)
                self.assertEqual(self.client.get(self.url+".docx").status_code,401)
                fetch.assert_not_called()
        with patch.object(http,"_account",return_value=(ACCOUNT,None)), \
             patch.object(http,"_has_paid_access",return_value=False), \
             patch.object(dpk,"_fetch",return_value=PDF) as fetch, \
             patch("web.rpt_school_cover.school_identity") as identity:
            pdf=self.client.get(self.url+".pdf")
            self.assertEqual(pdf.status_code,200)
            self.assertEqual(pdf.data,PDF)
            self.assertEqual(pdf.headers["X-RPT-Layout-Release"],"kssr-math-dpk-2027-weekly")
            self.assertEqual(pdf.headers["X-RPT-Personalization-Allowed"],"0")
            self.assertIn("no-store",pdf.headers["Cache-Control"])
            self.assertEqual(self.client.get(self.url+".docx").status_code,403)
            fetch.assert_called_once_with(2,"pdf",CONFIG)
            identity.assert_not_called()

    def test_paid_word_and_pdf_failover(self):
        with patch.object(http,"_account",return_value=(ACCOUNT,None)), \
             patch.object(http,"_has_paid_access",return_value=True), \
             patch.object(dpk,"_fetch",return_value=DOCX), \
             patch("web.rpt_school_cover.school_identity",return_value={}):
            word=self.client.get(self.url+".docx")
            self.assertEqual(word.status_code,200)
            self.assertEqual(word.data,DOCX)
            self.assertEqual(word.headers["X-RPT-Word-Access"],"paid-founder-only")
            self.assertIn("no-store",word.headers["Cache-Control"])
        baseline = sk_documents.document_path(2,dpk=True).read_bytes()
        with patch.object(http,"_account",return_value=(ACCOUNT,None)), \
             patch.object(http,"_has_paid_access",return_value=True), \
             patch.object(dpk,"_fetch",side_effect=ValueError):
            self.assertEqual(self.client.get(self.url+".pdf").data,baseline)
            self.assertEqual(self.client.get(self.url+".docx").status_code,503)
        with patch.dict(os.environ,{dpk.FLAG:"0"}), patch.object(dpk,"_fetch") as fetch, \
             patch.object(http,"_account",return_value=(ACCOUNT,None)), \
             patch.object(http,"_has_paid_access",return_value=True):
            self.assertEqual(self.client.get(self.url+".pdf").data,baseline)
            self.assertEqual(self.client.get(self.url+".docx").status_code,404)
            fetch.assert_not_called()

if __name__ == "__main__":
    unittest.main()
