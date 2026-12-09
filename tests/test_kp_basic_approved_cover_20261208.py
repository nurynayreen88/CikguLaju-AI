from hashlib import sha256
from io import BytesIO
import os
from unittest import TestCase
from unittest.mock import patch
import fitz
from docx import Document
from flask import Flask
from web import rpt_2027_all_http as http
from web import rpt_kp_basic_approved_cover_20261208 as m

class TestKPBasicCover(TestCase):
    def test_seven_hash_matched_assets(self):
        app=Flask(__name__);app.testing=True
        app.register_blueprint(http.create_all_rpt_blueprint())
        c=app.test_client()
        fake={}
        identity={"school":"Sekolah Kebangsaan Ujian","teacher":"Guru Ujian"}
        with patch.dict(os.environ,{m.FLAG:"1"}),patch.object(http,"_account",side_effect=lambda:(fake,None)), \
             patch("web.rpt_school_cover.school_identity",return_value=identity), \
             patch("web_v1_telegram_auth_routes._config",return_value={"account_backend":"supabase"}):
            for key,(_,pins) in m.ENTRIES.items():
                with self.subTest(key=key):
                    subject="english" if key=="bahasa_inggeris_sk" else key
                    url=f"/api/rpt/2027/kp2027/tahun-1/gabungan/{subject}"
                    fake.clear()
                    self.assertEqual(c.get(url+".docx").status_code,403)
                    with patch.dict(os.environ,{m.FLAG:"0"}):
                        old=c.get(url+".pdf")
                    self.assertEqual(old.status_code,200)
                    self.assertEqual(sha256(old.data).hexdigest(),pins["pdf"])
                    revised=c.get(url+".pdf")
                    self.assertEqual(revised.status_code,200)
                    self.assertEqual(revised.headers["X-RPT-Output-SHA256"],sha256(revised.data).hexdigest())
                    self.assertEqual(revised.headers["X-RPT-Personalization-Applied"],"0")
                    self.assertEqual(revised.headers["X-RPT-QA-Status"],"SEMAKAN-PELAKSANAAN")
                    with fitz.open(stream=old.data,filetype="pdf") as a,fitz.open(stream=revised.data,filetype="pdf") as b:
                        front=" ".join(b[0].get_text().split())
                        self.assertIn("KURIKULUM PERSEKOLAHAN 2027 (KP2027)",front)
                        self.assertNotIn("Kumpulan",front);self.assertNotIn("CikguLaju",front)
                        self.assertEqual(len(a)+1,len(b))
                        self.assertIn("Catatan dan rujukan asal",b[-1].get_text())
                        self.assertEqual(a.get_toc(),b.get_toc())
                        for j in range(1,len(a)):
                            self.assertEqual(a[j].get_text(),b[j].get_text())
                            self.assertEqual(a[j].get_pixmap().digest,b[j].get_pixmap().digest)
                    fake.update({"rakan_pembangun":True,"telegram_user_id":52})
                    library=http.kp_ab if key in http.kp_ab.SUBJECTS else http.kp_new
                    origin,_,_=library.document(key,"docx")
                    doc=c.get(url+".docx")
                    self.assertEqual(doc.status_code,200)
                    self.assertEqual(doc.headers["X-RPT-Personalization-Applied"],"1")
                    x,y=Document(BytesIO(origin)),Document(BytesIO(doc.data))
                    self.assertEqual([t._tbl.xml for t in x.tables],[t._tbl.xml for t in y.tables])
                    self.assertTrue(any(p.text=="Catatan dan rujukan asal" for p in y.paragraphs))

    def test_textbook_pdf_route_and_editable_body(self):
        from io import BytesIO
        app=Flask(__name__);app.testing=True
        app.register_blueprint(http.create_all_rpt_blueprint())
        c=app.test_client()
        fake={"rakan_pembangun":True,"telegram_user_id":58}
        for key,(_,i,kind,marker,pages) in m.TEXTBOOK.items():
            with self.subTest(key=key):
                w=Document()
                sec=w.sections[0]
                from docx.shared import Pt
                sec.page_width=Pt(841.8898);sec.page_height=Pt(595.2756)
                for k in range(i):
                    value={0:"CIKGULAJU",2:marker}.get(k,"")
                    if kind=="break" and k==i-2:value="113 PdP · Berpandukan Buku Teks"
                    if kind=="break" and k==i-1:value="SEMAKAN PELAKSANAAN"
                    w.add_paragraph(value)
                if kind=="before":
                    w.add_paragraph("Isi PdP").paragraph_format.page_break_before=True
                else:w.add_page_break()
                tab=w.add_table(rows=1,cols=1);tab.cell(0,0).text="Teaching table remains unchanged"
                wb=BytesIO();w.save(wb)
                with fitz.open() as doc:
                    front=doc.new_page(width=841.89,height=595.28)
                    front.insert_htmlbox(fitz.Rect(45,35,700,65)," ".join(marker.split()))
                    if kind=="break":
                        front.insert_text((45,95),"113 PdP · Berpandukan Buku Teks")
                        front.insert_text((45,135),"SEMAKAN PELAKSANAAN")
                    for j in range(1,pages):
                        page=doc.new_page(width=841.89,height=595.28)
                        page.insert_text((45,45),f"Teaching page {j}")
                    pb=doc.tobytes()
                module={"english_v2":http.english_v2_rpt,"english_sjk":http.english_sjk,
                        "math_sjkc":http.math_sjkc,"pj_sjkc":http.pj_sjkc,
                        "alam_sjkc":http.alam_sjkc,"moral_sjkc":http.moral_sjkc}[key]
                fn="render" if key=="english_v2" else "render_rpt"
                flag=module.FLAG if key=="english_v2" else module.RPT_FLAG
                with patch.dict(os.environ,{m.TEXTBOOK_FLAG:"1",flag:"1"}), \
                    patch.object(http,"_account",return_value=(fake,None)), \
                    patch.object(module,fn,return_value=(wb.getvalue(),pb)), \
                    patch("web.rpt_school_cover.school_identity",return_value={"school":"Sekolah Ujian"}):
                    url=f"/api/rpt/2027/kp2027/tahun-1/gabungan/{key}"
                    response=c.get(url+".pdf");word=c.get(url+".docx")
                    self.assertEqual(response.status_code,200);self.assertEqual(word.status_code,200)
                    self.assertEqual(response.headers["X-RPT-Output-SHA256"],sha256(response.data).hexdigest())
                    with fitz.open(stream=response.data,filetype="pdf") as out,fitz.open(stream=pb,filetype="pdf") as ori:
                        self.assertIn("KURIKULUM PERSEKOLAHAN 2027 (KP2027)",out[0].get_text().replace("\xa0"," "))
                        self.assertIn("Sekolah Ujian",out[0].get_text())
                        self.assertEqual(len(out),len(ori)+(kind=="break"))
                        for j in range(1,len(ori)):
                            self.assertEqual(ori[j].get_pixmap().digest,out[j].get_pixmap().digest)
                    new=Document(BytesIO(word.data))
                    self.assertEqual([tab._tbl.xml],[s._tbl.xml for s in new.tables])

# Run the paired calendar/source invariance check in the existing cover QA job.
from tests.test_rpt_kp27_three_schedule import CombinedTidy
