"""Menu placement and inert catalogue before server authorization."""
from pathlib import Path
import unittest
ROOT = Path(__file__).resolve().parents[1]
class ZipMenuPlacement(unittest.TestCase):
    def test_main_menu_and_view_are_connected(self):
        html = (ROOT / "web_v1_static_preview/index.html").read_text()
        top, other = html.split('<summary>Menu lain</summary>', 1)
        self.assertEqual(html.count('href="/menu/set-zip-rph"'), 1)
        self.assertIn('href="/menu/set-zip-rph"', top)
        self.assertNotIn('href="/menu/set-zip-rph"', other)
        self.assertIn('["rph-zip","view-rph-zip"]', html)
        self.assertIn('aria-controls="view-rph-zip"', top)
    def test_static_page_cannot_take_payment(self):
        html = (ROOT / "web_v1_static_preview/index.html").read_text()
        page = html.split('<section id="view-rph-zip"', 1)[1].split('<section id="view-rph"', 1)[0]
        self.assertIn("RM5", page)
        self.assertIn("Jangan bayar sebelum kod pesanan dan QR dipaparkan.", page)
        self.assertLess(page.index('for="zip-subject"'), page.index('for="zip-year"'))
        self.assertIn('id="zip-catalog-result" aria-label="Set RPH dipilih" hidden', page)
        self.assertNotRegex(page, r'<(?:a|button|form)\b')
        view = (ROOT / "tools/run_web_v1_preview.py").read_text()
        self.assertRegex(view, r"_WEB_MENU_PATHS[^\n]*'set-zip-rph'")
if __name__ == "__main__":
    unittest.main()
