"""Exercise real protected endpoints with synthetic accounts and no external writes."""
import io
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import fitz
import unittest
from unittest.mock import patch
from flask import Flask, jsonify
from docx import Document
from web import unified_rph_web as api
from web import native_telegram_sequence_rph_client as native
from web import rph_delivery_quota as quota
from web import rpt_word_master_remote as converter
from web import science_y23_ordinary_web as bank
import web_v1_telegram_auth_routes as auth
from test_science_y23_ordinary_web_20261207 import catalogue


def convert_in_test(raw, pages, *, timeout):
    assert pages == 1
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p / "master.docx").write_bytes(raw)
        subprocess.run([shutil.which("soffice"), "-env:UserInstallation="+(p/"profile").as_uri(),
                        "--headless", "--convert-to", "pdf", "--outdir", tmp, str(p/"master.docx")],
                       check=True, capture_output=True, timeout=timeout)
        return (p / "master.pdf").read_bytes()


class ScienceHTTP(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(api.create_blueprint())
        self.client = app.test_client()
        units, lessons = catalogue(2)
        self.route = "/api/web/rph/"
        self.args = dict(year="2", subject="SCIENCE", unit=units[0]["value"],
                         lesson="sci-ordinary-y2-qa-01", teacher_class="2 Contoh",
                         teacher_date="2027-01-12", teacher_students="28")
        for p in (patch.dict(os.environ,{bank.FLAG:"1"}),
                  patch.object(native,"list_native_units", return_value=units),
                  patch.object(native,"list_native_lessons", side_effect=lambda y,s,u:lessons[u])):
            p.start()
            self.addCleanup(p.stop)

    def test_requires_signed_in_account(self):
        with patch.object(api,"_account",side_effect=lambda:(None,(jsonify({}),401))):
            for target in ("availability","word","pdf"):
                self.assertEqual(self.client.get(self.route+target,query_string=self.args).status_code,401)

    def test_paid_download_and_legacy_repair_preserve_identity(self):
        with patch.object(api,"_account",return_value=({"telegram_user_id":1111,"free_remaining":0},None)), \
             patch.object(api,"_has_paid_access",return_value=True):
            for token in (self.args["lesson"],"SCI-Y2-PDP-051"):
                args = dict(self.args,lesson=token)
                avail = self.client.get(self.route+"availability",query_string=args)
                self.assertEqual(avail.status_code,200)
                self.assertEqual(avail.get_json()["generator"],bank.SOURCE)
                self.assertNotIn("fields",avail.get_json())
                res=self.client.post(self.route+"word",query_string=args,json={"reflection":"Pemerhatian awal."})
                self.assertEqual(res.status_code,200)
                self.assertEqual(res.headers["X-RPH-Generator"],bank.SOURCE)
                self.assertIn(token,res.headers["Content-Disposition"])
                d=Document(io.BytesIO(res.data))
                self.assertIn("2 Contoh",d.tables[0].cell(1,2).text)
                self.assertIn("Pemerhatian awal.",d.tables[0].cell(15,1).text)
            with patch.object(converter,"convert",side_effect=convert_in_test):
                pdf = self.client.get(self.route+"pdf",query_string=self.args)
                self.assertEqual(pdf.status_code,200)
                self.assertEqual(pdf.headers["X-RPH-Generator"],bank.SOURCE)
                with fitz.open(stream=pdf.data,filetype="pdf") as d:
                    self.assertEqual(len(d),1)
                    self.assertIn("Ciri yang diwarisi",d[0].get_text())
            invalid = self.client.get(self.route+"word",
                query_string=dict(self.args,unit="u"+"2"*24))
            self.assertEqual(invalid.status_code,503)

    def test_trial_charges_only_after_document_and_converter_failure_is_free(self):
        with patch.object(api,"_account",return_value=({"telegram_user_id":1111,"free_remaining":2},None)), \
             patch.object(api,"_has_paid_access",return_value=False), \
             patch.object(auth,"_config",return_value={"account_backend":"supabase","supabase_url":"fixture","supabase_key":"fixture"}), \
             patch.object(quota,"authorize_rendered_document",return_value={"allowed":True,"remaining":1}) as debit:
            avail=self.client.get(self.route+"availability",query_string=self.args)
            self.assertEqual(avail.get_json()["access_status"],"trial")
            debit.assert_not_called()
            with patch.object(converter,"convert",side_effect=RuntimeError("synthetic converter failure")):
                res=self.client.get(self.route+"pdf",query_string=self.args)
                self.assertEqual(res.status_code,503)
                debit.assert_not_called()
            res=self.client.get(self.route+"word",query_string=self.args)
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.headers["X-RPH-Trial-Remaining"],"1")
            debit.assert_called_once()
