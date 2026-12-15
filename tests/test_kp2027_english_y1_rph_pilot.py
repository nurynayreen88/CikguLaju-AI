"""Pilot release guard tests; no production credentials or customer access."""
import os
import unittest
from unittest.mock import patch
from flask import Flask
from web import kp2027_english_y1_rph_web as en

class EnglishPilot(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.register_blueprint(en.create_blueprint())
        self.client=self.app.test_client()
        self.prefix="/api/kp2027/sk/tahun-1/bahasa-inggeris-sk"
        self.headers={"Origin":en.ORIGIN}
        self.config={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test","supabase_url":"test","supabase_key":"test"}
        self.account={"authenticated":True,"telegram_user_id":42,"free_remaining":2}

    def test_locked_scope(self):
        self.assertEqual(set(en.inventory()),set(range(1,152)))
        self.assertEqual([en.inventory()[i]["learning_standard"]["code"] for i in range(1,5)],["1.1.1","2.1.1","3.1.1","4.1.1"])
        with self.assertRaises(ValueError):en.render_pair(152,{})

    def test_default_off(self):
        with patch.dict(os.environ,{en.FLAG:"0"}),patch.object(en,"render_pair") as render,patch.object(en,"authorize_rendered_document") as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").status_code,503)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers).status_code,503)
            render.assert_not_called()
            debit.assert_not_called()

    def test_no_session_no_render(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=None),patch.object(en,"render_pair") as render,patch.object(en,"authorize_rendered_document") as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").status_code,401)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers).status_code,401)
            render.assert_not_called()
            debit.assert_not_called()

    def test_allowed_list_and_render_failure_no_debit(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account),patch.object(en,"has_active_paid_access",return_value=False),patch.object(en,"render_pair",side_effect=ValueError("conversion failure")) as render,patch.object(en,"authorize_rendered_document") as debit:
            self.assertEqual(self.client.get(self.prefix+"/available").get_json()["lessons"],[1,2,3,4])
            for bad in (5,151,True):
                self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":bad,"format":"pdf"},headers=self.headers).status_code,404)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"}).status_code,403)
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers).status_code,503)
            render.assert_called_once()
            debit.assert_not_called()

    def test_batch02_separate_gate(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"1",en.BATCH03_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account):
            self.assertEqual(self.client.get(self.prefix+"/available").get_json()["lessons"],list(range(1,9)))
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":9,"format":"pdf"},headers=self.headers).status_code,404)

    def test_batch03_separate_gate(self):
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"1",en.BATCH03_FLAG:"1"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account):
            self.assertEqual(self.client.get(self.prefix+"/available").get_json()["lessons"],list(range(1,21)))
            self.assertEqual(self.client.post(self.prefix+"/download",json={"lesson":21,"format":"pdf"},headers=self.headers).status_code,404)

    def test_render_before_trial_authorization(self):
        events=[]
        def render(*a):events.append("render");return b"word",b"pdf"
        def debit(*a,**k):events.append("debit");return {"allowed":True,"remaining":1}
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.FLAG:"1",en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0"}),patch.object(en,"_config",return_value=self.config),patch.object(en,"verify_session_ticket",return_value=42),patch.object(en,"_lookup",return_value=self.account),patch.object(en,"has_active_paid_access",return_value=False),patch.object(en,"render_pair",side_effect=render),patch.object(en,"authorize_rendered_document",side_effect=debit):
            response=self.client.post(self.prefix+"/download",json={"lesson":1,"format":"pdf"},headers=self.headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.data,b"pdf")
            self.assertEqual(response.headers["X-RPH-Trial-Remaining"],"1")
            self.assertEqual(events,["render","debit"])

    def test_independent_extra_gates(self):
        for (lo,hi),flag in en.EXTRA_FLAGS.items():
            with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0",flag:"1"}):
                self.assertEqual([n for n in sorted(en.APPROVED) if en.released(n)],list(range(1,5))+list(range(lo,hi+1)))
                self.assertFalse(en.released(152))
                self.assertFalse(en.released(True))

    def test_largest_common_sequence_and_tail_gate(self):
        mapping=en.read_locked("kp2027_rpt_t1_bahasa_inggeris_sk_20261130.json",en.MAPPING_BLOB)
        for group in ("A","B"):
            seq=[sp for row in mapping["calendar"][group] for sp in row["standards"]]
            self.assertEqual([en.inventory()[n]["learning_standard"]["code"] for n in range(1,147)],seq[:146])
        seq=[sp for row in mapping["calendar"]["A"] for sp in row["standards"]]
        self.assertEqual([en.inventory()[n]["learning_standard"]["code"] for n in range(1,152)],seq)
        with patch.dict(os.environ,{**{f:"0" for f in en.EXTRA_FLAGS.values()},en.BATCH02_FLAG:"0",en.BATCH03_FLAG:"0"}):
            self.assertFalse(en.released(151))
            with patch.dict(os.environ,{en.EXTRA_FLAGS[(147,151)]:"1"}):
                self.assertTrue(en.released(151))
                self.assertFalse(en.released(146))


class EnglishDKHeaderReflectionTests(unittest.TestCase):
    def test_header_and_reflection_without_touching_manual(self):
        from io import BytesIO
        from docx import Document
        from tools.build_kp2027_english_y1_rph_candidates import render_word
        from web.kp2027_english_y1_rph_web import inventory
        for n in (1, 76, 151):
            row = inventory()[n]
            auto, manual = BytesIO(), BytesIO()
            render_word(row, auto)
            render_word(row, manual, {"Date": "04/01/2027", "Class":"1 Bestari", "Reflection":"Retain the teacher note."})
            dk, filled = Document(auto), Document(manual)
            left, right = dk.tables[0].rows[0].cells[0], dk.tables[0].rows[0].cells[-1]
            self.assertEqual(right.paragraphs[0].text, "Class Information")
            self.assertTrue(all(p.text.endswith("\t:") for p in right.paragraphs[1:]))
            self.assertEqual({p.paragraph_format.tab_stops[0].position.pt for p in left.paragraphs}, {65})
            self.assertEqual({p.paragraph_format.tab_stops[0].position.pt for p in right.paragraphs[1:]}, {84})
            self.assertIn("Day\t: Monday", filled.tables[0].rows[0].cells[-1].text)
            self.assertEqual(filled.tables[-1].rows[-1].cells[-1].text, "Retain the teacher note.")
            reflection = dk.tables[-1].rows[-1].cells[-1].text.splitlines()
            self.assertEqual(reflection[0], " ".join(row["success_criteria"].split()))
            self.assertTrue(reflection[1].startswith("Pupils who met the criteria:"))
            self.assertTrue(reflection[2].startswith("Pupils who need more practice:"))
