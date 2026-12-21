from collections import Counter
from io import BytesIO
import unittest

import fitz
from docx import Document
from docx.oxml.ns import qn

from web.kp2027_bm_rpt_aligned import lesson, _docx
from web.kp2027_bm_legacy_house_order import render

def content(d):
    return (Counter(d.element.xpath(".//w:t/text()")),
            Counter(x.get(qn("w:fill")) for x in d.element.xpath(".//w:shd")))

class LegacyBMOrderTest(unittest.TestCase):
    def test_exact_lessons_and_shared_master(self):
        for g,i in (("A",1),("A",178),("B",175)):
            fields={"Kelas:":"1 Cemerlang","_reflection_mode":"manual",
                    "_reflection":"Bimbing murid dalam kumpulan kecil."}
            raw=_docx(lesson(g,i),fields)
            w=render(raw,"word",converter=lambda *a,**k: self.fail("Word called PDF converter"))
            doc=Document(BytesIO(w))
            self.assertEqual([len(t.rows) for t in doc.tables],[1,8,4,3])
            self.assertEqual(content(Document(BytesIO(raw))),content(doc))
            self.assertEqual(doc.tables[-1].rows[-1].cells[-1].text,fields["_reflection"])
            def converter(master,pages,timeout):
                self.assertEqual(Document(BytesIO(master)).element.xml,doc.element.xml)
                self.assertEqual(pages,1)
                with fitz.open() as f:
                    p=f.new_page(width=595.28,height=841.89)
                    p.insert_text((50,50),"Set Induksi Pengukuhan / PBD Refleksi")
                    return f.tobytes()
            self.assertTrue(render(raw,"pdf",converter=converter).startswith(b"%PDF-"))


    def test_theme_layout_is_opt_in_and_preserves_bank_asal_text(self):
        import os
        from unittest.mock import patch
        from web.kp2027_bm_legacy_house_order import THEME_STYLE_FLAG
        for n in (1, 40, 89, 178):
            for fields in ({}, {"Kelas:": "1 Cemerlang", "_reflection_mode": "manual",
                                "_reflection": "Bimbing murid dalam kumpulan kecil."}):
                word = _docx(lesson("A", n), fields)
                with patch.dict(os.environ, {THEME_STYLE_FLAG:"0"}):
                    before = Document(BytesIO(render(word, "word")))
                with patch.dict(os.environ, {THEME_STYLE_FLAG:"1",
                      "CIKGULAJU_RPH_LINE_SPACING_KP2027_BM_SK_LEGACY":"1"}):
                    after = Document(BytesIO(render(word, "word")))
                    self.assertEqual([len(t.rows) for t in after.tables], [1,8,3,2])
                    self.assertIn("Maklumat Kelas", after.tables[0].cell(0,1).text)
                    self.assertEqual(after.tables[-1].cell(1,1).text, before.tables[-1].cell(2,1).text)
                    self.assertEqual([p.paragraph_format.line_spacing.pt for p in after.paragraphs
                                      if not p.text.strip()], [5,5,5])
                    self.assertEqual(after.tables[1].cell(7,1).text, before.tables[2].cell(2,1).text)
                    all_text = " ".join(after.element.xpath(".//w:t/text()"))
                    for i in range(1, 8):
                        self.assertIn(before.tables[1].cell(i,1).text, all_text)
                    def converter(master, pages, timeout):
                        self.assertEqual(pages, 1)
                        self.assertEqual(Document(BytesIO(master)).element.xml, after.element.xml)
                        with fitz.open() as pdf:
                            pdf.new_page(width=595.28,height=841.89).insert_text(
                                (50,50),"Set Induksi Pentaksiran / PBD Refleksi")
                            return pdf.tobytes()
                    self.assertTrue(render(word, "pdf", converter=converter).startswith(b"%PDF-"))


    def test_source_pinned_activity_pilot_is_scoped_and_manual_wins(self):
        from web.kp2027_bm_rpt_aligned import approved_source, render as render_original
        from web.kp2027_bm_legacy_activity_pilot import apply, SPEC
        def table_fields(raw):
            return {r.cells[0].text: r.cells[1].text
                    for r in Document(BytesIO(raw)).tables[1].rows}
        for group, rows in approved_source().items():
            for key, row in rows.items():
                i=int(key)
                amended=apply(SPEC["bank"], SPEC["source_sha256"], group, i, row)
                self.assertEqual(amended is not row, i in (2, 3, 4))
                if i not in (2, 3, 4):
                    continue
                self.assertIs(apply("Bank Tema", SPEC["source_sha256"], group, i, row), row)
                self.assertIs(apply(SPEC["bank"], "not-the-source", group, i, row), row)
                tampered={**row, "title":"Berbeza"}
                self.assertIs(apply(SPEC["bank"], SPEC["source_sha256"], group, i, tampered), tampered)
                base=table_fields(render_original(group, i, "word", pilot=False))
                changed=table_fields(render_original(group, i, "word", pilot=True))
                self.assertEqual({k for k in base if base[k]!=changed[k]}, {"Aktiviti Utama","Refleksi"})
                self.assertEqual(changed["Aktiviti Utama"].count("\n1. "), 3)
                self.assertEqual(changed["Aktiviti Utama"].count("\n2. "), 3)
                reflection=changed["Refleksi"].splitlines()
                self.assertEqual(reflection[0], row["criteria"])
                self.assertEqual(reflection[1].strip(), "Bilangan murid menguasai:")
                self.assertEqual(reflection[2].strip(), "Bilangan murid belum menguasai:")
                manual="Catatan guru dikekalkan."
                manual_output=table_fields(render_original(group, i, "word",
                    {"reflection_mode":"manual", "reflection":manual}, pilot=True))
                self.assertEqual(manual_output["Refleksi"], manual)

if __name__=="__main__":
    unittest.main()
