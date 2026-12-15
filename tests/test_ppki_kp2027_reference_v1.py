from hashlib import sha256
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile
from flask import Flask
from web import ppki_kp2027_reference_v1 as ref


class ReferenceReleaseTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.register_blueprint(ref.create_blueprint())
        self.client=self.app.test_client()
        self.url=ref.API+"/bahasa-melayu"
        self.cfg={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"fixture","supabase_url":"https://example.invalid","supabase_key":"fixture"}
        self.acct={"authenticated":True,"telegram_user_id":12,"free_remaining":4}
        self.orig={"Origin":ref.ORIGIN}

    def test_all_subjects_and_unchanged_paid_rpt(self):
        self.assertEqual(sum(ref.COUNTS.values()),1088)
        self.assertEqual([len(x["items"]) for x in ref.catalog().values()],list(ref.COUNTS.values()))
        self.assertEqual(len(ref.rpt_entries(True)),6)
        self.assertTrue(all(not e["years"][0]["docx_ready"] for e in ref.rpt_entries(False)))
        self.assertTrue(all(e["years"][0]["is_draft"] for e in ref.rpt_entries(True)))

    def test_guest_cannot_enumerate_or_download(self):
        with patch.object(ref,"_config",return_value=self.cfg),patch.object(ref,"verify_session_ticket",return_value=None):
            for name in ("/available","/rpt.pdf","/rpt.docx"):
                self.assertEqual(self.client.get(self.url+name).status_code,401)
            self.assertEqual(self.client.post(self.url+"/rph",json={"lesson":1,"format":"pdf"},headers=self.orig).status_code,401)

    def test_contract_trial_reflection_and_paid_rpt(self):
        document=b"%PDF-1.5\nfixture"
        with patch.object(ref,"_config",return_value=self.cfg),patch.object(ref,"verify_session_ticket",return_value=12),patch.object(ref,"_lookup",return_value=self.acct),patch.object(ref,"has_active_paid_access",return_value=False) as paid,patch.object(ref,"member",return_value=(document,"test.pdf")) as member,patch.object(ref,"fill_compact_word",side_effect=lambda source,values: (source,[])),patch.object(ref,"authorize_rendered_document",return_value={"allowed":True,"remaining":3}) as debit:
            avail=self.client.get(self.url+"/available").get_json()
            self.assertEqual(len(avail["items"]),320)
            self.assertIn("Rujukan sementara",avail["academic_status"])
            self.assertNotIn("archives",avail)
            self.assertEqual(self.client.get(self.url+"/rpt.docx").status_code,403)
            self.assertEqual(self.client.get(self.url+"/rpt.pdf").status_code,200)
            debit.assert_not_called()
            self.assertEqual(self.client.post(self.url+"/rph",json={"lesson":320,"format":"pdf"}).status_code,403)
            self.assertEqual(self.client.post(self.url+"/rph",json={"lesson":321,"format":"pdf"},headers=self.orig).status_code,404)
            res=self.client.post(self.url+"/rph",json={"lesson":320,"format":"pdf"},headers=self.orig)
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.data,document)
            self.assertEqual(res.headers["X-RPH-Trial-Remaining"],"3")
            self.assertEqual(res.headers["X-CikguLaju-Source-SHA256"],sha256(document).hexdigest())
            member.side_effect=ValueError("fixture")
            failed=self.client.post(self.url+"/rph",json={"lesson":1,"format":"pdf"},headers=self.orig)
            self.assertEqual(failed.status_code,503)
            self.assertEqual(debit.call_count,1)
            paid.return_value=True
            member.side_effect=None
            self.assertEqual(self.client.get(self.url+"/rpt.docx").status_code,200)

    def test_manifest_is_bound_to_signed_download_paths_in_current_ui(self):
        s=Path("web_v1_static_preview/index.html").read_text()
        for slug,entry in ref.catalog().items():
            self.assertIn(entry["code"],s)
            self.assertIn(ref.API+"/"+slug+"/rpt.",s)
        self.assertIn("maxPkLessons",s)
        self.assertIn("Padanan DK akhir belum disahkan",s)
        self.assertIn('subject.endsWith("_pk_rujukan")',s)
