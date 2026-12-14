from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

import fitz
from docx import Document
from docx.shared import Twips
from lxml.etree import tostring

from web import ppki_kp2027_reference_v1 as bm, kssr_rbt_t4_reviewed as music

def save(d):
    f=BytesIO()
    d.save(f)
    return f.getvalue()

def bm_template():
    d=Document()
    t=d.add_table(rows=1,cols=2)
    for c,lines in zip(t.rows[0].cells,[
        ["Bahasa Melayu (Pendidikan Khas) | Tahun 1","Sebut vokal a dan i","30 minit | SK dan SJK"],
        ["Maklumat Kelas","Kelas: ______  Tarikh: ______  Hari: ______","Masa: ______   Bil. murid: ______"],
    ],strict=True):
        c.paragraphs[0].add_run(lines[0])
        for s in lines[1:]:
            c.add_paragraph().add_run(s)
    d.add_paragraph("Isi PdP tidak berubah.")
    return save(d)

def body(raw):
    d=Document(BytesIO(raw))
    table=d.tables[0]._tbl
    table.getparent().remove(table)
    return tostring(d._element)

class ClassLayoutTests(TestCase):
    def test_current_bm_template_empty_and_filled(self):
        raw=bm_template()
        for teacher, want in (
            ({},("","","","","")),
            ({"Kelas:":"Kelas Cemerlang 6","Tarikh:":"14/12/2026","Masa:":"09:30 – 10:30 pagi","Bil. Murid:":"29"},
             ("Kelas Cemerlang 6","14/12/2026","Isnin","09:30 – 10:30 pagi","29")),
        ):
            with self.subTest(teacher=teacher):
                fields=dict(bm.validated_fields({"lesson":3,"format":"docx"}),**teacher)
                val,_=bm.fill_compact_word(raw,fields)
                assert body(raw)==body(val)
                boxes=Document(BytesIO(val)).tables[0].rows[0].cells
                self.assertEqual(boxes[0].paragraphs[0].text,"Maklumat Subjek")
                self.assertEqual(boxes[1].paragraphs[0].text,"Maklumat Kelas")
                self.assertEqual(tuple(p.text.split("\t:")[1].strip() for p in boxes[1].paragraphs[1:]),want)
                self.assertEqual([p.paragraph_format.tab_stops[0].position.pt for p in boxes[1].paragraphs[1:]],[65]*5)
                self.assertNotIn("_",boxes[1].text)

    def test_blank_pdf_uses_word_and_one_page_cache(self):
        raw=bm_template()
        fields=bm.validated_fields({"lesson":3,"format":"pdf"})
        with fitz.open() as f:
            f.new_page(width=595.28,height=841.89)
            pdf=f.tobytes()
        bm._cached_bm_blank_pdf.cache_clear()
        self.addCleanup(bm._cached_bm_blank_pdf.cache_clear)
        with patch.object(bm,"_compact_word_pdf",return_value=pdf) as convert:
            self.assertEqual(bm.customize("bahasa-melayu",raw,fields,"pdf"),pdf)
            self.assertEqual(bm.customize("bahasa-melayu",raw,fields,"pdf"),pdf)
            self.assertIn("Kelas\t:",Document(BytesIO(convert.call_args.args[0])).tables[0].cell(0,1).text)
            convert.assert_called_once()

    def test_music_widens_only_header_and_keeps_body_columns(self):
        d=Document()
        t=d.add_table(rows=9,cols=3)
        for g,w in zip(t._tbl.tblGrid.gridCol_lst,[2268,5159,3005],strict=True):
            g.w=Twips(w)
        t.cell(0,0).merge(t.cell(0,1)).width=Twips(7427)
        t.cell(0,2).width=Twips(3005)
        for n in range(1,9):
            t.cell(n,0).width=Twips(2268)
            t.cell(n,1).merge(t.cell(n,2)).width=Twips(8164)
            t.cell(n,1).text=f"Isi {n}"
        fixtures=[[c.width.twips for c in row.tc_lst] for row in t._tbl.tr_lst[1:]]
        music._music_class_width(t)
        self.assertEqual([c.width.twips for c in t._tbl.tr_lst[0].tc_lst],[6127,4305])
        self.assertEqual([[c.width.twips for c in row.tc_lst] for row in t._tbl.tr_lst[1:]],fixtures)
        self.assertEqual([row.cells[-1].text for row in t.rows[1:]],[f"Isi {n}" for n in range(1,9)])
