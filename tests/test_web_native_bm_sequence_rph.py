"""Web BM must use true Telegram verified_pdp_sequence and signed RPH renderer."""
import io
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Flask
from web.native_telegram_bm_rph_client import _selection
from web.unified_rph_web import create_blueprint

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "b" + "a" * 24


class WebBMNativeTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(create_blueprint())
        self.client = app.test_client()
        self.query = {"year": "2", "subject":"BM",
                      "unit": "Keluargaku Sayang", "lesson":TOKEN}

    def test_exact_opaque_token_not_rpt_row_id(self):
        self.assertEqual(_selection(2,"Keluargaku Sayang",TOKEN)["lesson"],TOKEN)
        for bad in ("123","b"+"z"*24,"e-2-001","", "b"*26):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                _selection(2,"Keluargaku Sayang",bad)

    @patch("web.native_telegram_bm_rph_client.verified_native_bm_available", return_value=True)
    @patch("web.unified_rph_web._has_paid_access", return_value=True)
    @patch("web.unified_rph_web._account", return_value=({"telegram_user_id":123},None))
    def test_available_native_bm_uses_actual_source(self, *_):
        r=self.client.get("/api/web/rph/availability", query_string=self.query)
        self.assertEqual(r.status_code,200,r.get_json())
        self.assertEqual(r.get_json(),{"available":True,"generator":"telegram-native",
                                       "download_allowed":True,"access_status":"paid"})

    @patch("web.native_telegram_bm_rph_client.verified_native_bm_available", return_value=True)
    @patch("web.unified_rph_web._has_paid_access", return_value=False)
    @patch("web.unified_rph_web._account", return_value=(
        {"telegram_user_id":123,"authenticated":True,"free_remaining":0},None))
    def test_bm_rph_exists_when_trial_exhausted_but_download_is_protected(self, *_):
        r=self.client.get("/api/web/rph/availability",query_string=self.query)
        self.assertEqual(r.status_code,200,r.get_json())
        self.assertEqual(r.get_json()["download_allowed"],False)
        self.assertEqual(r.get_json()["access_status"],"exhausted")
        with patch("web.native_telegram_bm_rph_client.request_native_bm_rph") as native:
            doc=self.client.get("/api/web/rph/word",query_string=self.query)
        self.assertEqual(doc.status_code,403,doc.get_json())
        self.assertEqual(doc.get_json()["code"],"FREE_TRIAL_EXHAUSTED")
        native.assert_not_called()

    @patch("web.native_telegram_bm_rph_client.verified_native_bm_available", return_value=True)
    @patch("web.unified_rph_web._has_paid_access", return_value=True)
    @patch("web.unified_rph_web._account", return_value=({"telegram_user_id":123},None))
    def test_paid_web_bm_word_routes_to_native_telegram(self, *_):
        fake=io.BytesIO(b"PK\x03\x04"+b"docx"*350)
        with patch("web.native_telegram_bm_rph_client.request_native_bm_rph",
                   return_value=fake) as mock:
            r=self.client.get("/api/web/rph/word",query_string=self.query)
        self.assertEqual(r.status_code,200,r.data[:100])
        self.assertEqual(r.headers["X-RPH-Generator"],"telegram-native")
        self.assertEqual(r.headers["X-RPH-Access-Mode"],"paid")
        mock.assert_called_once()
        self.assertEqual(mock.call_args.args[0]["source"],"telegram-native-bm-pdp")
        self.assertEqual(mock.call_args.args[0]["lesson"],TOKEN)
        self.assertEqual(mock.call_args.args[1],"word")

    def test_browser_uses_exact_bm_hierarchy_before_final_pdp(self):
        s=(ROOT/"web_v1_static_preview"/"index.html").read_text("utf8")
        self.assertIn('"bm-themes"',s)
        self.assertIn('"bm-units"',s)
        # Current teacher flow selects numbered PdP directly from the Unit.
        start = s.index("async function loadBmUnitPdps(")
        end = s.index("async function loadFinalLesson(", start)
        flow = s[start:end]
        self.assertIn('kind:"bm-unit-pdp"', flow)
        self.assertIn('showStep(topic,false)', flow)
        self.assertIn('fillSelect(lesson,items,"Pilih PdP")', flow)
        self.assertIn('topicLists:lists', flow)
        self.assertIn('disabled=el.options.length<=1',s)


if __name__=="__main__":
    unittest.main()
