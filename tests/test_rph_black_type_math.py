from io import BytesIO
import os
import unittest
import shutil
import subprocess
import tempfile
from pathlib import Path
import fitz
from unittest.mock import patch
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt,RGBColor
from web import universal_math_rph as math
from web import rph_black_type as house

class MathematicsType(unittest.TestCase):
    def test_typography_preserves_rph_and_teacher_fields(self):
        d=Document();d.add_paragraph("RANCANGAN PENGAJARAN HARIAN").runs[0].font.size=Pt(14)
        table=d.add_table(rows=1,cols=2)
        cell=table.cell(0,1)
        for i,label in enumerate(math.LABELS):
            p=cell.paragraphs[0] if i==0 else cell.add_paragraph()
            p.add_run(label);p.add_run("\t");p.add_run("")
        shade=OxmlElement("w:shd");shade.set(qn("w:fill"),"DFEBF3")
        cell._tc.get_or_add_tcPr().append(shade)
        r=table.cell(0,0).paragraphs[0].add_run("Tambah dengan mengumpul semula")
        r.font.color.rgb=RGBColor(23,68,95)
        file=BytesIO();d.save(file);raw=file.getvalue()
        teacher=dict(class_="4 Bestari",date="2027-01-18",time="07:30 - 08:30",students="28")
        teacher["class"]=teacher.pop("class_")
        with patch.dict(os.environ,{math.TYPE_FLAG:"0",house.FLAG:"1"}):
            baseline=Document(BytesIO(math.personalize(raw,teacher)))
        with patch.dict(os.environ,{math.TYPE_FLAG:"1",house.FLAG:"1"}):
            revised=Document(BytesIO(math.personalize(raw,teacher)))
        self.assertEqual(revised.element.xpath(".//w:t/text()"),baseline.element.xpath(".//w:t/text()"))
        self.assertIn("4 Bestari",revised.tables[0].cell(0,1).text)
        self.assertEqual(revised.element.xpath(".//w:shd")[0].get(qn("w:fill")),"DFEBF3")
        self.assertEqual({x.get(qn("w:val")) for x in revised.element.xpath(".//w:r[w:t]/w:rPr/w:color")},{"000000"})

class BmTahun2Type(unittest.TestCase):
    def test_ordinary_approved_bm2_preserves_text(self):
        from web import bm_y2_ordinary_release_20261206 as bm
        n=next(iter(sorted(bm.APPROVED)))
        teacher={"class":"","date":"","time":"","students":""}
        with patch.dict(os.environ,{"CIKGULAJU_RPH_BLACK_TYPE_BM2":"0",house.FLAG:"1"}):
            baseline=Document(BytesIO(bm.word(n,teacher)))
        with patch.dict(os.environ,{"CIKGULAJU_RPH_BLACK_TYPE_BM2":"1",house.FLAG:"1"}):
            revised=Document(BytesIO(bm.word(n,teacher)))
        self.assertEqual(revised.element.xpath(".//w:t/text()"),baseline.element.xpath(".//w:t/text()"))
        self.assertEqual([v.get(qn("w:fill")) for v in revised.element.xpath(".//w:shd")],
                         [v.get(qn("w:fill")) for v in baseline.element.xpath(".//w:shd")])
        self.assertEqual(set(revised.element.xpath(".//w:r[w:t[normalize-space(.)!='']]/w:rPr/w:color/@w:val")),{"000000"})

    def test_bm2_ordinary_word_master_as_pdf(self):
        from web import bm_y2_ordinary_release_20261206 as bm
        available=sorted(bm.APPROVED)
        teacher={"class":"2 Bestari","date":"2027-01-18","time":"07:30 - 08:30","students":"28"}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.dict(os.environ,{"CIKGULAJU_RPH_BLACK_TYPE_BM2":"1",house.FLAG:"1"}):
                files=[]
                for n in (available[0],available[len(available)//2],available[-1]):
                    f=p/f"RPH_{n}.docx"
                    f.write_bytes(bm.word(n,teacher))
                    files.append(str(f))
            subprocess.run([shutil.which("soffice"),"-env:UserInstallation="+(p/"profile").as_uri(),
                            "--headless","--convert-to","pdf","--outdir",tmp,*files],
                            timeout=80,check=True,capture_output=True)
            for word in files:
                with fitz.open(Path(word).with_suffix(".pdf")) as doc:
                    self.assertEqual(len(doc),1)
                    page=doc[0]
                    self.assertAlmostEqual(page.rect.width,595.3,delta=2)
                    self.assertAlmostEqual(page.rect.height,841.9,delta=2)
                    self.assertIn("2 Bestari",page.get_text())
                    colors={s["color"] for b in page.get_text("dict")["blocks"] for l in b.get("lines",[])
                            for s in l["spans"] if s["text"].strip()}
                    self.assertEqual(colors,{0})

class MathCompactLayout(unittest.TestCase):
    def test_spacing_is_tightened_only_in_known_table_shape(self):
        from docx.shared import Pt
        d=Document()
        for n in (1,9,4,2):
            table=d.add_table(rows=n,cols=2)
            p=table.cell(0,0).paragraphs[0]
            p.add_run("Standard Pembelajaran").font.size=Pt(9.5)
            p.paragraph_format.line_spacing=1.1
        original=[n.text for n in d.element.xpath(".//w:t")]
        math._compact_reviewed_math_tables(d)
        self.assertEqual([n.text for n in d.element.xpath(".//w:t")],original)
        self.assertEqual([int(n.get(qn("w:line"))) for n in d.element.xpath(".//w:spacing")],[240]*4)
        self.assertEqual([int(n.get(qn("w:val"))) for n in d.element.xpath(".//w:sz")],[19]*4)
