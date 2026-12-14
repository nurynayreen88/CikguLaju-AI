import unittest
from unittest.mock import patch
from hashlib import sha256
from web import kp2027_english_y1_v2_private as v2

class PrivateArchiveTests(unittest.TestCase):
    def test_archive_assembly_and_tampering(self):
        sample=b"abcdef"
        rows=[{"part_no":1,"payload":"\\x616263"},{"part_no":2,"payload":"\\x646566"}]
        with patch.multiple(v2, PART_BYTES=[3,3], ARCHIVE_BYTES=6, DIGEST=sha256(sample).hexdigest()):
            self.assertEqual(v2.assemble(rows),sample)
            with self.assertRaises(ValueError):
                v2.assemble(rows[::-1])
            with self.assertRaises(ValueError):
                v2.assemble(rows[:1])
            with self.assertRaises(ValueError):
                v2.assemble([rows[0],{"part_no":2,"payload":"\\x646567"}])
    def test_version_and_unit(self):
        self.assertEqual(v2.LABEL,"V2 (Text Book Based)")
        self.assertEqual(len(v2.EXPECTED),150)
        self.assertEqual(v2.public_items({1:{"unit":1,"unit_name":"Hello, Friends!","title":"My name","learning_standard":"2.2.2"}}),
                         [{"no":1,"unit":"Unit 1: Hello, Friends!","tajuk":"My name","sp":"2.2.2"}])
    def test_no_public_config(self):
        with self.assertRaises(ValueError):
            v2.fetch_archive("https://wrong.example","x"*40)
        with self.assertRaises(ValueError):
            v2.fetch_archive(v2.HOST,"sb_publishable_"+"x"*40)
    def test_version_flag_separate(self):
        from web.kp2027_english_y1_rph_web import FLAG,create_blueprint
        from flask import Flask
        self.assertNotEqual(FLAG,v2.FLAG)
        app=Flask(__name__)
        app.register_blueprint(create_blueprint())
        app.register_blueprint(create_blueprint(v2=True))
        with patch.dict("os.environ",{v2.FLAG:"0"},clear=False):
            c=app.test_client()
            self.assertEqual(c.get("/api/kp2027/sk/tahun-1/bahasa-inggeris-sk-v2/available").status_code,503)
            self.assertEqual(c.post("/api/kp2027/sk/tahun-1/bahasa-inggeris-sk-v2/download").status_code,503)

class ReviewedOverlayReleaseTests(unittest.TestCase):
    def test_release_data_is_private_bounded_and_pinned(self):
        import json
        from io import BytesIO
        from web import kp27_review_overlay as overlay

        class Response(BytesIO):
            status = 200
        def opener(payload):
            def read(request, timeout):
                self.assertIn("release_state=eq.approved", request.full_url)
                self.assertEqual(timeout, 2)
                return Response(payload)
            return read
        sample=json.dumps([{"lesson":n} for n in overlay.LESSONS], separators=(",",":"))
        cfg={"supabase_url":v2.HOST,"supabase_key":"sb_secret_"+"a"*40}
        with patch.object(overlay,"PAYLOAD_SHA",sha256(sample.encode()).hexdigest()):
            self.assertEqual(overlay.approved_spec(cfg,16,"old",opener(json.dumps([{"payload":sample}]).encode())),
                             {"lesson":16,"state":"approved","prior_reflection":"old"})
            for response in (b"[]",b"not-json",b" " * 8193,b'[{"payload":"tampered"}]'):
                self.assertIsNone(overlay.approved_spec(cfg,16,"old",opener(response)))
            with patch.object(overlay,"Request",side_effect=AssertionError("unexpected request")):
                self.assertIsNone(overlay.approved_spec(cfg,20,"old"))
                self.assertIsNone(overlay.approved_spec({"supabase_url":v2.HOST,"supabase_key":"sb_publishable_"+"a"*40},16,"old"))

    def test_download_does_not_render_for_signed_out_and_keeps_existing_paid_route(self):
        from flask import Flask
        from web import kp2027_english_y1_rph_web as route
        cfg={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"synthetic-session"}
        app=Flask(__name__)
        app.register_blueprint(route.create_blueprint(v2=True))
        c=app.test_client()
        url="/api/kp2027/sk/tahun-1/bahasa-inggeris-sk-v2/download"
        req={"headers":{"Origin":route.ORIGIN}, "json":{"lesson":16,"format":"pdf"}}
        with patch.dict("os.environ",{v2.FLAG:"1"}),patch.object(route,"_config",return_value=cfg),patch.object(route,"verify_session_ticket",return_value=None) as session,patch.object(v2,"render_pair",return_value=(b"Word",b"%PDF-mock")) as render:
            self.assertEqual(c.post(url,**req).status_code,401)
            render.assert_not_called()
            session.return_value=123
            with patch.object(route,"_lookup",return_value={"telegram_user_id":123,"authenticated":True}),patch.object(route,"has_active_paid_access",return_value=True),patch.object(route,"debit_shared_trial") as debit:
                result=c.post(url,**req)
                self.assertEqual(result.data,b"%PDF-mock")
                self.assertEqual(result.headers["Cache-Control"],"no-store, private")
                debit.assert_not_called()

