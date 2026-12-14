import io
import os
import re
import unittest
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from docx import Document
from docx.oxml.ns import qn
from flask import Flask, jsonify
from pypdf import PdfReader
from web import english_y5_reviewed_web_20261207 as bank
from web import rpt_word_master_remote as pdf_conversion
from web import unified_rph_web as api

def convert(master, pages, timeout):
    assert pages==1
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/"master.docx").write_bytes(master)
        subprocess.run(["soffice","-env:UserInstallation="+(p/"lo").as_uri(),
                        "--headless","--convert-to","pdf","--outdir",tmp,str(p/"master.docx")],
                       timeout=timeout,check=True,capture_output=True)
        return (p/"master.pdf").read_bytes()

class TestReviewedYear5(unittest.TestCase):
    def setUp(self):
        root=Flask(__name__)
        root.register_blueprint(api.create_blueprint())
        self.client=root.test_client()
        row=api.source_records(5,"ENGLISH")[1]
        self.q={"year":"5","subject":"ENGLISH","unit":row["unit"],"lesson":row["token"],
                "teacher_date":"2027-01-18","teacher_class":"5 Bestari",
                "teacher_start":"08:00","teacher_end":"09:00","teacher_students":"29"}
        p=patch.dict(os.environ,{bank.FLAG:"1"})
        p.start()
        self.addCleanup(p.stop)

    def test_exact_approved_boundary_and_pairs(self):
        all_n=range(1,161)
        ready=[n for n in all_n if bank.reviewed_fields(n)]
        self.assertEqual(set(all_n)-set(ready),bank.CHOICE_LESSONS)
        self.assertEqual(len(ready),151)
        from web.english_y5_standalone_runtime import approved_for_telegram
        self.assertFalse(approved_for_telegram(1))
        lesson1=bank.descriptor(1,"Free time",{})
        self.assertIn("Free time",lesson1["title"])
        self.assertIn("Workbook p.4 Exercise 2",lesson1["telegram_layout"]["phases"][1]["activity"])
        self.assertEqual(lesson1["telegram_layout"]["phases"][1]["notes"],"44 min · SB p.4, CD1.02–03, WB p.4 Ex2")
        for n in ready:
            d=bank.descriptor(n,"Test",{})
            hdr={f["label"]:f["value"] for f in d["telegram_layout"]["header"]}
            fields=dict(bank.reviewed_fields(n))
            for key in ("MAIN CONTENT STANDARD","MAIN LEARNING STANDARD",
                        "COMPLEMENTARY CONTENT STANDARD","COMPLEMENTARY LEARNING STANDARD"):
                self.assertTrue(hdr[key.title()].startswith(fields[key]+" "),(n,key))
            self.assertNotIn("DRAF",d["title"])
            reflection=d["telegram_layout"]["footer"][-1]["value"].splitlines()
            self.assertIn(" ".join(fields["KRITERIA KEJAYAAN"].split()), reflection[0])
            self.assertEqual(reflection[1].strip(),"Number of pupils who met the success criteria:")
            self.assertEqual(reflection[2].strip(),"Number of pupils who need further support:")
            self.assertNotIn("_","\n".join(reflection))
        blank=Document(io.BytesIO(bank.document(lesson1,"word").getvalue()))
        subject,klass=blank.tables[0].rows[0].cells
        self.assertEqual(subject.paragraphs[0].text,"Subject Information")
        self.assertEqual(klass.paragraphs[0].text,"Class Information")
        self.assertTrue(all(p.text.endswith("\t:") for p in klass.paragraphs[1:]))

    def test_protected_routes_and_paid_word_pdf(self):
        with patch.object(api,"_account",side_effect=lambda:(None,(jsonify({"code":"LOGIN_REQUIRED"}),401))):
            for route in ("availability","word","pdf"):
                self.assertEqual(self.client.get("/api/web/rph/"+route,query_string=self.q).status_code,401)
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":47},None)),patch.object(api,"_has_paid_access",return_value=False):
            self.assertEqual(self.client.get("/api/web/rph/pdf",query_string=self.q).json["code"],"FREE_TRIAL_EXHAUSTED")
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":47},None)),patch.object(api,"_has_paid_access",return_value=True),patch.object(pdf_conversion,"convert",side_effect=convert):
            a=self.client.get("/api/web/rph/availability",query_string=self.q)
            self.assertEqual(a.status_code,200)
            self.assertEqual(a.json["status"],"READY")
            self.assertEqual(a.json["generator"],bank.SOURCE)
            self.assertEqual(a.json["formats"],["word","pdf"])
            for fmt in ("word","pdf"):
                r=self.client.post("/api/web/rph/"+fmt,query_string=self.q,
                                   json={"reflection":"25 pupils met the criteria."})
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.headers["X-RPH-Generator"],bank.SOURCE)
                self.assertEqual(r.headers["X-RPH-Access-Mode"],"paid")
                self.assertNotIn("X-RPH-Trial-Remaining",r.headers)
                if fmt=="word":
                    d=Document(io.BytesIO(r.data))
                    self.assertEqual(len(d.tables),4)
                    self.assertIn("Class Information",d.tables[0].cell(0,1).text)
                    self.assertIn("Subject",d.tables[0].cell(0,0).text)
                    for c in d.tables[0].rows[0].cells:
                        self.assertEqual(c._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")),"F2EAF6")
                    out=" ".join(c.text for t in d.tables for rr in t.rows for c in rr.cells)
                else:
                    pdf=PdfReader(io.BytesIO(r.data))
                    self.assertEqual(len(pdf.pages),1)
                    out=pdf.pages[0].extract_text()
                out=" ".join(out.split())
                for phrase in ("5 Bestari","18/01/2027","25 pupils met the criteria","CD1.04","Exercise 6","Main Learning Standard"):
                    self.assertIn(phrase,out)
                self.assertNotIn("CADANGAN CIKGULAJU",out)
            row=api.source_records(5,"ENGLISH")[15]
            proposal={**self.q,"unit":row["unit"],"lesson":row["token"]}
            a=self.client.get("/api/web/rph/availability",query_string=proposal)
            self.assertEqual(a.status_code,200)
            self.assertIn("DRAF",a.json["status"])
            w=self.client.get("/api/web/rph/word",query_string=proposal)
            self.assertEqual(w.status_code,200)
            d=Document(io.BytesIO(w.data))
            self.assertIn("Teacher-choice suggestion",d.tables[0].cell(0,0).text)
            self.assertEqual(self.client.get("/api/web/rph/word",query_string={**self.q,"unit":"Tidak sah"}).status_code,503)
            with patch.dict(os.environ,{bank.FLAG:"0"}):
                self.assertIsNone(bank.reviewed_fields(2))

if __name__=="__main__":
    unittest.main()

