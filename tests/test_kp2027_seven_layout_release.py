"""Check actual published three-RPT reader and all seven-subject authorization."""
import unittest
from unittest.mock import patch
from hashlib import sha256
from zipfile import ZipFile
from flask import Flask
from web import rpt_2027_all_http as http
from web import kp2027_year1_rpt_combined as old
from web import kp2027_year1_rpt_revised_combined as four
from test_kp2027_rpt_profile_cover_20261122 import IDENTITY
import fitz

class ReleaseQA(unittest.TestCase):
    def test_published_release_and_hold_separation(self):
        self.assertTrue(old.ready())
        self.assertEqual(len(old._release()),6)
        for subject in old.SUBJECTS:
            for fmt in old.FORMATS:
                data,name,digest=old.document(subject,fmt)
                self.assertNotIn("CIKGULAJU",name)
                self.assertEqual(sha256(data).hexdigest(),digest)
                self.assertNotEqual(digest,old._approved()[(subject,fmt)][2])
        with patch.object(old,"_release",side_effect=old.BundleUnavailable("missing release")):
            self.assertFalse(old.ready())
            with self.assertRaises(old.BundleUnavailable):old.document("matematik","pdf")
    def test_actual_http_all_seven(self):
        app=Flask(__name__)
        app.register_blueprint(http.create_all_rpt_blueprint())
        client=app.test_client()
        codes={**{s:(old,s) for s in old.SUBJECTS},**{c:(four,s) for c,s in http.KP2027_REVISED_CODES.items()}}
        self.assertEqual(len(codes),7)
        for paid in (False,True):
            account={"telegram_user_id":419,"rakan_pembangun":paid}
            with patch.object(http,"_account",return_value=(account,None)),patch("web_v1_telegram_auth_routes._config",return_value={"account_backend":"supabase"}),patch("web.rpt_school_cover.school_identity",return_value=IDENTITY):
                catalog=client.get("/api/rpt/2027/catalog").get_json()
                self.assertEqual({r["code"] for r in catalog["kp2027_rpt_available"]},set(codes))
                for code,(loader,s) in codes.items():
                    for fmt in ("pdf","docx"):
                        with self.subTest(code=code,fmt=fmt,paid=paid):
                            r=client.get(f"/api/rpt/2027/kp2027/tahun-1/gabungan/{code}.{fmt}")
                            if fmt=="docx" and not paid:
                                self.assertEqual(r.status_code,403)
                                continue
                            self.assertEqual(r.status_code,200)
                            data,name,digest=loader.document(s,fmt)
                            self.assertEqual(r.headers["X-RPT-Source-SHA256"],digest)
                            self.assertEqual(r.headers["X-RPT-Output-SHA256"],sha256(r.data).hexdigest())
                            self.assertEqual(r.headers["X-RPT-Personalization-Applied"],"1" if paid else "0")
                            self.assertIn(name,r.headers["Content-Disposition"])
                            self.assertEqual(r.headers["X-RPT-Groups"],"A,B")
                            if paid:
                                self.assertNotEqual(r.data,data)
                                if fmt=="pdf":
                                    with fitz.open(stream=r.data,filetype="pdf") as out, fitz.open(stream=data,filetype="pdf") as original:
                                        self.assertIn(IDENTITY["school"],out[0].get_text())
                                        self.assertEqual([p.get_text() for p in out][1:],[p.get_text() for p in original][1:])
                            else:self.assertEqual(r.data,data)
