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
        expected = {'/app.webmanifest'} | {f'/assets/app-icon-{size}.png' for size in (180,192,512)}
        self.assertEqual({r.rule for r in self.app.url_map.iter_rules() if r.endpoint.startswith('cikgulaju_pwa')}, expected)
        s = (ROOT/'web_v1_static_preview/index.html').read_text()
        self.assertEqual(s.count('href="/app.webmanifest"'), 1)
        self.assertEqual(s.count('class="cikgulaju-install"'), 1)
        self.assertNotIn('serviceWorker.register', s)

if __name__ == '__main__':
    unittest.main()
