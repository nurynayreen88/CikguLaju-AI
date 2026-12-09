"""Tests for private draft/approved delivery and access boundaries."""
import base64
import hashlib
import io
from unittest import TestCase
from unittest.mock import patch
from flask import Flask,jsonify
from web import rpt_2027_all_http as appmod
from web import rpt_kp2027_pj_sk as bank

class PJRelease(TestCase):
    def setUp(self):
        bank._pair.cache_clear();bank._ready.cache_clear()
        self.addCleanup(bank._pair.cache_clear);self.addCleanup(bank._ready.cache_clear)
    def test_unconfigured_storage_hides_pj_without_breaking_catalogue(self):
        with patch("web_v1_telegram_auth_routes._config",return_value=None):
            self.assertFalse(bank.enabled())
            with self.assertRaises(ValueError):bank.document("pdf")
    def test_matching_registry_and_content_checks(self):
        pdf=b'%PDF-1.7 test'
        doc=b'PK fake-docx test'
        pairs={"pdf":pdf,"docx":doc}
        pins={k:hashlib.sha256(v).hexdigest() for k,v in pairs.items()}
        def mock(*,with_payload=False):
            return [dict(format=k,sha256=pins[k],payload_b64=base64.b64encode(v).decode()) for k,v in pairs.items()]
        with patch.object(bank,"PINS",pins),patch.object(bank,"_approved_rows",side_effect=mock):
            self.assertEqual(bank.document("pdf"),(pdf,False))
            self.assertEqual(bank.document("docx"),(doc,False))
            bank._pair.cache_clear()
            with patch.object(bank,"b64decode",return_value=b"wrong"):
                with self.assertRaisesRegex(ValueError,"changed"):bank.document("docx")
    def test_release_and_teacher_access(self):
        app=Flask(__name__)
        account={}
        state={"ready":False}
        def auth():
            if not account:return None,(jsonify(error="AUTH_REQUIRED"),401)
            return account,None
        def token():
            return {"account_backend":"supabase"}
        path="/api/rpt/2027/kp2027/tahun-1/gabungan/pj_sk."
        with patch.object(appmod,"_account",side_effect=auth),patch.object(appmod,"_has_paid_access",side_effect=lambda row:row["paid"]),patch.object(bank,"enabled",side_effect=lambda:state["ready"]),patch.object(bank,"document",return_value=(b"fixture",False)) as docs,patch("web_v1_telegram_auth_routes._config",side_effect=token),patch("web.rpt_school_cover.school_identity",return_value={"school":"SK Ujian"}):
            app.register_blueprint(appmod.create_all_rpt_blueprint())
            c=app.test_client()
            self.assertEqual(c.get(path+"pdf").status_code,401)
            account.update(paid=False,telegram_user_id=1)
            self.assertEqual(c.get(path+"pdf").status_code,404)
            state["ready"]=True
            self.assertEqual(c.get(path+"docx").status_code,403)
            self.assertEqual(c.get(path+"pdf").status_code,200)
            docs.assert_called_once_with("pdf",None)
            account["paid"]=True
            self.assertEqual(c.get(path+"docx").status_code,200)
            docs.assert_called_with("docx",{"school":"SK Ujian"})
