"""Release controls for the Tamil SK DK-only bank; no student/customer records."""
import unittest
from unittest.mock import patch

from flask import Flask

from web import kp2027_tamil_sk_assets as assets, kp2027_tamil_sk_http as http


class TamilRouteTest(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(http.create_blueprint())
        self.client = app.test_client()
        self.config = {"account_backend": "supabase", "supabase_url": "https://test.invalid",
                       "supabase_key": "x" * 30, "CIKGULAJU_WEB_SESSION_SECRET": "test"}
        self.account = {"authenticated": True, "telegram_user_id": 99, "free_remaining": 3}
        self.headers = {"Origin": http.ORIGIN}
        self.download = http.PATH + "/download"
        self.available = http.PATH + "/available"

    def test_no_anonymous_access_or_zip(self):
        with patch.object(http, "_config", return_value=self.config), patch.object(
                http, "verify_session_ticket", return_value=None):
            self.assertEqual(self.client.get(self.available).status_code, 401)
            self.assertEqual(self.client.post(self.download, headers=self.headers,
                                              json={"lesson": 1, "format": "pdf"}).status_code, 401)
        for data in ({"lesson": 1, "format": "zip"}, {"lesson": [1, 2], "format": "pdf"},
                     {"lesson": 1, "format": "pdf", "batch": True}):
            self.assertEqual(self.client.post(self.download, headers=self.headers, json=data).status_code, 400)
        self.assertEqual(self.client.post(self.download, json={"lesson": 1, "format": "pdf"}).status_code, 403)

    def test_draft_inventory_and_failed_render_never_charge(self):
        with patch.object(http, "_account", return_value=(self.config, self.account, None)), patch.object(
                http, "has_active_paid_access", return_value=False), patch.object(http, "enabled") as enabled, patch.object(
                http, "authorize_rendered_document") as debit:
            enabled.return_value = False
            self.assertEqual(self.client.get(self.available).status_code, 503)
            self.assertEqual(self.client.post(self.download, headers=self.headers,
                                              json={"lesson": 1, "format": "pdf"}).status_code, 503)
            enabled.return_value = True
            with patch.object(http, "render", side_effect=assets.Unavailable):
                self.assertEqual(self.client.post(self.download, headers=self.headers,
                                                  json={"lesson": 1, "format": "pdf"}).status_code, 503)
            debit.assert_not_called()

    def test_approved_selection_is_exactly_one_file(self):
        body = b"%PDF- unit test"
        with patch.object(http, "_account", return_value=(self.config, self.account, None)), patch.object(
                http, "has_active_paid_access", return_value=False), patch.object(http, "enabled", return_value=True), patch.object(
                http, "render", return_value=body), patch.object(http, "authorize_rendered_document",
                    return_value={"allowed": True, "remaining": 2}) as debit:
            payload = self.client.get(self.available).get_json()
            self.assertEqual(payload["lessons"], list(range(1, 97)))
            self.assertEqual({x["unit"] for x in payload["items"]}, set(assets.UNITS.values()))
            response = self.client.post(self.download, headers=self.headers, json={"lesson": 96, "format": "pdf"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data, body)
            self.assertIn("TAMIL-SK-T1-2027-096.pdf", response.headers["Content-Disposition"])
            self.assertIn("no-store", response.headers["Cache-Control"])
            self.assertEqual(response.headers["X-RPH-Trial-Remaining"], "2")
            debit.assert_called_once()
