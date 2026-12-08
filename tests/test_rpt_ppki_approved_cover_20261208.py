from hashlib import sha256
from io import BytesIO
import os
import unittest
from unittest.mock import patch

import fitz

from web import rpt_ppki_cover_20261208 as cover


def fixture(year, pages=2, *, rotated=False, link=False):
    with fitz.open() as pdf:
        for idx in range(pages):
            p = pdf.new_page(width=841.8898, height=595.2756)
            p.insert_text((42, 52), f"RPT 2027 · Agihan PdP Unit {idx+1}", fontsize=17)
            p.insert_text((42, 77), f"PPKI · Pengurusan Kehidupan Tahun {year} · Pengurusan Diri")
            p.insert_text((42, 118), f"{idx+1:03d}    Maklumat PdP asal")
            if rotated:
                p.set_rotation(90)
            if link:
                p.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(42,100,160,120), "uri": "https://example.org"})
        return pdf.tobytes()


class CoverTest(unittest.TestCase):
    def test_all_ten_approved_covers_keep_complete_body(self):
        with patch.dict(os.environ, {cover._FLAG: "1"}):
            for year in range(2, 7):
                for k in (False, True):
                    with self.subTest(year=year, manipulative=k):
                        raw = fixture(year)
                        result = cover.apply_approved_cover(BytesIO(raw), year, manipulative=k).getvalue()
                        with fitz.open(stream=result, filetype="pdf") as a, fitz.open(stream=raw, filetype="pdf") as b:
                            self.assertEqual(len(a), len(b)+1)
                            self.assertIn(f"{cover._SUBJECT_LABELS[int(k)]} (PPKI) TAHUN {year}", " ".join(a[0].get_text().split()))
                            for i in range(len(b)):
                                self.assertEqual(a[i+1].get_text(), b[i].get_text())
                                self.assertEqual(a[i+1].get_pixmap().digest, b[i].get_pixmap().digest)
                        self.assertEqual(cover.apply_approved_cover(BytesIO(result), year, manipulative=k).getvalue(), result)

    def test_opt_in_and_safety_fallback(self):
        original = BytesIO(fixture(2))
        with patch.dict(os.environ, {cover._FLAG: "0"}):
            self.assertIs(cover.apply_approved_cover(original, 2), original)
        with patch.dict(os.environ, {cover._FLAG: "1"}):
            for stream, year in ((original, 3), (original, 7), (BytesIO(fixture(2, rotated=True)), 2), (BytesIO(fixture(2, link=True)), 2)):
                self.assertIs(cover.apply_approved_cover(stream, year), stream)
            with patch.object(cover, "_assets", side_effect=OSError), self.assertLogs(cover.__name__, "WARNING"):
                self.assertIs(cover.apply_approved_cover(original, 2), original)


class WebTest(unittest.TestCase):
    def test_existing_route_access_and_hash(self):
        from flask import Flask, jsonify
        from web import rpt_2027_all_http as http

        app = Flask(__name__)
        app.config["TESTING"] = True
        app.register_blueprint(http.create_all_rpt_blueprint())
        c = app.test_client()
        native = fixture(2)
        get_native = lambda **_: BytesIO(native)
        route = f"/api/rpt/2027/all/{http.ppki.RPT_CODE}/2.pdf"
        with patch.dict(os.environ, {cover._FLAG: "1"}), patch.object(
                http.ppki, "catalog", return_value={"unit_numbers": [1,2,3,4,5]}), patch.object(
                http.ppki, "request_rpt", side_effect=get_native) as request:
            with patch.object(http, "_account", side_effect=lambda: (None, (jsonify(error="Login required"), 401))):
                self.assertEqual(c.get(route).status_code, 401)
            with patch.object(http, "_account", return_value=({"credits": 10}, None)):
                self.assertEqual(c.get(route).status_code, 403)
            request.assert_not_called()
            with patch.object(http, "_account", return_value=({"rakan_pembangun": True}, None)):
                r = c.get(route)
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.mimetype, "application/pdf")
                self.assertEqual(r.headers["X-RPT-Source-SHA256"], sha256(r.data).hexdigest())
                self.assertEqual(r.headers["X-RPT-Personalization-Allowed"], "0")
                self.assertIn("UNIT_1_2_3_4_5_2027.pdf", r.headers["Content-Disposition"])
                with fitz.open(stream=r.data, filetype="pdf") as pdf:
                    self.assertEqual(len(pdf), 3)
                    self.assertIn("RANCANGAN PENGAJARAN TAHUNAN", " ".join(pdf[0].get_text().split()))
                request.assert_called_once_with(combined=True)
                with patch.dict(os.environ, {cover._FLAG: "0"}):
                    self.assertEqual(c.get(route).data, native)


if __name__ == "__main__":
    unittest.main()
