from io import BytesIO
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from docx import Document
from docx.oxml.ns import qn
from flask import Flask, jsonify
from pypdf import PdfReader

from web import unified_rph_web as api
from web import english_native_relayout_20261207 as relayout
from web import native_telegram_rph_client as native
from web import rpt_word_master_remote as remote
from web.rph_table_layout import build_rph_table_docx

def convert(data,pages,timeout):
    assert pages==1
    with tempfile.TemporaryDirectory(prefix="eng2-reformatted-") as temp:
        p=Path(temp)
        (p/"native.docx").write_bytes(data)
        subprocess.run(["soffice","-env:UserInstallation="+(p/"lo").as_uri(),
                        "--headless","--convert-to","pdf","--outdir",str(p),str(p/"native.docx")],
                       timeout=timeout,check=True,capture_output=True)
        return (p/"native.pdf").read_bytes()

class EnglishY2NativeRelayout(unittest.TestCase):
    def setUp(self):
        app=Flask(__name__)
        app.register_blueprint(api.create_blueprint())
        self.client=app.test_client()
        row=api.source_records(2,"ENGLISH")[0]
        self.q={"year":"2","subject":"ENGLISH","unit":row["unit"],"lesson":row["token"],
                "teacher_class":"2 Bestari","teacher_date":"2027-01-18",
                "teacher_start":"08:00","teacher_end":"09:00","teacher_students":"29"}

    def test_reviewed_four_table_uses_exact_source_and_keeps_pupil_evidence(self):
        d=Document()
        d.add_paragraph("DAILY LESSON PLAN")
        head=d.add_table(rows=1, cols=2)
        meta={"Subject":"English","Year / Form":"Year 2","Topic":"My school"}
        teacher={"Class":"2 Bestari","Date":"18 January 2027","Day":"Monday",
                 "Time":"8:00 am - 9:00 am","Number of Pupils":"29"}
        for group, cell in zip((meta, teacher), head.rows[0].cells):
            for i,(name,value) in enumerate(group.items()):
                line=cell.add_paragraph() if i else cell.paragraphs[0]
                line.add_run(f"{name}\t{value}")
        body=d.add_table(rows=0, cols=2)
        source={k:f"Original {k}" for k in sorted(relayout._META-set(meta)-set(teacher))}
        source["Teaching and Learning Materials"]="Workbook p.12"
        source["Success Criteria"]="Name two school objects independently."
        for label,value in source.items():
            a,b=body.add_row().cells
            a.text,b.text=label,value
        grid=d.add_table(rows=1, cols=3)
        for c,v in zip(grid.rows[0].cells,("Phase","Teaching and Learning Activities","Notes")):
            c.text=v
        main="Activity 1 — Model words\n**Teacher:** Model\nActivity 2 — Practise together"
        for name,value in zip(relayout._PHASES,("Show the picture.",main,"Recap two words.")):
            a,b,c=grid.add_row().cells
            a.text,b.text,c.text=name,value,""
        footer=d.add_table(rows=0, cols=2)
        for label in relayout._FOOTER:
            a,b=footer.add_row().cells
            a.text,b.text=label,""
        raw=json.dumps({**meta,**source},ensure_ascii=False,sort_keys=True)
        pin=hashlib.sha256((raw+main).encode()).hexdigest()
        steps=[("1. Teacher: Model two words.","2. Pupils: Repeat them."),
               ("1. Teacher: Hold up a picture.","2. Pupils: Name the object."),
               ("1. Teacher: Show the final pair.","2. Pupils: Name both without prompts.")]
        recipe={"pin":pin,"prior":"Familiar school objects","diff":"Give picture cues as needed.",
                "steps":steps}
        selection={"subject":"ENGLISH","source":"existing-standalone-rph",
                   "year":2,"selection":"e-2-001",
                   "teacher":{"reflection":"Teacher reflection exactly as entered."}}

        def render(chosen):
            out=BytesIO()
            d.save(out)
            return relayout.reformat(out.getvalue(),chosen)

        with patch.dict(relayout._Y2_EDITORIAL,{1:recipe}):
            reviewed=Document(render(selection))
            text=" ".join(c.text for t in reviewed.tables for r in t.rows for c in r.cells)
            for phrase in ("2 Bestari","Workbook p.12",source["Main Learning Standard"],
                           source["Success Criteria"],steps[-1][1],
                           "Teacher reflection exactly as entered."):
                self.assertIn(phrase,text)
            self.assertNotIn("**Teacher:**",text)
            with self.assertRaises(ValueError):
                render({**selection,"selection":"e-2-002"})
            body.cell(0,1).text="A changed source value"
            with self.assertRaisesRegex(ValueError,"source changed"):
                render(selection)

    def test_y6_reflection_cleanup_preserves_verified_content(self):
        criterion = "Write five ordered steps with suitable punctuation."
        reference = "Source: Official KPM Primary Year 6 SK SOW, Lesson 21; Anthology pp.28–29."
        layout = {
            "header": [{"label": key, "value": "____"} for key in relayout._Y6_CLASS_LABELS]
                      + [{"label": "Success Criteria", "value": criterion}],
            "phases": [{"label": "Main Activities", "activity": "Read, sequence and explain."}],
            "footer": [
                {"label": "Remedial / Enrichment", "value": "Support: model one step.\n"
                 + reference + relayout._Y6_EDITOR_NOTE
                 + "\n\n**Teacher reflection:** " + relayout._Y6_GENERIC_REFLECTION},
                {"label": "Reflection", "value": relayout._Y6_GENERIC_REFLECTION},
            ],
        }
        relayout._clean_y6(layout, 21, None)
        self.assertEqual(layout["footer"][0]["value"], "Support: model one step.\n" + reference)
        self.assertIn(criterion, layout["footer"][1]["value"])
        self.assertTrue(all(item["value"] == "" for item in layout["header"][:-1]))
        self.assertEqual(layout["phases"][0]["activity"], "Read, sequence and explain.")
        relayout._clean_y6(layout, 21, "My observation.\nMy next step.")
        self.assertEqual(layout["footer"][1]["value"], "My observation.\nMy next step.")

    def test_authenticated_delivery_keeps_native_content(self):
        calls=[]
        def orig(plan,fmt):
            self.assertEqual(fmt,"word")
            calls.append(plan["lesson"])
            layout=plan["telegram_layout"]
            layout["phases"][1]["notes"]="Original source: Student’s Book p.34; Workbook p.12."
            layout["footer"][-1]["value"]="Teacher supplied reflection, kept exactly."
            header={x["label"]:x for x in layout["header"]}
            header["Main Learning Standard"]["value"]="4.2.1 Exact native learning standard"
            header["Complementary Learning Standard"]["value"]="2.1.1 Exact native complementary standard"
            return build_rph_table_docx(plan,api.SUBJECT_LABELS)
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":42},None)),patch.object(api,"_has_paid_access",return_value=True),patch.object(native,"request_native_rph",side_effect=orig),patch.object(remote,"convert",side_effect=convert):
            for year in (2,3,4,6):
                row=api.source_records(year,"ENGLISH")[0]
                query={**self.q,"year":str(year),"unit":row["unit"],"lesson":row["token"],
                       "teacher_class":f"{year} Bestari"}
                for fmt in ("word","pdf"):
                    res=self.client.get("/api/web/rph/"+fmt,query_string=query)
                    self.assertEqual(res.status_code,200)
                    self.assertEqual(res.headers["X-RPH-Generator"],"telegram-native")
                    if fmt=="word":
                        d=Document(BytesIO(res.data))
                        self.assertEqual(len(d.tables),4)
                        self.assertIn("Class Information",d.tables[0].cell(0,1).text)
                        self.assertIn("Subject",d.tables[0].cell(0,0).text)
                        for c in d.tables[0].rows[0].cells:
                            self.assertEqual(c._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")),"F2EAF6")
                        text=" ".join(c.text for t in d.tables for rr in t.rows for c in rr.cells)
                    else:
                        p=PdfReader(BytesIO(res.data))
                        self.assertEqual(len(p.pages),1)
                        text=p.pages[0].extract_text()
                    text=" ".join(text.split())
                    for phrase in (f"{year} Bestari","4.2.1 Exact native learning standard",
                                   "2.1.1 Exact native complementary standard","Workbook p.12",
                                   "Teacher supplied reflection, kept exactly."):
                        self.assertIn(phrase,text)
            self.assertEqual(calls,[1]*8)


    def test_same_palette_for_ordinary_english_word_and_pdf(self):
        import fitz
        from web.rph_subject_palette import FLAG, subject_color

        def source(plan, fmt):
            self.assertEqual(fmt, "word")
            return build_rph_table_docx(plan, api.SUBJECT_LABELS)

        with patch.dict("os.environ", {FLAG:"1"}), patch.object(api, "_account",
                return_value=({"free_remaining":0,"telegram_user_id":42},None)), patch.object(
                api,"_has_paid_access",return_value=True), patch.object(native,"request_native_rph",
                side_effect=source), patch.object(remote,"convert",side_effect=convert):
            expected = subject_color("ENGLISH")
            for year in (2,3,4,6):
                row=api.source_records(year,"ENGLISH")[0]
                query={**self.q,"year":str(year),"unit":row["unit"],"lesson":row["token"]}
                word=self.client.get("/api/web/rph/word",query_string=query)
                pdf=self.client.get("/api/web/rph/pdf",query_string=query)
                self.assertEqual((word.status_code,pdf.status_code),(200,200))
                for cell in Document(BytesIO(word.data)).tables[0].rows[0].cells:
                    self.assertEqual(cell._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")),expected)
                with fitz.open(stream=pdf.data,filetype="pdf") as doc:
                    self.assertEqual(len(doc),1)
                    self.assertIn(expected, {"".join(f"{round(255*c):02X}" for c in shape["fill"])
                        for shape in doc[0].get_drawings() if shape.get("fill") and len(shape["fill"])==3})

    def test_only_existing_ordinary_selected_years_enabled(self):
        for year in (2,3,4,6):
            self.assertTrue(relayout.applicable({"subject":"ENGLISH","year":year,
                "source":"existing-standalone-rph","selection":f"e-{year}-001"}))

    def test_unrecognised_word_keeps_original_format(self):
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":42},None)),patch.object(api,"_has_paid_access",return_value=True),patch.object(native,"request_native_rph",side_effect=lambda _plan,fmt:BytesIO(("original-"+fmt).encode())):
            for fmt in ("word","pdf"):
                r=self.client.get("/api/web/rph/"+fmt,query_string=self.q)
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.data,("original-"+fmt).encode())

    def test_failed_access_does_not_call_native(self):
        with patch.object(api,"_account",side_effect=lambda:(None,(jsonify({"code":"LOGIN_REQUIRED"}),401))),patch.object(native,"request_native_rph") as call:
            self.assertEqual(self.client.get("/api/web/rph/word",query_string=self.q).status_code,401)
            call.assert_not_called()

    def test_only_charge_once_after_successful_word_to_pdf(self):
        from web import rph_delivery_quota
        import web_v1_telegram_auth_routes as auth
        cfg={"account_backend":"supabase","supabase_url":"https://fixture.invalid","supabase_key":"fixture-only"}
        for fails in (False,True):
            with self.subTest(fails=fails):
                events=[]
                def orig(plan,fmt):
                    events.append(("render",fmt))
                    return build_rph_table_docx(plan,api.SUBJECT_LABELS)
                def converter(data,pages,timeout):
                    events.append(("convert",pages))
                    if fails:
                        raise ValueError("fixture converter error")
                    return convert(data,pages,timeout)
                def bill(account,uid,data,url,key):
                    self.assertEqual(uid,42)
                    self.assertTrue(data.startswith(b"%PDF-"))
                    events.append(("charge",1))
                    return {"allowed":True,"remaining":4}
                with patch.object(api,"_account",return_value=({"free_remaining":5,"telegram_user_id":42},None)),patch.object(api,"_has_paid_access",return_value=False),patch.object(native,"request_native_rph",side_effect=orig),patch.object(remote,"convert",side_effect=converter),patch.object(auth,"_config",return_value=cfg),patch.object(rph_delivery_quota,"authorize_rendered_document",side_effect=bill) as deduct:
                    r=self.client.get("/api/web/rph/pdf",query_string=self.q)
                    if fails:
                        self.assertEqual(r.status_code,503)
                        self.assertNotIn("X-RPH-Trial-Remaining",r.headers)
                        self.assertEqual(events,[("render","word"),("convert",1)])
                        deduct.assert_not_called()
                    else:
                        self.assertEqual(r.status_code,200)
                        self.assertEqual(r.headers["X-RPH-Trial-Remaining"],"4")
                        self.assertEqual(events,[("render","word"),("convert",1),("charge",1)])
                        deduct.assert_called_once()

    def test_invalid_year_and_non_native_routes_untouched(self):
        for plan in (
            {"subject":"ENGLISH","year":5,"source":"existing-standalone-rph","selection":"e-5-003"},
            {"subject":"ENGLISH","year":2,"source":"telegram-integrated-english-2027","selection":"e-2-003"},
            {"subject":"PSV","year":2,"source":"existing-standalone-rph","selection":"v-2-003"},
        ):
            self.assertFalse(relayout.applicable(plan))
