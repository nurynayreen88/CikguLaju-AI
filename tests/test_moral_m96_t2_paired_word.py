"""Guarded local native-shape formatter fixture; no real user downloads."""
from io import BytesIO
import os
import re
import unittest
from unittest.mock import patch
from docx import Document

from web.moral_m96_reviewed_reflection import reformat
from web.moral_m96_t2_paired_word import FLAG
from web.moral_rpt_rph_source import load_plan
from tests.test_moral_m96_web_reflection import _fixture, _selection

MANUAL = "Catatan cikgu.\nBaris kedua." 
LABELS = ("Objektif Pembelajaran", "Pentaksiran", "Bahan Bantu Mengajar")
OLD_ACT = "Aktiviti 1 — Contoh asal\nLangkah asal.\nAktiviti 2 — Asal\nLangkah asal kedua."


def source(sel, break_label=None):
    plan = load_plan(sel["year"],sel["lesson"])
    doc = Document(_fixture(sel, reflection=(sel.get("teacher") or {}).get("reflection", "Catatan asal")))
    for key in LABELS:
        a,b = doc.tables[1].add_row().cells
        a.text, b.text = key, plan["fields"][key.upper()]
        if key == break_label:
            b.text = "Teks sengaja berbeza: jangan ubah mana-mana medan."
    t = doc.tables[2]
    for _ in range(3):
        t.add_row()
    for i,name in enumerate(("Fasa", "Set Induksi", "Aktiviti Utama", "Penutup")):
        t.cell(i,0).text = name
    t.cell(2,1).text = OLD_ACT
    out = BytesIO()
    doc.save(out)
    return out


def cell_map(doc):
    return {r.cells[0].text: r.cells[1].text for r in doc.tables[1].rows}


class TestPairedMoral(unittest.TestCase):
    def test_disabled_mismatch_and_non_cohort_remain_baseline(self):
        cases = [(4,None,"0"),(6,None,"0"),(4,"Pentaksiran","1"),(6,"Bahan Bantu Mengajar","1"),(7,None,"1")]
        for n, bad, flag in cases:
            s = _selection(2,n)
            a=source(s, bad)
            with self.subTest(n=n,bad=bad,flag=flag), patch.dict(os.environ,{FLAG:flag}):
                before,after=Document(a),Document(reformat(a,s))
                self.assertEqual(before.tables[1]._tbl.xml,after.tables[1]._tbl.xml)
                self.assertEqual(before.tables[2]._tbl.xml,after.tables[2]._tbl.xml)

    @patch.dict(os.environ,{FLAG:"1"})
    def test_exact_pair_and_manual_reflection(self):
        for n in (4,6):
            for teacher in ({},{"reflection_mode":"manual","reflection":MANUAL}):
                with self.subTest(n=n,teacher=bool(teacher)):
                    s={**_selection(2,n),"teacher":teacher}
                    before=source(s)
                    a,b=Document(before),Document(reformat(before,s))
                    old,new=cell_map(a),cell_map(b)
                    for label in (*LABELS,"Kriteria Kejayaan"):
                        self.assertNotEqual(old[label],new[label])
                    for label in ("Standard Kandungan", "Standard Pembelajaran"):
                        self.assertEqual(old[label],new[label])
                    body=b.tables[2].cell(2,1).text
                    self.assertEqual(re.findall(r"(?m)^([12])\. ",body),["1","2"]*3)
                    self.assertEqual(a.tables[2].rows[1]._tr.xml,b.tables[2].rows[1]._tr.xml)
                    ref=b.tables[3].cell(0,1).text
                    if teacher:
                        self.assertEqual(ref,MANUAL)
                    else:
                        self.assertIn(new["Kriteria Kejayaan"],ref)
                    self.assertEqual(len(b.tables[0].rows[0].cells),2)


if __name__ == "__main__":
    unittest.main()
