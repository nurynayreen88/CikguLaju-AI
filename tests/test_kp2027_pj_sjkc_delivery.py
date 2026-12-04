import os
import unittest
from io import BytesIO
from unittest.mock import patch
from flask import Flask
from web import kp2027_pj_sjkc_y1 as pj
from web import kp2027_moral_y1_rph_web as delivery

class PjSjkcDelivery(unittest.TestCase):
    def test_inventory(self):
        rows=pj.inventory()
        self.assertEqual(list(rows),list(range(1,65)))
        self.assertEqual(len({s["code"] for r in rows.values() for s in r["standards"]}),167)
        self.assertEqual(len(pj.public_items(rows)),64)

    def test_private_gate(self):
        app=Flask(__name__)
        app.register_blueprint(delivery.create_blueprint(pj_sjkc=True))
        c=app.test_client()
        base="/api/kp2027/sjkc/tahun-1/pendidikan-jasmani-sjkc"
        with patch.dict(os.environ,{pj.FLAG:"0"}):
            self.assertEqual(c.get(base+"/available").status_code,503)
        with patch.dict(os.environ,{pj.FLAG:"1"}):
            self.assertEqual(c.post(base+"/download",json={"lesson":1,"format":"word"}).status_code,403)
            with patch.object(delivery,"_config",return_value=None):
                self.assertEqual(c.get(base+"/available").status_code,503)

    def test_personalized_word(self):
        from docx import Document
        row=pj.inventory()[51]
        out=BytesIO()
        pj.word_builder().rph_word(row,out,{"Kelas":"1 QA","Refleksi":"Refleksi ujian."})
        d=Document(BytesIO(out.getvalue()))
        text="\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
        for v in (pj.LABEL,"1 QA","Refleksi ujian.","P3.1.6","Aktiviti 3:"):
            self.assertIn(v,text)
        self.assertNotIn("Kumpulan A",text)

    def test_metadata_import_without_docx(self):
        import subprocess,sys
        subprocess.run([sys.executable,"-c",'import sys; sys.modules["docx"]=None; from web import kp2027_pj_sjkc_y1 as p; assert p.LABEL=="Pendidikan Jasmani SJKC"'],check=True)

if __name__=="__main__":
    unittest.main()
