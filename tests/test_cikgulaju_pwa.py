from pathlib import Path
from io import BytesIO
import unittest

from PIL import Image
from flask import Flask
from web.pwa_routes import bp

ROOT = Path(__file__).resolve().parents[1]

class TestPwa(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(bp)
        self.app = app
        self.client = app.test_client()

    def test_manifest(self):
        r = self.client.get('/app.webmanifest')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, 'application/manifest+json')
        j = r.json
        self.assertEqual([j[k] for k in ('display','start_url','scope','id')], ['standalone','/','/','/'])
        self.assertFalse(r.headers.getlist('Set-Cookie'))

    def test_icons(self):
        for size in (180,192,512):
            with self.client.get(f'/assets/app-icon-{size}.png') as a:
                self.assertEqual(a.status_code, 200)
                self.assertEqual(a.mimetype, 'image/png')
                self.assertEqual(Image.open(BytesIO(a.data)).size, (size,size))
        self.assertEqual(self.client.get('/assets/app-icon-256.png').status_code, 404)

    def test_adds_only_public_metadata_endpoints(self):
        expected = {'/app.webmanifest', '/app-preview', '/assets/cikgulaju-install.js'} | {f'/assets/app-icon-{size}.png' for size in (180,192,512)}
        self.assertEqual({r.rule for r in self.app.url_map.iter_rules() if r.endpoint.startswith('cikgulaju_pwa')}, expected)
        regular_page = (ROOT/'web_v1_static_preview/index.html').read_text()
        self.assertEqual(regular_page.count('href="/app.webmanifest"'), 1)
        self.assertEqual(regular_page.count('href="/app-preview" data-cikgulaju-install'), 1)
        self.assertIn('href="#pilihan-log-masuk">Log masuk / Daftar', regular_page)

    def test_install_script_is_public_and_sets_no_cookie(self):
        with self.client.get('/assets/cikgulaju-install.js') as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, 'text/javascript')
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            self.assertFalse(response.headers.getlist('Set-Cookie'))

    def test_opt_in_app_preview_uses_existing_website(self):
        with self.client.get('/app-preview') as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn("noindex", response.headers["X-Robots-Tag"])
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertFalse(response.headers.getlist('Set-Cookie'))
            page = response.get_data(as_text=True)
            self.assertEqual(page.count('href="/app.webmanifest"'), 1)
            self.assertEqual(page.count('class="cikgulaju-install"'), 1)
            self.assertIn('href="/">Buka CikguLaju', page)
            self.assertNotIn('<form', page)
            self.assertNotIn('serviceWorker.register', page)

if __name__ == '__main__':
    unittest.main()
