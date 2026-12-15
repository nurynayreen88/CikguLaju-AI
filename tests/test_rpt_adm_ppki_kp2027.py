import unittest
from unittest.mock import patch
from flask import Blueprint, Flask, jsonify
from web import rpt_adm_ppki_kp2027 as adm


class AlamDanManusiaRptTest(unittest.TestCase):
    def test_download_access(self):
        app = Flask(__name__)
        bp = Blueprint("test", __name__)
        state = {"user": None}
        adm.install(bp, lambda: (state["user"], None if state["user"] else (jsonify(error="login"), 401)),
                    lambda user: user == "paid")
        app.register_blueprint(bp)
        client = app.test_client()
        pdf, word = (adm.PREFIX + "/rpt." + e for e in ("pdf", "docx"))
        with patch.object(adm, "exact_document", return_value=(b"fixture", "digest", "application/octet-stream")) as fetch:
            self.assertEqual(client.get(pdf).status_code, 401)
            self.assertEqual(client.get(word).status_code, 401)
            state["user"] = "free"
            self.assertEqual(client.get(word).status_code, 403)
            fetch.assert_not_called()
            self.assertEqual(client.get(pdf).data, b"fixture")
            state["user"] = "paid"
            response = client.get(word)
            self.assertEqual(response.data, b"fixture")
            self.assertIn("attachment", response.headers["Content-Disposition"])
            self.assertEqual(response.headers["X-RPT-Source-SHA256"], "digest")
            self.assertEqual(client.get(adm.PREFIX + "/rpt.zip").status_code, 404)
            fetch.side_effect = ValueError()
            self.assertEqual(client.get(word).status_code, 503)
        self.assertFalse(adm.catalog_entry(False)["years"][0]["docx_ready"])
        self.assertTrue(adm.catalog_entry(True)["years"][0]["docx_ready"])
