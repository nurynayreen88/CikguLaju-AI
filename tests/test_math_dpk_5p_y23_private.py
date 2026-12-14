"""DPK bank and native gate regression using pinned print report and fake API."""
import hashlib,json,os,unittest
from pathlib import Path
from io import BytesIO
from unittest.mock import patch
import fitz
from docx import Document
from web import math_dpk_5p_y23_private as bank
from web import math_dpk_5p_y23_private_selection as sel
from web import math_sk_5p_release as old
class TestDPK(unittest.TestCase):
    def test_inventory_and_print_lock(self):
        path=Path("qa_math_y23/report.json")
        self.assertTrue(path.exists())
        report={r["lesson_id"]:r for r in json.loads(path.read_text())}
        self.assertEqual(set(report),set(bank.inventory()))
        for lesson in bank.inventory():
            source,c,item=bank.candidate(lesson)
            self.assertEqual(c["source_sha256"],report[lesson]["source_sha256"])
            self.assertEqual(hashlib.sha256(json.dumps(c["phases"],ensure_ascii=False,sort_keys=True).encode()).hexdigest(),report[lesson]["phase_sha256"])
            self.assertFalse(item["ready"])
            self.assertFalse(old.is_released(item["year"],lesson))
    def test_measurable_objectives(self):
        self.assertEqual(set(bank.measurable_objectives()),set(bank.inventory()))
        for lesson,(draft,_) in bank.inventory().items():
            source,_,item=bank.candidate(lesson)
            self.assertEqual(source["objective"],bank.measurable_objectives()[lesson])
            self.assertNotEqual(source["objective"],draft["objective"])
            self.assertFalse(item["ready"])
    def test_clarified_pbd(self):
        overlay=bank.pbd_overlay()
        self.assertEqual(len(overlay),15)
        for lesson,(draft,source) in bank.inventory().items():
            _,c,item=bank.candidate(lesson)
            revision=overlay.get(lesson)
            expected_task=revision["revised_task"] if revision else draft["phases"]["evaluation"]
            expected_evidence=revision["revised_evidence"] if revision else draft["teacher_evidence"]
            edit=bank.pedagogy_overlay().get(lesson)
            self.assertEqual(item["teacher_evidence"],expected_evidence)
            for i,k in enumerate(bank.PHASE_KEYS):
                text=expected_task if k=="evaluation" else draft["phases"][k]
                if edit and edit["phase"]==k:
                    self.assertEqual(text,edit["original"])
                    text=edit["revised"]
                self.assertEqual(c["phases"][k],f"({draft['phase_minutes'][i]} minit) "+text)
            self.assertFalse(item["ready"])
    def test_eight_pedagogy_revisions(self):
        import unicodedata
        norm=lambda s:" ".join(unicodedata.normalize("NFKC",s).split())
        edits=bank.pedagogy_overlay()
        self.assertEqual(len(edits),8)
        for lesson,edit in edits.items():
            _,_,item=bank.candidate(lesson)
            self.assertFalse(item["ready"])
            teacher={"teacher_class":"Amanah","reflection_mode":"manual","reflection":"Semakan individu."}
            word=Document(BytesIO(bank.render_private(lesson,"word",teacher)))
            text=" ".join(c.text for t in word.tables for row in t.rows for c in row.cells)
            self.assertIn(edit["revised"],text)
            with fitz.open(stream=bank.render_private(lesson,"pdf",teacher),filetype="pdf") as doc:
                self.assertEqual(len(doc),1)
                self.assertIn(norm(edit["revised"]),norm(doc[0].get_text()))
    def test_native_gate(self):
        unit="d"+"a"*24
        for lesson in bank.inventory():
            _,_,item=bank.candidate(lesson)
            row={"available":True,"year":item["year"],"subject":"MATH","unit":"u"+unit[1:],"token":lesson,"topic":item["title"],"unit_title":item["unit_title"],"standards":[{"sk":a,"sp":b} for a,b in item["sk_sp_pairs"]]}
            with patch.object(sel.native,"_read",return_value=row),patch.object(sel.native,"verified_native_sequence_available",return_value=True):
                self.assertEqual(sel.select_private(item["year"],"MATH_DPK3",unit,lesson),item)
                with self.assertRaises(ValueError): sel.select_private(item["year"],"MATH",unit,lesson)
                with self.assertRaises(ValueError): sel.select_private(item["year"],"MATH_DPK3","m"+unit[1:],lesson)
            with patch.object(sel.native,"_read",return_value={**row,"available":False}):
                with self.assertRaises(ValueError): sel.select_private(item["year"],"MATH_DPK3",unit,lesson)
    def test_four_combinations(self):
        for y in (2,3):
            for minutes in (30,60):
                lesson=next(k for k,(r,s) in bank.inventory().items() if r["year"]==y and r["duration_minutes"]==minutes)
                for fmt in ("word","pdf"):
                    data=bank.render_private(lesson,fmt,{"teacher_class":"Amanah","teacher_students":"30","reflection_mode":"manual","reflection":"Semakan individu."})
                    if fmt=="word":
                        doc=Document(BytesIO(data))
                        text=" ".join([*(c.text for t in doc.tables for row in t.rows for c in row.cells),*(p.text for p in doc.paragraphs)])
                    else:
                        with fitz.open(stream=data,filetype="pdf") as doc:
                            self.assertEqual(len(doc),1)
                            text=doc[0].get_text()
                    for phrase in ("Amanah","Semakan individu.","DRAF QA DALAMAN"):
                        self.assertIn(phrase,text)
    def test_invalid(self):
        with self.assertRaises(ValueError): bank.candidate("SK27-MATH-Y2-L001")
        with self.assertRaises(ValueError): bank.candidate("SK27-DPK3-MATH-Y2-L118")
if __name__=="__main__": unittest.main()
