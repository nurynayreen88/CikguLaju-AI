"""Local Flask client tests only: never enable HOLD documents on a live service."""
import hashlib
import unittest
from unittest.mock import patch
from flask import Flask, jsonify
from web import rpt_2027_all_http as http
from web import kp2027_year1_rpt_revised_combined as revised
from test_kp2027_rpt_profile_cover_20261122 import IDENTITY

class FourSubjectHTTP(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.testing = True
        app.register_blueprint(http.create_all_rpt_blueprint())
        self.client = app.test_client()
        self.payloads = revised.read_review()

    def url(self, code, fmt):
        return f"/api/rpt/2027/kp2027/tahun-1/gabungan/{code}.{fmt}"

    def test_held_files_not_served_even_to_paid_account(self):
        with patch.object(http, "_account", return_value=({"telegram_user_id":419,"rakan_pembangun":True},None)):
            for code in http.KP2027_REVISED_CODES:
                for fmt in ("pdf","docx"):
                    self.assertEqual(self.client.get(self.url(code,fmt)).status_code,404)

    def test_simulated_approved_delivery_and_entitlement(self):
        # Override readiness and loader only inside this test; use actual QA bytes.
        with patch.object(revised,"ready",return_value=True), patch.object(revised,"document",side_effect=lambda s,f:self.payloads[(s,f)]):
            for paid in (False,True):
                account={"telegram_user_id":419,"rakan_pembangun":paid}
                with patch.object(http,"_account",return_value=(account,None)), \
                     patch.object(http,"_has_paid_access",return_value=paid), \
                     patch("web_v1_telegram_auth_routes._config",return_value={"account_backend":"supabase"}), \
                     patch("web.rpt_school_cover.school_identity",return_value=IDENTITY):
                    for code,subject in http.KP2027_REVISED_CODES.items():
                        for fmt in ("pdf","docx"):
                            with self.subTest(code=code,fmt=fmt,paid=paid):
                                response=self.client.get(self.url(code,fmt))
                                if fmt=="docx" and not paid:
                                    self.assertEqual(response.status_code,403)
                                    continue
                                self.assertEqual(response.status_code,200)
                                original,name,digest=self.payloads[(subject,fmt)]
                                self.assertIn("attachment",response.headers["Content-Disposition"])
                                self.assertIn(name,response.headers["Content-Disposition"])
                                self.assertEqual(response.headers["X-RPT-Groups"],"A,B")
                                self.assertEqual(response.headers["Cache-Control"],"no-store, private")
                                self.assertEqual(response.headers["X-RPT-Source-SHA256"],digest)
                                self.assertEqual(response.headers["X-RPT-Output-SHA256"],hashlib.sha256(response.data).hexdigest())
                                self.assertEqual(response.headers["X-RPT-Personalization-Applied"],"1" if paid else "0")
                                if paid:
                                    self.assertNotEqual(response.data,original)
                                else:
                                    self.assertEqual(response.data,original)

if __name__=="__main__":
    unittest.main()
