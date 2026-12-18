import os
import unittest
from unittest.mock import patch
from flask import Flask
from web.history_suggestions_relay import bp


class RelayTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(bp)
        self.client = app.test_client()
        self.path = "/internal/nota-sejarah/cadangan"
        self.key = "a" * 64
        self.h = {"Authorization": "Bearer " + self.key}

    @patch("web.history_suggestions_relay.send_to_transisi_admin")
    def test_authorization_and_body_fail_closed(self, send):
        with patch.dict(os.environ, {"CIKGULAJU_HISTORY_SUGGESTIONS_RELAY_SECRET": self.key}):
            self.assertEqual(self.client.post(self.path, json={"message":"Contoh nota sejarah"}).status_code, 404)
            for bad in [{"message":"abcd"}, {"message":"a"*501},{"message":"Cadangan sah","chat_id":"999"},["Cadangan sah"]]:
                self.assertEqual(self.client.post(self.path, json=bad, headers=self.h).status_code, 400)
            send.assert_not_called()

    @patch("web.history_suggestions_relay.send_to_transisi_admin")
    def test_text_and_send_outcomes(self, send):
        with patch.dict(os.environ, {"CIKGULAJU_HISTORY_SUGGESTIONS_RELAY_SECRET": self.key}):
            send.return_value = True
            body = {"message":"Nota bergambar untuk ulang kaji."}
            self.assertEqual(self.client.post(self.path, json=body, headers=self.h).status_code, 204)
            send.assert_called_once_with("Cadangan baharu · Nota Ringkas Sejarah\n\n"+body["message"])
            send.return_value = False
            self.assertEqual(self.client.post(self.path, json=body, headers=self.h).status_code, 502)
