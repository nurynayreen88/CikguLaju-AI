import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from docx import Document
import fitz
from web import bm_pkjr_catalogue_20261207 as bank
from web import bm_y2_ordinary_release_20261206 as bm2
from web import bm_y3_ordinary_review_pilot_20261207 as bm3

class PKJR(unittest.TestCase):
    def test_catalogue_coverage_and_strict_scope(self):
        native=[{"value":"Kekeluargaan","label":"Kekeluargaan"}]
        for year in (2,3,4,5,6):
            themes=bank.append_theme(year,native)
            self.assertEqual(themes[:-1],native)
            self.assertEqual(themes[-1]["value"],bank.THEME)
            units=bank.choices(year,"bm-units","","")
            self.assertEqual(len(units),6)
            for item in units:
                unit=item["value"]
                topics=bank.choices(year,"bm-topics",unit,"")
                self.assertEqual(len(topics),1)
                topic=topics[0]["value"]
                row=bank.choices(year,"bm-pdp",unit,topic)[0]
                n=bank.resolve(year,unit,row["value"])
                self.assertEqual(bank.ROWS[(year,n)]["title"],topic)
                self.assertIn(f"T{year}",row["activitybook_ref"])
                with self.assertRaises(ValueError):
                    bank.resolve(3 if year == 2 else 2,unit,row["value"])
                with self.assertRaises(ValueError):
                    bank.resolve(year,"Unit bukan PKJR",row["value"])
            self.assertEqual(bank.choices(year,"bm-pdp","Tidak wujud",""),[])
        self.assertEqual(bank.append_theme(1,native),native)
        self.assertEqual(bank.choices(1,"bm-units","",""),[])
        with patch.dict(os.environ,{bank.FLAG:"0"}):
            self.assertEqual(bank.append_theme(2,native),native)
            with self.assertRaises(ValueError):
                bank.word(2,1,{})
        self.assertEqual(len(bm2.HELD),17)
        self.assertEqual(len(bm3.HELD),28)
        self.assertEqual(len(bm3.APPROVED),137)

    def test_word_and_a4_pdf(self):
        with tempfile.TemporaryDirectory() as loc:
            root=Path(loc)
            for (y,n),row in bank.ROWS.items():
                data=bank.word(y,n,{"class":f"{y} Bestari","date":"2027-01-12","time":"08:00 - 09:00","students":"28"})
                d=Document(io.BytesIO(data))
                self.assertEqual([len(t.rows) for t in d.tables],[1,8,3,2])
                self.assertEqual(d.styles["Normal"].font.name,"Arial")
                self.assertIn(row["title"],d.tables[0].cell(0,0).text)
                self.assertIn(f"Tahun\t: {y}",d.tables[0].cell(0,0).text)
                self.assertIn("Maklumat Kelas",d.tables[0].cell(0,1).text)
                self.assertIn(f"{y} Bestari",d.tables[0].cell(0,1).text)
                self.assertEqual(d.sections[0].footer.paragraphs[0].text,"")
                (root/f"T{y}-{n}.docx").write_bytes(data)
            office=shutil.which("libreoffice") or shutil.which("soffice")
            subprocess.run([office,"-env:UserInstallation="+(root/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(root),*[str(p) for p in root.glob("*.docx")]],check=True,capture_output=True,timeout=120)
            pdfs=list(root.glob("*.pdf"))
            self.assertEqual(len(pdfs),30)
            for p in pdfs:
                with fitz.open(p) as d:
                    self.assertEqual(len(d),1)
                    self.assertAlmostEqual(d[0].rect.width,595.28,delta=2)
                    self.assertIn("Refleksi",d[0].get_text())


class PKJRDownloads(unittest.TestCase):
    def test_paid_and_exhausted_routes_are_isolated(self):
        from flask import Flask, jsonify
        from web import unified_rph_web as routes
        from web import rpt_word_master_remote as converter
        from test_bm_y3_release_http_20261207 import word_to_pdf
        app=Flask(__name__)
        app.register_blueprint(routes.create_blueprint())
        client=app.test_client()
        for y in (2,3,4,5,6):
            row=bank.ROWS[(y,1)]
            q={"subject":"BM","year":y,"unit":row["unit"],"lesson":f"bmpkjr-{y}-01"}
            with patch.object(routes,"_account",side_effect=lambda:(None,(jsonify({"code":"LOGIN_REQUIRED"}),401))):
                self.assertEqual(client.get("/api/web/rph/word",query_string=q).status_code,401)
            with patch.object(routes,"_account",return_value=({"free_remaining":0,"telegram_user_id":1111},None)):
                with patch.object(routes,"_has_paid_access",return_value=False):
                    self.assertEqual(client.get("/api/web/rph/word",query_string=q).status_code,403)
                with patch.object(routes,"_has_paid_access",return_value=True),patch.object(converter,"convert",side_effect=word_to_pdf):
                    a=client.get("/api/web/rph/availability",query_string=q)
                    self.assertEqual(a.status_code,200)
                    self.assertEqual(a.get_json()["generator"],bank.SOURCE)
                    for ext in ("word","pdf"):
                        r=client.get("/api/web/rph/"+ext,query_string=q)
                        self.assertEqual(r.status_code,200,r.get_data(as_text=True) if r.status_code!=200 else "")
                        self.assertIn("PKJR_01",r.headers["Content-Disposition"])
                        self.assertEqual(r.headers["X-RPH-Generator"],bank.SOURCE)
                    wrong=client.get("/api/web/rph/word",query_string=dict(q,unit="wrong"))
                    self.assertEqual(wrong.status_code,503)
                    self.assertEqual(wrong.get_json()["code"],"BM_PKJR_NOT_AVAILABLE")

if __name__=="__main__":
    unittest.main()
