import unittest
from unittest.mock import patch
from io import BytesIO
import hashlib
from docx import Document
from web import universal_math_rph as m
from web.universal_material_catalog import activate, empty, set_visibility

def master():
    doc = Document()
    table = doc.add_table(rows=1, cols=2)
    cell = table.cell(0, 1)
    for i, label in enumerate(m.LABELS):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        p.add_run(label); p.add_run("\t"); p.add_run(" ")
        p.runs[-1].text = ""
    row = doc.add_table(rows=1, cols=2).rows[0]
    row.cells[0].text = "Refleksi"
    row.cells[1].text = "Auto"
    out = BytesIO(); doc.save(out); return out.getvalue()

class Store:
    def __init__(self, catalog): self.catalog = catalog
    def load(self): return self.catalog

class Storage:
    def __init__(self, raw): self.raw = raw
    def request(self, path, limit): return self.raw

class UniversalMathTests(unittest.TestCase):
    def setUp(self):
        self.raw = master()
        self.teacher = {"class":"2 QA","date":"2027-02-01","time":"08:00 - 09:00",
                        "students":"29","reflection":"Refleksi manual"}
        self.prefix = "kssr/sk/2/matematik/MT2-PDP-001/rph/"
        self.catalog, _ = activate(empty(), [
            {"key": self.prefix + fmt, "sha256": hashlib.sha256(self.raw).hexdigest(),
             "size":len(self.raw), "approved":True, "storage_verified":True}
            for fmt in ("word","pdf")], 0)
    def test_scope(self):
        self.assertTrue(m.eligible(2,"MATH","MT2-PDP-001","/internal/rph/v1/sequence"))
        self.assertFalse(m.eligible(2,"MATH_DPK3","MT2-PDP-001","/internal/rph/v1/sequence"))
        self.assertFalse(m.eligible(2,"MATH","MT2-PDP-112","/internal/rph/v1/sequence"))
        self.assertFalse(m.eligible(4,"MATH","SK27-MATH-Y4-L001","/internal/rph/v1/sequence"))
    def test_personalize_and_convert(self):
        with patch.dict("os.environ",{m.FLAG:"2"}):
            def converter(word,pages):
                self.assertEqual(pages,1)
                d=Document(BytesIO(word))
                self.assertIn("2 QA",d.tables[0].cell(0,1).text)
                self.assertIn("Refleksi manual",d.tables[-1].cell(0,1).text)
                return b"%PDF-verified"
            result=m.render(2,"MT2-PDP-001","pdf",self.teacher,authorize=lambda k:True,
                            storage=Storage(self.raw),store=Store(self.catalog),converter=converter)
            self.assertEqual(result.getvalue(),b"%PDF-verified")
    def test_off_and_denied(self):
        with patch.dict("os.environ",{m.FLAG:"2"}):
            off=set_visibility(self.catalog,self.prefix+"pdf",False,self.catalog["revision"])
            with self.assertRaises(m.MaterialUnavailable):
                m.render(2,"MT2-PDP-001","word",self.teacher,authorize=lambda k:True,
                         storage=Storage(self.raw),store=Store(off))
            with self.assertRaises(PermissionError):
                m.render(2,"MT2-PDP-001","word",self.teacher,authorize=lambda k:False,
                         storage=Storage(self.raw),store=Store(self.catalog))
    def test_house_header_is_exact_and_preserves_values_and_unknown_layouts(self):
        from docx.shared import Pt
        d = Document()
        l, r = d.add_table(rows=1, cols=2).rows[0].cells
        for c, labels, values, tab in (
            (l, ("Mata Pelajaran", "Tahun/Tingkatan", "Unit", "Tajuk"),
             ("Matematik SK", "Tahun 5", "Unit 1", "Nilai Nombor"), 102.5),
            (r, m.LABELS, ("5 Amanah", "", "", "8:00 - 9:00", "24"), 71.5),
        ):
            for i, (label, value) in enumerate(zip(labels, values)):
                p = c.paragraphs[0] if i == 0 else c.add_paragraph()
                p.add_run(label); p.add_run("\t"); p.add_run(value)
                p.paragraph_format.tab_stops.add_tab_stop(Pt(tab))
        from web.math_sk_house_header import align_reviewed_math_header
        self.assertTrue(align_reviewed_math_header(d, 5))
        self.assertEqual(r.paragraphs[0].text, "Kelas\t: 5 Amanah")
        self.assertEqual(r.paragraphs[1].text, "Tarikh\t:")
        self.assertEqual(l.paragraphs[-1].text, "Tajuk\t: Nilai Nombor")
        alien = Document(BytesIO(master()))
        before = alien._element.xml
        self.assertFalse(align_reviewed_math_header(alien, 5))
        self.assertEqual(alien._element.xml, before)

    def test_header_keeps_the_shorter_lower_primary_heading(self):
        from docx.shared import Pt
        from web.math_sk_house_header import align_reviewed_math_header
        for year in (2, 3):
            d = Document()
            l, r = d.add_table(rows=1, cols=2).rows[0].cells
            for c, labels, vals, stop in (
                (l, ("Mata Pelajaran", "Tahun/Tingkatan", "Tajuk"), ("Matematik", f"Tahun {year}", "Nilai nombor"), 102.5),
                (r, m.LABELS, ("2 Amanah", "", "", "", ""), 71.5),
            ):
                for i, (label, value) in enumerate(zip(labels, vals, strict=True)):
                    p = c.paragraphs[0] if i == 0 else c.add_paragraph()
                    p.add_run(label); p.add_run("\t"); p.add_run(value)
                    p.paragraph_format.tab_stops.add_tab_stop(Pt(stop))
            self.assertFalse(align_reviewed_math_header(d, 4))
            self.assertTrue(align_reviewed_math_header(d, year))
            self.assertEqual(r.paragraphs[-1].text, "Bilangan Murid\t:")
            self.assertEqual(l.paragraphs[-1].text, "Tajuk\t: Nilai nombor")

    def test_default_off(self):
        with patch.dict("os.environ",{m.FLAG:""}):
            with self.assertRaises(m.MaterialUnavailable):
                m.render(2,"MT2-PDP-001","word",self.teacher,authorize=lambda k:True,
                         storage=Storage(self.raw),store=Store(self.catalog))

    def test_reviewed_year_five_archive_uses_same_word_for_pdf_and_keeps_fallback(self):
        from docx.shared import Pt
        from zipfile import ZipFile
        from web import math_sk_upper_archive as upper

        raw = BytesIO()
        d = Document()
        l, r = d.add_table(rows=1, cols=2).rows[0].cells
        for c, labels, values, tab in (
            (l, ("Mata Pelajaran", "Tahun/Tingkatan", "Unit", "Tajuk"),
             ("Matematik SK", "Tahun 5", "Unit 1", "Nilai Nombor"), 102.5),
            (r, m.LABELS, ("", "", "", "", ""), 71.5),
        ):
            for i, (label, value) in enumerate(zip(labels, values, strict=True)):
                p = c.paragraphs[0] if i == 0 else c.add_paragraph()
                p.add_run(label); p.add_run("\t"); p.add_run(value)
                p.paragraph_format.tab_stops.add_tab_stop(Pt(tab))
        d.save(raw)
        zbuf = BytesIO()
        key = "SK27-MATH-Y5-L001"
        fallback = b"%PDF-fixture approved pair"
        with ZipFile(zbuf, "w") as z:
            z.writestr("Word/" + key + ".docx", raw.getvalue())
            z.writestr("PDF/" + key + ".pdf", fallback)
        teacher = {"class": "", "date": "", "time": "", "students": ""}
        with patch.object(upper, "archive_bytes", return_value=zbuf.getvalue()):
            word = upper.render(5, key, "word", teacher).getvalue()
            self.assertEqual(Document(BytesIO(word)).tables[0].cell(0, 1).paragraphs[0].text, "Kelas\t:")
            def converter(doc, pages):
                self.assertEqual(pages, 1)
                self.assertEqual(Document(BytesIO(doc)).tables[0].cell(0, 1).paragraphs[0].text, "Kelas\t:")
                return b"%PDF-converted"
            with patch("web.rpt_word_master_remote.convert", side_effect=converter):
                self.assertEqual(upper.render(5, key, "pdf", teacher).getvalue(), b"%PDF-converted")
            with patch("web.rpt_word_master_remote.convert", side_effect=ValueError("Unavailable")):
                self.assertEqual(upper.render(5, key, "pdf", teacher).getvalue(), fallback)

    def test_reviewed_year_three_archive_preserves_pdf_fallback(self):
        from docx.shared import Pt
        from zipfile import ZipFile
        from web import math_sk_archive as archive

        d = Document()
        left, right = d.add_table(rows=1, cols=2).rows[0].cells
        for cell, labels, values, stop in (
            (left, ("Mata Pelajaran", "Tahun/Tingkatan", "Tajuk"),
             ("Matematik", "Tahun 3", "Darab"), 102.5),
            (right, m.LABELS, ("", "", "", "", ""), 71.5),
        ):
            for i, (label, value) in enumerate(zip(labels, values, strict=True)):
                p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
                p.add_run(label); p.add_run("\t"); p.add_run(value)
                p.paragraph_format.tab_stops.add_tab_stop(Pt(stop))
        raw = BytesIO()
        d.save(raw)
        zbuf = BytesIO()
        key = "MT3-PDP-001"
        fallback = b"%PDF-approved-Year3"
        with ZipFile(zbuf, "w") as z:
            z.writestr("Word/Y3_001.docx", raw.getvalue())
            z.writestr("PDF/Y3_001.pdf", fallback)
        teacher = {"class": "3 Amanah", "date": "", "time": "", "students": ""}
        with patch.object(archive, "archive_bytes", return_value=zbuf.getvalue()):
            def convert(word, expected_pages):
                self.assertEqual(expected_pages, 1)
                header = Document(BytesIO(word)).tables[0].cell(0, 1).text
                self.assertIn("Kelas\t: 3 Amanah", header)
                self.assertIn("Tarikh\t:", header)
                return b"%PDF-converted"
            with patch("web.rpt_word_master_remote.convert", side_effect=convert):
                self.assertEqual(archive.render(key, "pdf", teacher).getvalue(), b"%PDF-converted")
            with patch("web.rpt_word_master_remote.convert", side_effect=ValueError("Unavailable")):
                self.assertEqual(archive.render(key, "pdf", {k:"" for k in teacher}).getvalue(), fallback)
