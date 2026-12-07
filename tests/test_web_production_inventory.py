"""Production Web carries latest repo source files without publishing draft lessons."""
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]

class ProductionSourceInventory(unittest.TestCase):
    def test_independent_web_entrypoint(self):
        from tools.run_web_production import app
        client=app.test_client()
        r=client.get("/healthz")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.get_json()["service"],"cikgulaju-web")
        self.assertEqual(client.get("/api/web/teacher/classes").status_code,503 if __import__('web_v1_telegram_auth_routes')._config() is None else 401)
        self.assertIn("/api/web/rph/preview",{r.rule for r in app.url_map.iter_rules()})
        self.assertIn("/api/web/rph/word",{r.rule for r in app.url_map.iter_rules()})
        self.assertIn("/api/web/rph/pdf",{r.rule for r in app.url_map.iter_rules()})

    def test_main_source_files_retained(self):
        from web.unified_rph_web import source_records
        for year in range(2,7):
            with self.subTest(year=year):
                self.assertEqual(len(source_records(year,"ENGLISH")),160)
                self.assertEqual(len(source_records(year,"PSV")),42)
                self.assertEqual(len(list((ROOT/"rph_standalone"/"psv"/f"year{year}").glob("lesson_*.md"))),42)
        from rph_standalone.pendidikan_islam_draf_2027.pi_review_catalog import counts
        self.assertEqual(counts(),{"total":696,"draf":690,"held":6,"ready":0})

    def test_unapproved_sources_remain_unapproved(self):
        from web.unified_rph_web import source_records
        for year in range(2,7):
            self.assertTrue(all(r["path"] is None for r in source_records(year,"PSV")))
        self.assertEqual((ROOT/"rph_standalone"/"matematik"/"staging_preview.py").is_file(),True)

    def test_psv_release_is_independently_approval_gated(self):
        from unittest.mock import patch
        from web.unified_rph_web import source_records
        from web.psv_ordinary_release_20261207 import FLAG
        # Exercise the legacy whole-bank switch separately from the hash-pinned
        # reviewed Web cohort, which has its own exact 126/84 boundary tests.
        with patch.dict(os.environ, {FLAG: "0"}), patch(
            "web.unified_rph_web._psv_release_approved", return_value=True
        ):
            for year in range(2,7):
                records=source_records(year,"PSV")
                self.assertEqual(len(records),42)
                self.assertTrue(all(rec["path"] is None for rec in records))
                self.assertTrue(all(rec["status"] != "READY" for rec in records))

    def test_public_branding(self):
        html=(ROOT/"web_v1_static_preview"/"index.html").read_text(encoding="utf8")
        self.assertIn("CikguLaju AI · Web",html)
        self.assertNotIn("Web staging",html)
        self.assertNotIn('id="rph-preview-button"',html)
        self.assertIn('id="rph-word"',html)
        self.assertIn('id="rph-pdf"',html)

    def test_public_rph_sample_is_removed_from_login(self):
        from tools.run_web_production import app

        client = app.test_client()
        with patch.dict(os.environ, {"SUPABASE_PUBLISHABLE_KEY": "test"}):
            with client.get("/") as response:
                html = response.get_data(as_text=True)
                self.assertEqual(response.status_code, 200)
        # Owner-requested rollback: login contains no RPH examples.
        self.assertNotIn("Lihat Contoh RPH", html)
        self.assertNotIn("16 contoh RPH pelbagai subjek, DLP dan PPKI", html)
        self.assertNotIn('href="/contoh-rph-semua"', html)
        self.assertIn('id="pilihan-log-masuk"', html)
        self.assertIn('id="email-auth-login"', html)

    def test_public_rph_all_subjects_gallery_without_login(self):
        from tools.run_web_production import app

        client = app.test_client()
        with client.get("/contoh-rph-semua") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "text/html")
            html = response.get_data(as_text=True)
            self.assertEqual(len(re.findall(r'<section id="rph-contoh-\d+" class="page ', html)), 16)
            self.assertIn("Cetak / Simpan PDF", html)
            self.assertIn('href="/contoh-rph-semua.pdf"', html)
            self.assertNotIn("Set-Cookie", response.headers)
        with client.get("/contoh-rph-semua.pdf") as response:
            self.assertIn(response.status_code, (200, 302))
            if response.status_code == 302:
                self.assertEqual(response.headers.get("Location"), "/contoh-rph-semua")
            else:
                self.assertEqual(response.mimetype, "application/pdf")
                self.assertTrue(response.data.startswith(b"%PDF-"))
                try:
                    from pypdf import PdfReader
                except ImportError:
                    # Minimal Web security jobs intentionally omit PDF libraries.
                    # They still validate that the complete checked-in PDF is served.
                    self.assertGreater(len(response.data), 5000)
                else:
                    from io import BytesIO
                    self.assertEqual(len(PdfReader(BytesIO(response.data)).pages), 16)

    def test_public_rph_sample_serves_fixed_twelve_page_pdf(self):
        from tools.run_web_production import app

        client = app.test_client()
        with client.get("/contoh-rph.pdf") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "application/pdf")
            pdf = response.data
            self.assertTrue(pdf.startswith(b"%PDF-"))
            self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), 12)
            self.assertNotIn("Set-Cookie", response.headers)
        with client.get("/contoh-rph.pdf?year=6&subject=BM&lesson=002") as response:
            self.assertEqual(response.data, pdf)

if __name__=="__main__":
    unittest.main()
