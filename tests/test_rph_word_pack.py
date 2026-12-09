from unittest import TestCase
from unittest.mock import patch
from flask import Flask, jsonify
from web.unified_rph_web import create_blueprint


class PartnerWordPackTests(TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(create_blueprint())

        @app.post("/api/kp2027/sk/tahun-1/matematik/download")
        def protected_document():
            return jsonify({"source_route": True})

        self.client = app.test_client()
        self.record = {"telegram_user_id": 123, "rakan_pembangun": True}
        auth = patch("web.unified_rph_web._account", side_effect=lambda: (self.record, None))
        auth.start()
        self.addCleanup(auth.stop)

    def test_only_rakan_pembangun_can_use_bulk_requests(self):
        access = "/api/web/rph/word-pack/access"
        route = "/api/kp2027/sk/tahun-1/matematik/download"
        header = {"X-CikguLaju-RPH-Pack": "word"}
        self.assertEqual(self.client.get(access).json, {"available": True})
        self.assertEqual(self.client.post(route, headers=header).json, {"source_route": True})
        self.record["rakan_pembangun"] = False
        self.record["vip_expires_at"] = "2099-12-31T00:00:00Z"
        self.assertEqual(self.client.get(access).status_code, 403)
        self.assertEqual(self.client.post(route, headers=header).status_code, 403)
        self.assertEqual(self.client.get("/api/web/rph/word", headers=header).status_code, 403)
        self.assertEqual(self.client.post(route).json, {"source_route": True})

    def test_no_session_means_no_catalog_access(self):
        with patch("web.unified_rph_web._account", return_value=(None, ({"code": "AUTH_REQUIRED"},401))):
            self.assertEqual(self.client.get("/api/web/rph/word-pack/access").status_code, 401)
