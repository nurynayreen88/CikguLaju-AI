from io import BytesIO

import unittest
from docx import Document
from docx.shared import Twips

from web.moral_m96_reviewed_reflection import applicable, parts, reformat
from web.moral_rpt_rph_source import VARIANT, load_plan

def _selection(year=2, lesson=1):
    plan = load_plan(year, lesson)
    return dict(subject="MORAL", source="existing-standalone-rph",
                source_variant=VARIANT, selection=f"m96-{year}-{lesson:03d}",
                unit=plan["unit"], year=year, lesson=lesson)

def _fixture(selected, criterion=None, reflection="Catatan awal"):
    doc = Document()
    header = doc.add_table(rows=1, cols=2).rows[0].cells
    for cell, group in zip(header, [
        (("Mata Pelajaran", "Pendidikan Moral"),
         ("Tahun/Tingkatan", f"Tahun {selected['year']}"), ("Tajuk", "Contoh")),
        (("Kelas", "2 Cemerlang"), ("Tarikh", ""), ("Hari", ""),
         ("Masa", "10:00 - 11:00"), ("Bilangan Murid", "")),
    ]):
        for n,(key, value) in enumerate(group):
            p = cell.add_paragraph() if n else cell.paragraphs[0]
            p.paragraph_format.tab_stops.add_tab_stop(Twips(1400))
            for run in (key, "\t", value):
                p.add_run(run)
    fields = load_plan(selected["year"], selected["lesson"])["fields"]
    core = doc.add_table(rows=0, cols=2)
    for key in ("STANDARD KANDUNGAN", "STANDARD PEMBELAJARAN", "KRITERIA KEJAYAAN"):
        a,b = core.add_row().cells
        a.text, b.text = key.title(), fields[key] if key != "KRITERIA KEJAYAAN" or criterion is None else criterion
    doc.add_table(rows=1, cols=3).cell(0,1).text = "Aktiviti sumber tidak berubah."
    tail = doc.add_table(rows=1, cols=2).rows[0].cells
    tail[0].text, tail[1].text = "Refleksi", reflection
    out = BytesIO()
    doc.save(out)
    return out

def _check_moral_all_480_have_source_criterion_without_prefilled_counts():
    for year in range(2,7):
        for lesson in range(1,97):
            selection = _selection(year,lesson)
            plan = load_plan(year, lesson)
            assert applicable(selection)
            a,b,c = parts(plan)
            assert plan["fields"]["KRITERIA KEJAYAAN"].strip().rstrip(".") in a
            assert a.startswith("[  ] ") and b.startswith("[  ] ") and c.startswith("Susulan: ")

def _check_only_header_and_auto_reflection_change(teacher):
    selection = dict(_selection(),teacher=teacher)
    source = _fixture(selection, reflection=teacher.get("reflection",""))
    a,b = [Document(x) for x in (source,reformat(source,selection))]
    assert a.tables[1]._tbl.xml == b.tables[1]._tbl.xml
    assert a.tables[2]._tbl.xml == b.tables[2]._tbl.xml
    assert b.tables[0].cell(0,1).text.splitlines() == [
        "Kelas\t: 2 Cemerlang","Tarikh\t:","Hari\t:","Masa\t: 10:00 - 11:00","Bilangan Murid\t:"]
    if teacher:
        assert a.tables[3]._tbl.xml == b.tables[3]._tbl.xml
    else:
        assert b.tables[3].cell(0,1).text == "\n".join(parts(load_plan(2,1)))

def _check_legacy_or_mismatched_source_is_not_rewritten(case):
    selection = _selection()
    source = _fixture(selection)
    for key,value in (("source_variant",None),("source","zip"),("subject","BM"),("selection","m96-2-002")):
        assert reformat(source,dict(selection,**{key:value})) is source
    with case.assertRaises(ValueError):
        reformat(_fixture(selection,criterion="Bukan kriteria PdP ini"),selection)
    with case.assertRaises(ValueError):
        reformat(source,dict(selection,unit="Tajuk lain"))


class MoralWebReflection(unittest.TestCase):
    def test_480_source_criteria(self):
        _check_moral_all_480_have_source_criterion_without_prefilled_counts()

    def test_word_scope_and_manual(self):
        for teacher in ({}, {"reflection":"Catatan asal.\nBaris dua."}, {"reflection_mode":"manual"}):
            with self.subTest(teacher=teacher):
                _check_only_header_and_auto_reflection_change(teacher)

    def test_scope_rejection(self):
        _check_legacy_or_mismatched_source_is_not_rewritten(self)

if __name__ == "__main__":
    unittest.main()
