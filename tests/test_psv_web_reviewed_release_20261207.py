"""Web PSV release through authenticated Flask and document routes."""
import io
import os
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
from web import psv_ordinary_release_20261207 as psv
from web import rpt_word_master_remote as converter

def to_pdf(data, n, timeout):
    assert n == 1
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/"master.docx").write_bytes(data)
        subprocess.run(["soffice","-env:UserInstallation="+(p/"profile").as_uri(),
                        "--headless","--convert-to","pdf","--outdir",tmp,str(p/"master.docx")],
                       check=True,timeout=timeout,capture_output=True)
        return (p/"master.pdf").read_bytes()

class TestPSVRelease(unittest.TestCase):
    def setUp(self):
        app=Flask(__name__)
        app.register_blueprint(api.create_blueprint())
        self.client=app.test_client()
        self.query=dict(year="4",subject="PSV",unit="Senja Nan Indah",lesson="v-4-003",
                        teacher_class="4 Bestari",teacher_date="2027-01-18",teacher_start="10:00",
                        teacher_end="11:00",teacher_students="28")
        switch=patch.dict(os.environ,{psv.FLAG:"1", psv.SECOND_FLAG:"1"})
        switch.start()
        self.addCleanup(switch.stop)

    def test_identity_for_all_210(self):
        for y in range(2,7):
            rows=api.source_records(y,"PSV")
            self.assertEqual(len(rows),42)
            for row in rows:
                n=row["lesson"]
                self.assertEqual(row["token"],f"v-{y}-{n:03d}")
                r=api.verified_preview(y,"PSV",row["unit"],row["token"])
                if y in psv.YEARS:
                    self.assertIsNotNone(r, (y,n))
                    self.assertEqual(r["source"],psv.SOURCE)
                    self.assertEqual(r["status"],"READY")
                    self.assertTrue(row["textbook_ref"])
                else:
                    self.assertIsNone(r,(y,n))
            row=rows[0]
            self.assertIsNone(api.verified_preview(y,"PSV","Unit palsu",row["token"]))
        with patch.dict(os.environ,{psv.SECOND_FLAG:"0"}):
            self.assertIsNone(api.verified_preview(3,"PSV","Tut Tut Kereta Api","v-3-001"))
            self.assertIsNotNone(api.verified_preview(4,"PSV","Senja Nan Indah","v-4-003"))
        with patch.dict(os.environ,{psv.FLAG:"0"}):
            self.assertIsNone(api.verified_preview(4,"PSV","Senja Nan Indah","v-4-003"))

    def test_y2_unit_and_artwork_are_distinct(self):
        y,n=2,39
        row=api.source_records(y,"PSV")[n-1]
        self.assertEqual(row["unit"],"Segarnya Air Terjun")
        self.assertIn("Suasana Hidupan Laut",row["label"])
        r=psv.plan(y,n)
        self.assertIn("Suasana Hidupan Laut", r["objective"])
        self.assertNotIn("Segarnya Air Terjun",r["objective"])
        self.assertIn("cat poster",r["materials"])
        self.assertNotIn("cat air",r["materials"])
        d=Document(psv.document(y,n,"word",{}))
        header=d.tables[0].cell(0,0).text
        self.assertIn("Segarnya Air Terjun",header)
        self.assertIn("Suasana Hidupan Laut",header)

    def test_house_header_and_reflection_for_both_reviewed_groups(self):
        for year in psv.YEARS:
            for n in (1, 42):
                data=psv.plan(year,n)
                doc=Document(psv.document(year,n,"word",{}))
                subject,klass=doc.tables[0].rows[0].cells
                self.assertEqual(subject.paragraphs[0].text,"Maklumat Subjek")
                self.assertEqual(klass.paragraphs[0].text,"Maklumat Kelas")
                self.assertTrue(all(p.text.endswith("\t:") for p in klass.paragraphs[1:]))
                for cell in (subject,klass):
                    self.assertEqual(len({p.paragraph_format.tab_stops[0].position
                                          for p in cell.paragraphs[1:]}),1)
                auto=doc.tables[-1].cell(1,1).text
                self.assertIn(psv._print(data["evidence"]).strip(),auto)
                self.assertIn("Bilangan murid menguasai:",auto)
                self.assertIn("Bilangan murid belum menguasai:",auto)
                self.assertNotIn("_",auto)
                manual="Cadangan guru.\nUlang teknik secara individu."
                fresh=Document(psv.document(year,n,"word",{"reflection":manual}))
                self.assertEqual(fresh.tables[-1].cell(1,1).text,manual)

    def test_signed_out_and_exhausted_trial(self):
        with patch.object(api,"_account",side_effect=lambda:(None,(jsonify({"code":"LOGIN_REQUIRED"}),401))):
            for x in ("availability","preview","word","pdf"):
                self.assertEqual(self.client.get("/api/web/rph/"+x,query_string=self.query).status_code,401)
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":123},None)),patch.object(api,"_has_paid_access",return_value=False):
            denied=self.client.get("/api/web/rph/word",query_string=self.query)
            self.assertEqual(denied.status_code,403)
            self.assertEqual(denied.json["code"],"FREE_TRIAL_EXHAUSTED")

    def test_paid_word_pdf_use_same_reviewed_template(self):
        with patch.object(api,"_account",return_value=({"free_remaining":0,"telegram_user_id":123},None)),patch.object(api,"_has_paid_access",return_value=True),patch.object(converter,"convert",side_effect=to_pdf):
            available=self.client.get("/api/web/rph/availability",query_string=self.query)
            self.assertEqual(available.status_code,200)
            self.assertEqual(available.json["generator"],psv.SOURCE)
            for fmt in ("word","pdf"):
                res=self.client.post("/api/web/rph/"+fmt,query_string=self.query,
                                     json={"reflection":"25 murid mencapai kriteria."})
                self.assertEqual(res.status_code,200,res.get_data(as_text=True)[:350] if res.status_code!=200 else "")
                self.assertEqual(res.headers["X-RPH-Generator"],psv.SOURCE)
                self.assertEqual(res.headers["X-RPH-Access-Mode"],"paid")
                if fmt=="word":
                    d=Document(io.BytesIO(res.data))
                    self.assertIn("Maklumat Kelas",d.tables[0].cell(0,1).text)
                    self.assertNotIn("Maklumat Kelas",d.tables[0].cell(0,0).text)
                    for col in (0,1):
                        shade=d.tables[0].cell(0,col)._tc.tcPr.find(qn("w:shd"))
                        self.assertEqual(shade.get(qn("w:fill")),"F2EAF6")
                    content=" ".join(cell.text for t in d.tables for row in t.rows for cell in row.cells)
                else:
                    pdf=PdfReader(io.BytesIO(res.data))
                    self.assertEqual(len(pdf.pages),1)
                    content=pdf.pages[0].extract_text()
                for term in ("Senja Nan Indah","3.1.1","4 Bestari","18/01/2027","Isnin",
                             "25 murid mencapai kriteria","Refleksi","basah atas basah","8–9"):
                    self.assertIn(term,content)
            for y,n,expected in ((3,20,"projek persembahan gabungan"),
                                 (6,16,"paksi licin prasiap")):
                row=api.source_records(y,"PSV")[n-1]
                res=self.client.get("/api/web/rph/word",query_string={
                    **self.query,"year":str(y),"unit":row["unit"],"lesson":row["token"]})
                self.assertEqual(res.status_code,200)
                d=Document(io.BytesIO(res.data))
                self.assertIn(expected," ".join(c.text for t in d.tables for row in t.rows for c in row.cells))
            with patch.dict(os.environ,{psv.SECOND_FLAG:"0"}):
                self.assertEqual(self.client.get("/api/web/rph/word",
                    query_string={**self.query,"year":"3","unit":"Tut Tut Kereta Api","lesson":"v-3-001"}).status_code,503)

if __name__=="__main__":
    unittest.main()

