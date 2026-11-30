"""Regression for isolated Y5/Y6 adapter; no real account or debit."""
import json
import hashlib
import os
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch
import fitz
from docx import Document
from web import math_sk_5p_y56_private as bank
from web.math_sk_5p_release import is_released
from web.math_sk_5p_candidate_selection import select_candidate
from web.kp2027_pilot_teacher_fields import TeacherFieldError

class PrivateBankTest(unittest.TestCase):
    def test_all_candidate_identities_and_print_hashes(self):
        report_path=Path("qa_print_artifact/report.json")
        if os.getenv("CI_REQUIRE_MATH_Y56_PRINT_LOCK")=="1":
            self.assertTrue(report_path.is_file())
        expected={r["lesson_id"]:r for r in json.loads(report_path.read_text(encoding="utf-8"))} if report_path.is_file() else {}
        if expected: self.assertEqual(set(expected),bank.IDS)
        counts={}
        for lesson in sorted(bank.IDS):
            source,companion,item=bank.candidate(lesson)
            if expected:
                _,rendered,_=bank.revised_candidate(lesson)
                self.assertEqual(rendered["source_sha256"],expected[lesson]["source_sha256"],lesson)
                phase_hash=hashlib.sha256(json.dumps(rendered["phases"],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
                self.assertEqual(phase_hash,expected[lesson]["phase_sha256"],lesson)
                self.assertEqual(item["sp_codes"],expected[lesson]["sp_codes"],lesson)
            self.assertFalse(item["ready"])
            self.assertFalse(is_released(item["year"],lesson))
            counts[item["year"],item["duration_minutes"]]=counts.get((item["year"],item["duration_minutes"]),0)+1
        self.assertEqual(counts,{(5,30):42,(5,60):75,(6,30):42,(6,60):75})

    def test_pedagogy_overlay(self):
        edits=bank.pedagogy_overlay()
        self.assertEqual(len(edits),36)
        changed=set()
        for lesson in sorted(bank.IDS):
            source,base,item=bank.candidate(lesson)
            source2,revised,item2=bank.revised_candidate(lesson)
            alignment=bank.alignment_overlay().get(lesson)
            expected=dict(source,objective=bank.measurable_objectives()[lesson]["revised"])
            if alignment and alignment["field"]=="success_criteria":
                self.assertEqual(source["criteria"],alignment["original"])
                expected["criteria"]=alignment["proposed"]
            self.assertEqual(source2,expected)
            self.assertEqual(source2["objective"],bank.measurable_objectives()[lesson]["revised"])
            self.assertNotEqual(source["objective"],source2["objective"])
            self.assertEqual(item,item2)
            self.assertNotEqual(base["source_sha256"],revised["source_sha256"])
            for phase,original in base["phases"].items():
                edit=edits.get((lesson,phase))
                if edit:
                    self.assertTrue(original.endswith(edit["original"]))
                    self.assertTrue(revised["phases"][phase].endswith(edit["revised"]))
                    self.assertNotEqual(original,revised["phases"][phase])
                    changed.add(lesson)
                elif alignment and alignment["field"]==phase:
                    self.assertTrue(original.endswith(alignment["original"]))
                    self.assertTrue(revised["phases"][phase].endswith(alignment["proposed"]))
                    self.assertEqual(original.split(" minit) ",1)[0],revised["phases"][phase].split(" minit) ",1)[0])
                else:
                    self.assertEqual(original,revised["phases"][phase])
        self.assertEqual(len(changed),21)

    def test_alignment_overlay_six_word_pdf(self):
        edits=bank.alignment_overlay()
        self.assertEqual(len(edits),6)
        for lesson,edit in edits.items():
            source,companion,item=bank.revised_candidate(lesson)
            self.assertFalse(item["ready"])
            teacher={"teacher_class":"Amanah","reflection_mode":"manual","reflection":"Semak hasil murid."}
            word=Document(BytesIO(bank.render_private(lesson,"word",teacher)))
            texts=" ".join(c.text for t in word.tables for row in t.rows for c in row.cells)
            self.assertIn(edit["proposed"],texts)
            with fitz.open(stream=bank.render_private(lesson,"pdf",teacher),filetype="pdf") as doc:
                self.assertEqual(len(doc),1)
                import unicodedata
                norm=lambda x:" ".join(unicodedata.normalize("NFKC",x).split())
                self.assertIn(norm(edit["proposed"]),norm(doc[0].get_text()))
            self.assertFalse(is_released(item["year"],lesson))

    def test_reviewed_teacher_evidence(self):
        reviews=bank.evidence_overlay()
        self.assertEqual(len(reviews),6)
        for lesson,review in reviews.items():
            source,companion,item=bank.candidate(lesson)
            self.assertEqual(item["teacher_evidence"],review["reviewed_evidence"])
            self.assertFalse(item["ready"])
        self.assertIn("persepuluh",bank.candidate("SK27-MATH-Y5-L032")[2]["teacher_evidence"])
        self.assertIn("pulangan",bank.candidate("SK27-MATH-Y5-L049")[2]["teacher_evidence"])
        self.assertIn("melebihi 1",bank.candidate("SK27-MATH-Y6-L032")[2]["teacher_evidence"])
        self.assertIn("Premium:",bank.candidate("SK27-MATH-Y6-L053")[2]["teacher_evidence"])

    def test_private_personalization(self):
        for year in (5,6):
            for minutes in (30,60):
                lesson=next(x for x in sorted(bank.IDS) if x.startswith(f"SK27-MATH-Y{year}") and bank.candidate(x)[2]["duration_minutes"]==minutes)
                teacher={"teacher_class":f"{year} Amanah","teacher_date":"2027-02-01","teacher_start":"08:00","teacher_end":"08:30" if minutes==30 else "09:00","teacher_students":"30","reflection_mode":"manual","reflection":"Semak hasil individu."}
                word=Document(BytesIO(bank.render_private(lesson,"word",teacher)))
                self.assertEqual(len(word.tables),1)
                self.assertIn(f"{year} Amanah",word.tables[0].cell(1,0).text)
                self.assertEqual(word.tables[0].cell(20,1).text,"Semak hasil individu.")
                with fitz.open(stream=bank.render_private(lesson,"pdf",teacher),filetype="pdf") as doc:
                    self.assertEqual(len(doc),1)
                    text=doc[0].get_text()
                    for label in (f"{year} Amanah","Semak hasil individu.","DRAF QA DALAMAN","Penilaian"):
                        self.assertIn(label,text)

    def test_reject_invalid_and_no_public_selection(self):
        with self.assertRaises(ValueError): bank.candidate("SK27-MATH-Y4-L001")
        with self.assertRaises(ValueError): bank.candidate("SK27-MATH-Y5-L118")
        for year in (5,6):
            lesson=f"SK27-MATH-Y{year}-L001"
            with self.assertRaises(TeacherFieldError): bank.render_private(lesson,"word",{"teacher_students":"999"})
            with self.assertRaises(ValueError): select_candidate(year,"MATH","m"+"a"*24,lesson)
        with patch.object(bank,"ROOT",Path("/nonexistent")):
            with self.assertRaises(OSError): bank.checked("missing","0"*40)

if __name__=="__main__":
    unittest.main()
