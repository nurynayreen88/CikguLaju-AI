import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from docx import Document
import fitz
from tools import stage_upper_math_5p_drive as stage

def docbytes(d):
    f=io.BytesIO(); d.save(f); return f.getvalue()

class StageTest(unittest.TestCase):
    def fixture(self, mismatched=False):
        src=Document(); src.add_table(rows=1,cols=2)
        t=src.add_table(rows=2,cols=2)
        for row,label,value in zip(t.rows,("Standard Kandungan","Standard Pembelajaran"),("2.2 Perpuluhan","2.2.1 Tambah")):
            row.cells[0].text=label;row.cells[1].text=value
        source=docbytes(src)
        dst=Document();t=dst.add_table(rows=13,cols=2)
        for i,label,value in ((2,"Standard Kandungan","2.2 Perpuluhan"),(3,"Standard Pembelajaran","wrong" if mismatched else "2.2.1 Tambah")):
            t.cell(i,0).text=label;t.cell(i,1).text=value
        t.cell(12,1).text="Penerokaan Penerangan Pengembangan Penilaian"
        word=docbytes(dst)
        with fitz.open() as pdf:
            pdf.new_page(width=595.28,height=841.89); p=pdf.tobytes()
        row={"lesson_id":"SK27-MATH-Y4-L001","ready":False,"status":"QA_HOLD","single_a4":True,"source_word_sha256":stage.digest(source),"standard_kandungan":"2.2 Perpuluhan","standard_pembelajaran":"2.2.1 Tambah","word_path":"Word/Matematik_SK_T4_5P_001.docx","pdf_path":"PDF/Matematik_SK_T4_5P_001.pdf","word_sha256":stage.digest(word),"pdf_sha256":stage.digest(p)}
        b=io.BytesIO()
        with ZipFile(b,"w") as z:
            z.writestr("register.json",json.dumps([row]))
            z.writestr(row["word_path"],word);z.writestr(row["pdf_path"],p)
        raw=b.getvalue()
        spec={"year":4,"start":1,"end":1,"id":"driveFixture123","size":len(raw),"sha256":stage.digest(raw)}
        return spec,raw,source

    def test_default_off(self):
        with patch.dict(os.environ,{},clear=True), patch.object(stage,"PrivateStorage") as storage:
            self.assertEqual(stage.stage_only_when_approved(),0)
            storage.assert_not_called()

    def test_matching_pair_private_only(self):
        spec,raw,source=self.fixture()
        with tempfile.TemporaryDirectory() as td, patch.object(stage,"build_opener") as opener, patch.object(stage,"run") as run:
            opener.return_value.open.return_value=io.BytesIO(raw)
            storage=unittest.mock.Mock()
            storage.request.return_value=source
            def check(manifest,actual_storage):
                self.assertIs(actual_storage,storage)
                items=json.loads(manifest.read_text())["items"]
                self.assertEqual([x["key"] for x in items],["kssr/sk/4/matematik/SK27-MATH-Y4-L001/rph_5p/word","kssr/sk/4/matematik/SK27-MATH-Y4-L001/rph_5p/pdf"])
                self.assertTrue(all(x["approved"] is False for x in items))
                return 0
            run.side_effect=check
            self.assertEqual(stage.stage_batch(spec,storage,Path(td)),2)

    def test_wrong_sk_sp_never_stages(self):
        spec,raw,source=self.fixture(mismatched=True)
        with tempfile.TemporaryDirectory() as td, patch.object(stage,"build_opener") as opener, patch.object(stage,"run") as run:
            opener.return_value.open.return_value=io.BytesIO(raw)
            storage=unittest.mock.Mock();storage.request.return_value=source
            with self.assertRaisesRegex(ValueError,"SK/SP mismatch"):
                stage.stage_batch(spec,storage,Path(td))
            run.assert_not_called()

if __name__=="__main__":
    unittest.main()
