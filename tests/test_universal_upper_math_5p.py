import io
import os
import unittest
from unittest.mock import Mock, patch
from docx import Document
from web import universal_upper_math_5p as upper
from web.universal_material_catalog import empty,activate,set_visibility
from tools import release_upper_math_5p_pilot as release
from hashlib import sha256

class UpperPilot(unittest.TestCase):
    def setUp(self):
        d=Document();t=d.add_table(rows=2,cols=3)
        for i,label in enumerate(("Kelas","Tarikh","Hari","Masa","Bilangan Murid")):
            p=t.cell(0,0).paragraphs[0] if i==0 else t.cell(0,0).add_paragraph()
            p.add_run(label+"\t");p.add_run("")
        t.cell(1,0).text="Refleksi";t.cell(1,1).text="Auto"
        f=io.BytesIO();d.save(f);self.word=f.getvalue()
        self.pdf=b"%PDF-test"
        self.lesson="SK27-MATH-Y4-L001"
        self.key=upper.prefix(4,self.lesson)
        self.catalog,_=activate(empty(),[{"key":self.key+fmt,"sha256":sha256(raw).hexdigest(),"size":len(raw),"approved":True,"storage_verified":True} for fmt,raw in (("word",self.word),("pdf",self.pdf))],0)
        self.store=Mock();self.store.load.return_value=self.catalog
        self.storage=Mock();self.storage.request.side_effect=lambda path,limit:self.word if "/word/" in path else self.pdf

    def test_default_off(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertFalse(upper.migrated(4,self.lesson))
            self.assertIsNone(release.release_only_when_approved())

    def test_scoped_and_pair_visibility(self):
        with patch.dict(os.environ,{upper.FLAG:"1"}):
            self.assertTrue(upper.available(4,self.lesson,self.store))
            self.assertFalse(upper.migrated(5,self.lesson))
            self.assertFalse(upper.migrated(4,"SK27-MATH-Y4-L007"))
            self.store.load.return_value=set_visibility(self.catalog,self.key+"pdf",False,self.catalog["revision"])
            self.assertFalse(upper.available(4,self.lesson,self.store))

    def test_word_and_pdf(self):
        with patch.dict(os.environ,{upper.FLAG:"1"}):
            auth=lambda key:key in (self.key+"word",self.key+"pdf")
            self.assertEqual(upper.render(4,self.lesson,"pdf",{},authorize=auth,store=self.store,storage=self.storage),self.pdf)
            teacher={"teacher_class":"4 QA","teacher_date":"2027-02-01","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"29","reflection_mode":"manual","reflection":"QA."}
            def convert(word,pages):
                self.assertEqual(pages,1)
                d=Document(io.BytesIO(word))
                self.assertIn("4 QA",d.tables[0].cell(0,0).text)
                self.assertEqual(d.tables[0].cell(1,1).text,"QA.")
                return self.pdf
            self.assertEqual(upper.render(4,self.lesson,"pdf",teacher,authorize=auth,store=self.store,storage=self.storage,converter=convert),self.pdf)
            with self.assertRaises(PermissionError):
                upper.render(4,self.lesson,"word",{},authorize=lambda k:False,store=self.store,storage=self.storage)

    def test_multi_batch_approval_is_explicit_and_exact(self):
        a,b=release.SPECS[:2]
        with patch.dict(os.environ,{release.FLAG:a["sha256"]+","+b["sha256"]}):
            self.assertEqual(release.approved_specs(),[a,b])
        for invalid in (a["sha256"]+","+a["sha256"],a["sha256"]+",invalid"):
            with patch.dict(os.environ,{release.FLAG:invalid}):
                self.assertEqual(release.approved_specs(),[])

    def test_new_identity_migrates_only_after_catalog_activation(self):
        lesson="SK27-MATH-Y4-L007"
        p=upper.prefix(4,lesson)
        with patch.dict(os.environ,{upper.FLAG:"1",upper.CATALOG_FLAG:"1"}):
            self.assertFalse(upper.migrated(4,lesson,self.store))
            cat,_=activate(self.catalog,[{"key":p+"word","sha256":sha256(self.word).hexdigest(),"size":len(self.word),"approved":True,"storage_verified":True}],self.catalog["revision"])
            self.store.load.return_value=cat
            self.assertTrue(upper.migrated(4,lesson,self.store))
            self.assertFalse(upper.available(4,lesson,self.store))
            self.assertFalse(upper.migrated(5,lesson,self.store))

if __name__=="__main__":
    unittest.main()
