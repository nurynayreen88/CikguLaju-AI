import os
import unittest
from unittest.mock import patch
from flask import Flask
from web import bm_kssr_y2_admin_review_20261204 as review

class AdminReviewTests(unittest.TestCase):
    def setUp(self):
        app=Flask(__name__)
        app.register_blueprint(review.create_blueprint())
        self.client=app.test_client()
    def test_default_closed(self):
        with patch.dict(os.environ,{review.FLAG:"0"}):
            self.assertEqual(self.client.get(review.BASE+"/catalogue").status_code,404)
    def test_verified_admin_only(self):
        with patch.dict(os.environ,{review.FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=None):
            self.assertEqual(self.client.get(review.BASE+"/catalogue").status_code,401)
        with patch.dict(os.environ,{review.FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=123), patch.object(review,"allowed_admin_ids",return_value={456}):
            self.assertEqual(self.client.get(review.BASE+"/catalogue").status_code,403)
    def test_admin_draft_catalogue_and_word(self):
        with patch.dict(os.environ,{review.FLAG:"1"}), patch.object(review,"_config",return_value={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test"}), patch.object(review,"verify_session_ticket",return_value=123), patch.object(review,"allowed_admin_ids",return_value={123}), patch.object(review,"_lookup",return_value={"authenticated":True,"telegram_user_id":123}):
            r=self.client.get(review.BASE+"/catalogue")
            self.assertEqual(r.status_code,200)
            self.assertEqual([x["pdp"] for x in r.json["items"]],list(range(1,165)))
            self.assertFalse(r.json["public_release"])
            self.assertTrue(all(x["status"]=="DRAFT_HOLD" for x in r.json["items"]))
            self.assertEqual(self.client.post(review.BASE+"/download",json={"lesson":1,"format":"word"}).status_code,403)
            r=self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":1,"format":"word","teacher_class":"2 Bestari"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["X-RPH-QA-Status"],"DRAFT-HOLD")
            self.assertTrue(r.data.startswith(b"PK"))
            self.assertEqual(self.client.post(review.BASE+"/download",headers={"Origin":review.ORIGIN},json={"lesson":165,"format":"word"}).status_code,400)
if __name__=="__main__":unittest.main()