class BrightMindsWordDeliveryTests(unittest.TestCase):
    def test_word_does_not_require_pdf_and_formats_share_one_preparation(self):
        with patch.object(v2,"_prepare_word",return_value=(b"master",["lesson"])) as prepare, \
             patch("web.rpt_word_master_remote.convert",side_effect=TimeoutError("converter busy")) as convert:
            self.assertEqual(v2.render_word(1,{},{}),b"master")
            prepare.assert_called_once_with(1,{}, {})
            convert.assert_not_called()
            with self.assertRaises(TimeoutError):
                v2.render_pair(1,{}, {})
            convert.assert_called_once_with(b"master",1,timeout=22)

    def test_paid_and_trial_use_word_route_only_after_authorization(self):
        from flask import Flask
        from web import kp2027_english_y1_rph_web as route
        app=Flask(__name__)
        app.register_blueprint(route.create_blueprint(v2=True))
        c=app.test_client()
        url="/api/kp2027/sk/tahun-1/bahasa-inggeris-sk-v2/download"
        cfg={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"test-only",
             "supabase_url":"https://example.invalid","supabase_key":"test-only"}
        acct={"telegram_user_id":123,"authenticated":True,"free_remaining":2}
        headers={"Origin":route.ORIGIN}
        fields={"teacher_class":"1 Bestari"}
        with patch.dict("os.environ",{v2.FLAG:"1"}), patch.object(route,"_config",return_value=cfg), \
             patch.object(route,"verify_session_ticket",return_value=None) as auth, \
             patch.object(route,"_lookup",return_value=acct), patch.object(route,"has_active_paid_access",return_value=True) as paid, \
             patch.object(v2,"render_word",return_value=b"PK master") as word, \
             patch.object(v2,"render_pair",side_effect=TimeoutError("converter busy")) as pair, \
             patch.object(route,"authorize_rendered_document",return_value={"allowed":True,"remaining":1}) as debit:
            self.assertEqual(c.post(url,headers=headers,json={"lesson":1,"format":"word"}).status_code,401)
            word.assert_not_called();debit.assert_not_called()
            auth.return_value=123
            self.assertEqual(c.post(url,json={"lesson":1,"format":"word"}).status_code,403)
            word.assert_not_called()
            result=c.post(url,headers=headers,json={"lesson":1,"format":"word",**fields})
            self.assertEqual((result.status_code,result.data),(200,b"PK master"))
            self.assertIn(".docx",result.headers["Content-Disposition"])
            self.assertEqual(result.headers["Cache-Control"],"no-store, private")
            word.assert_called_once_with(1,fields,cfg)
            pair.assert_not_called();debit.assert_not_called()
            paid.return_value=False
            result=c.post(url,headers=headers,json={"lesson":1,"format":"pdf"})
            self.assertEqual(result.status_code,503)
            debit.assert_not_called()
            word.side_effect=ValueError("unavailable master")
            self.assertEqual(c.post(url,headers=headers,json={"lesson":1,"format":"word"}).status_code,503)
            debit.assert_not_called()
            word.side_effect=None
            result=c.post(url,headers=headers,json={"lesson":1,"format":"word"})
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.headers["X-RPH-Trial-Remaining"],"1")
            self.assertEqual(debit.call_args.args[:3],(acct,123,b"PK master"))


