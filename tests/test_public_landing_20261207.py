from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from flask import Flask
from web_v1_email_auth_ui import install

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "web_v1_static_preview/index.html").read_text(encoding="utf-8")
TITLE = "Rancang PdP, cari bahan dan urus kelas di satu tempat."


class LandingTests(TestCase):
    def test_public_panel_anchors_and_content(self):
        public = HTML.split('<main class="panel landing-page">', 1)[1].split("</main>", 1)[0]
        signed_in = HTML.split("</main>", 1)[1]
        self.assertEqual(public.count("<h1 "), 1)
        self.assertIn(TITLE, public)
        for role in ("Bahan PdP", "Transisi Tahun 1", "pengurusan tugas", "RPH Pantas", "rekod PBD"):
            self.assertIn(role, public)
        self.assertIn('href="#pilihan-log-masuk"', public)
        self.assertIn('href="#landing-features-heading"', public)
        self.assertNotIn('href="/contoh-rph-semua"', public)
        self.assertIn('id="pilihan-log-masuk"', public)
        self.assertIn('id="telegram-widget"', public)
        self.assertIn('id="workspace" class="panel" hidden', signed_in)
        self.assertIn('document.querySelector("main.panel").hidden=true', signed_in)

    def test_email_injection_respects_shared_headline_and_keeps_telegram(self):
        app = Flask(__name__)
        app.add_url_rule("/", "index", lambda: HTML)
        install(app)
        with patch.dict("os.environ", {"SUPABASE_PUBLISHABLE_KEY": "test-ui-flag-only"}):
            response = app.test_client().get("/")
        displayed = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(displayed.count(TITLE), 1)
        self.assertEqual(displayed.count('id="email-auth-form"'), 1)
        self.assertEqual(displayed.count('id="telegram-widget"'), 1)
        self.assertNotIn("RPH dan RPT 2027 lebih mudah diurus", displayed)
        self.assertIn("Cache-Control", response.headers)
        self.assertIn("no-store", response.headers["Cache-Control"])
