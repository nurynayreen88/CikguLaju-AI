import os
import unittest
from unittest.mock import patch
from flask import Flask
from web import kp2027_moral_sjkc_y1 as sjkc
from web import kp2027_moral_y1_rph_web as sk

class MoralSjkcDelivery(unittest.TestCase):
    def test_inventory_matches_textbook_sequence(self):
        rows=sjkc.inventory()
        self.assertEqual(list(rows),list(range(1,114)))
        self.assertEqual(len({r["learning_standard"]["code"] for r in rows.values()}),57)
        self.assertEqual(len(sjkc.public_items(rows)),113)
        self.assertNotEqual(sk.FLAG,sjkc.FLAG)
        self.assertNotEqual(sjkc.FLAG,sjkc.RPT_FLAG)

    def test_default_off_and_origin_gate(self):
        app=Flask(__name__)
        app.register_blueprint(sk.create_blueprint(sjkc=True))
        c=app.test_client()
        base="/api/kp2027/sjkc/tahun-1/pendidikan-moral-sjkc"
        with patch.dict(os.environ,{sjkc.FLAG:"0",sk.FLAG:"1"}):
            self.assertEqual(c.get(base+"/available").status_code,503)
            self.assertEqual(c.post(base+"/download",json={"lesson":1,"format":"word"}).status_code,503)
        with patch.dict(os.environ,{sjkc.FLAG:"1",sk.FLAG:"0"}):
            self.assertEqual(c.post(base+"/download",json={"lesson":1,"format":"word"}).status_code,403)
            with patch.object(sk,"_config",return_value=None):
                self.assertEqual(c.get(base+"/available").status_code,503)

    def test_module_import_without_docx(self):
        import subprocess
        import sys
        script = """
import sys
sys.modules["docx"]=None
from web import kp2027_moral_sjkc_y1 as edition
assert edition.LABEL=="Pendidikan Moral SJKC"
assert edition.FILENAME=="CIKGULAJU_KP2027_MORAL_SJKC_T1_RPT"
"""
        subprocess.run([sys.executable,"-c",script],check=True)

    def test_teacher_fields_word_first(self):
        from io import BytesIO
        from docx import Document
        row=sjkc.inventory()[18]
        out=BytesIO()
        sjkc.word_builder().rph_word(row,out,{"Kelas":"1 QA","Refleksi":"Refleksi ujian."})
        d=Document(BytesIO(out.getvalue()))
        all_text="\n".join(c.text for t in d.tables for r in t.rows for c in r.cells)
        for expected in ("Pendidikan Moral SJKC",row["textbook_task"],"1 QA","Refleksi ujian."):
            self.assertIn(expected,all_text)
        self.assertNotIn("V2",all_text)
        self.assertNotIn("V1",all_text)

if __name__=="__main__":
    unittest.main()
