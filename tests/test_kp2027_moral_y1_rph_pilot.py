"""Pilot release guard tests; no production credentials or customer access."""
import os
import unittest
from unittest.mock import patch
from flask import Flask
from web import kp2027_moral_y1_rph_web as en

class MoralPilot(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.register_blueprint(en.create_blueprint())
        self.client=self.app.test_client()
        self.prefix="/api/kp2027/sk/tahun-1/pendidikan-moral"
        self.headers={"Origin":en.ORIGIN}
        self.config={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test","supabase_url":"test","supabase_key":"test"}
        self.account={"authenticated":True,"telegram_user_id":42,"free_remaining":2}

    def test_locked_scope(self):
        self.assertEqual(set(en.inventory()),set(range(1,114)))
        self.assertEqual([en.inventory()[i]["learning_standard"]["code"] for i in range(1,5)],["1.1.1","1.1.1","1.1.2","1.1.2"])
        with self.assertRaises(ValueError):en.render_pair(114,{})

    def test_default_off(self):
        with patch.dict(os.environ,{en.FLAG:"0"}),patch.object(en,"render_pair") as render,patch.object(en,"authorize_rendered_document") as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").status_code,503)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers).status_code,503)
            render.assert_not_called()
            debit.assert_not_called()

    def test_no_session_no_render(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0",en.BATCH04_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=None),patch.object(en,"render_pair") as render,patch.object(en,"authorize_rendered_document") as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").status_code,401)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers).status_code,401)
            render.assert_not_called()
            debit.assert_not_called()

    def test_allowed_list_and_render_failure_no_debit(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0",en.BATCH04_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account),patch.object(en,"has_active_paid_access",return_value=False),patch.object(en,"render_pair",side_effect=ValueError("conversion failure")) as render,patch.object(en,"authorize_rendered_document") as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").get_json()["lessons"],list(range(1,13)))
            for bad in (13,113,True):
                self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":bad,"format":"pdf"},headers=self.headers).status_code,404)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"}).status_code,403)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers).status_code,503)
            render.assert_called_once()
            debit.assert_not_called()

    def test_batch02_independent_flag(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"1",en.BATCH03_FLAG:"0",en.BATCH04_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account),patch.object(en,"has_active_paid_access",return_value=False),patch.object(en,"render_pair",return_value=(b"word",b"pdf")) as render,patch.object(en,"authorize_rendered_document",return_value={"allowed":True,"remaining":1}) as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").get_json()["lessons"],list(range(1,25)))
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":13,"format":"pdf"},headers=self.headers).status_code,200)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":25,"format":"pdf"},headers=self.headers).status_code,404)
            render.assert_called_once()
            debit.assert_called_once()

    def test_batch03_independent_flag(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"1",en.BATCH03_FLAG:"1",en.BATCH04_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account),patch.object(en,"has_active_paid_access",return_value=False),patch.object(en,"render_pair",return_value=(b"word",b"pdf")) as render,patch.object(en,"authorize_rendered_document",return_value={"allowed":True,"remaining":1}) as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").get_json()["lessons"],list(range(1,37)))
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":25,"format":"pdf"},headers=self.headers).status_code,200)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":37,"format":"pdf"},headers=self.headers).status_code,404)
            render.assert_called_once()
            debit.assert_called_once()

    def test_batch04_independent_flag(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"1",en.BATCH03_FLAG:"1",en.BATCH04_FLAG:"1"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account),patch.object(en,"has_active_paid_access",return_value=False),patch.object(en,"render_pair",return_value=(b"word",b"pdf")) as render,patch.object(en,"authorize_rendered_document",return_value={"allowed":True,"remaining":1}) as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").get_json()["lessons"],list(range(1,49)))
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":37,"format":"pdf"},headers=self.headers).status_code,200)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":49,"format":"pdf"},headers=self.headers).status_code,404)
            render.assert_called_once()
            debit.assert_called_once()

    def test_render_before_trial_authorization(self):
        events=[]
        def render(*a):events.append("render");return b"word",b"pdf"
        def debit(*a,**k):events.append("debit");return {"allowed":True,"remaining":1}
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0",en.BATCH04_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account),patch.object(en,"has_active_paid_access",return_value=False),patch.object(en,"render_pair",side_effect=render),patch.object(en,"authorize_rendered_document",side_effect=debit):
            response=self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.data,b"pdf")
            self.assertEqual(response.headers["X-RPH-Trial-Remaining"],"1")
            self.assertEqual(events,["render","debit"])

    def test_extra_gates(self):
        for (lo,hi),flag in en.EXTRA_FLAGS.items():
            with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0",en.BATCH04_FLAG:"0",flag:"1"}):
                self.assertEqual([n for n in sorted(en.APPROVED) if en.released(n)],list(range(1,13))+list(range(lo,hi+1)))
                self.assertFalse(en.released(114))
                self.assertFalse(en.released(True))

    def test_full_rpt_sequence(self):
        mapping=en.read_locked("kp2027_rpt_t1_pendidikan_moral_20261130.json",en.MAPPING_BLOB)
        for group in ("A","B"):
            seq=[sp for row in mapping["calendar"][group] for sp in row["standards"]]
            self.assertEqual([en.inventory()[n]["learning_standard"]["code"] for n in range(1,114)],seq)
