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
    def test_default_off(self):
        with patch.dict("os.environ",{m.FLAG:""}):
            with self.assertRaises(m.MaterialUnavailable):
                m.render(2,"MT2-PDP-001","word",self.teacher,authorize=lambda k:True,
                         storage=Storage(self.raw),store=Store(self.catalog))
