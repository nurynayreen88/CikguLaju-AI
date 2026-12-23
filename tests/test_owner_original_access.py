"""Owner-only authentication adapter; no external connections."""
import hashlib
import os
import unittest
from unittest.mock import patch
from flask import Flask, jsonify
from owner_original_access import install_owner_original
from native_original_access import native_account_for_endpoint, rpt_enabled_for_request
from web_v1_backup_main_owner import COOKIE
MAIN = "https://cikgulaju-web.onrender.com"
TICKET = "t" * 43
DIGEST = hashlib.sha256(TICKET.encode()).hexdigest()
FLAGS = {"CIKGULAJU_D1_OWNER_PILOT":"1", "CIKGULAJU_WEB_ADMIN_IDS":"123",
         "CIKGULAJU_D1_AUTH_APP_SECRET":"a"*64, "CIKGULAJU_D1_OWNER_ORIGINAL_SHELL_ENABLED":"1",
         "CIKGULAJU_D1_OWNER_ORIGINAL_CATALOG_ENABLED":"1", "CIKGULAJU_D1_OWNER_ORIGINAL_MATERIALS_ENABLED":"1"}

class TestOwnerOriginal(unittest.TestCase):
    def setUp(self):
        self.flags = dict(FLAGS)
        self.subject = "123"
        self.paid = self.active = True
        app = Flask(__name__)
        app.add_url_rule("/api/auth/telegram/session", "legacy", lambda: jsonify(authenticated=False))
        app.add_url_rule("/api/options","options",lambda:jsonify(native_account_for_endpoint() or {}))
        app.add_url_rule("/api/rpt/2027/catalog", "all_rpt_2027_pdf.catalog",
                         lambda:jsonify(enabled=rpt_enabled_for_request()))
        app.add_url_rule("/api/web/rph/word", "unified_rph_preview.word",
                         lambda:jsonify(native_account_for_endpoint() or {}), methods=["POST"])
        app.add_url_rule("/api/admin/data", "admin", lambda:jsonify(legacy=True))
        install_owner_original(app, self.flags, self.broker)
        self.client = app.test_client()
        self.client.set_cookie(COOKIE,TICKET,domain="cikgulaju-web.onrender.com",secure=True)

    def broker(self, op, payload, env):
        if payload["session"] != DIGEST or not self.active:
            return False
        if op == "authorize":
            if payload["scope"] == "rakan-download" and not self.paid:
                return False
            return {"subject":self.subject}
        if op == "account-context":
            return {"subject":self.subject,"rakan_pembangun":self.paid,"subscription_known":False,
                    "subscription_expires_at":None,"subscription_active":None,"free_remaining":0,
                    "zip_daily_remaining":None}
        if op == "signout":
            self.active = False
            return True
        raise AssertionError(op)

    def get(self, route):
        return self.client.get(route,base_url=MAIN)

    def test_identity_scope_and_no_legacy_cookie(self):
        self.assertEqual(self.get("/api/auth/telegram/session").json["status"],"Pemilik CikguLaju")
        self.assertEqual(self.get("/api/options").json["telegram_user_id"],123)
        self.assertEqual(self.get("/api/admin/data").status_code,503)
        self.assertEqual(self.client.post("/api/web/rph/word",base_url=MAIN,headers={"Origin":"https://untrusted.invalid"}).status_code,403)
        self.assertEqual(self.client.post("/api/web/rph/word",base_url=MAIN,headers={"Origin":MAIN}).status_code,200)
        self.assertFalse(self.get("/api/rpt/2027/catalog").json["enabled"])
        self.flags["CIKGULAJU_D1_OWNER_ORIGINAL_RPT_ENABLED"]="1"
        self.assertTrue(self.get("/api/rpt/2027/catalog").json["enabled"])
        self.assertIsNone(self.client.get_cookie("cikgulaju_web_v1_session",domain="cikgulaju-web.onrender.com"))

    def test_false_owner_and_default_off(self):
        self.paid=False
        self.assertEqual(self.get("/api/options").status_code,401)
        self.paid=True
        self.subject="999"
        self.assertEqual(self.get("/api/options").status_code,503)
        self.flags["CIKGULAJU_D1_OWNER_ORIGINAL_SHELL_ENABLED"]="0"
        self.assertFalse(self.get("/api/auth/telegram/session").json["authenticated"])

    def test_reuse_existing_owner_pilot_without_new_environment_slots(self):
        for key in tuple(self.flags):
            if key.startswith("CIKGULAJU_D1_OWNER_ORIGINAL_"):
                del self.flags[key]
        self.assertEqual(self.get("/api/auth/telegram/session").json["status"],"Pemilik CikguLaju")
        self.assertEqual(self.get("/api/options").json["telegram_user_id"],123)
        self.assertFalse(self.get("/api/rpt/2027/catalog").json["enabled"])
        self.assertEqual(self.get("/api/admin/data").status_code,503)
        self.assertEqual(self.client.post("/api/web/rph/word",base_url=MAIN,headers={"Origin":MAIN}).status_code,200)
        self.subject="999"
        self.assertEqual(self.get("/api/options").status_code,503)
        self.flags["CIKGULAJU_D1_OWNER_PILOT"]="0"
        self.assertFalse(self.get("/api/auth/telegram/session").json["authenticated"])

    def test_revocation(self):
        self.assertEqual(self.client.post("/api/auth/telegram/logout",base_url=MAIN,headers={"Origin":MAIN}).status_code,200)
        self.assertFalse(self.active)
        self.assertFalse(self.get("/api/auth/telegram/session").json["authenticated"])

if __name__ == "__main__":
    unittest.main()