if __name__=="__main__":
    unittest.main()

class BrightMindsHouseDeliveryTests(unittest.TestCase):
    @staticmethod
    def fixture(criterion, reflection):
        from docx import Document
        from io import BytesIO
        d = Document()
        l, r = d.add_table(rows=1, cols=2).rows[0].cells
        for c, texts in (
            (l, ("Subject\tEnglish", "Year\tYear 1", "Topic\tUnit 1: Hello, Friends!")),
            (r, ("Class\t1 Bestari", "Date\t04/01/2027", "Time\t08:00 - 09:00", "Number of Pupils\t25")),
        ):
            c.paragraphs[0].add_run(texts[0])
            for x in texts[1:]:
                c.add_paragraph(x)
        t = d.add_table(rows=2, cols=2)
        for row, (label, text) in zip(t.rows, (("Success Criteria", criterion),("Reflection", reflection))):
            row.cells[0].text=label
            row.cells[1].text=text
        b=BytesIO();d.save(b)
        return b.getvalue()

    def test_final_approved_reflection_updates_existing_pdf_parity(self):
        from io import BytesIO
        from zipfile import ZipFile
        from docx import Document
        final_criterion="Say two greetings clearly when shown a familiar picture."
        prior="The original archived target."
        reviewed="The approved new reflection. Follow-up: re-model the two greetings."
        original=self.fixture("An earlier target that must not be used.",prior)
        after=self.fixture(final_criterion,reviewed)
        b=BytesIO()
        with ZipFile(b,"w") as z:
            z.writestr("dummy",b"x")
        with patch.object(v2,"load_private",return_value=(b.getvalue(),{16:{"reflection":prior}})), \
             patch.object(v2,"verify_member",return_value=original), \
             patch.object(v2,"personalize",return_value=(original,[prior,"1 Bestari"])), \
             patch("web.kp27_review_overlay.approved_spec",return_value={"prior_reflection":prior}), \
             patch("web.kp27_review_overlay.apply_overlay",return_value=(after,[final_criterion,reviewed])):
            raw,expected=v2._prepare_word(16,{},{"supabase_url":"unit-test","supabase_key":"unit-test"})
        d=Document(BytesIO(raw))
        heading=d.tables[0].rows[0].cells[-1].text
        self.assertIn("Day\t: Monday",heading)
        r=d.tables[-1].rows[-1].cells[-1].text
        self.assertIn(final_criterion,r)
        self.assertIn("re-model the two greetings",r)
        self.assertEqual(len(r.splitlines()),3)
        self.assertNotIn(reviewed,expected)
        self.assertNotIn(prior,expected)
        self.assertIn(r,expected)

    def test_manual_note_and_unknown_shape_are_preserved(self):
        from io import BytesIO
        from docx import Document
        from web.english_sk_book_house_header import align_book_delivery
        note="Do not replace this teacher note."
        raw=self.fixture("A genuine criterion.",note)
        finished,change=align_book_delivery(raw,automatic=False)
        self.assertIsNone(change)
        self.assertEqual(Document(BytesIO(finished)).tables[-1].rows[-1].cells[-1].text,note)
        d=Document();d.add_paragraph("Unknown layout");b=BytesIO();d.save(b)
        self.assertEqual(align_book_delivery(b.getvalue(),automatic=True),(b.getvalue(),None))
