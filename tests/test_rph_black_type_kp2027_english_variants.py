from io import BytesIO
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from docx import Document
from docx.shared import Pt,RGBColor,Cm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import fitz
from web import kp2027_english_y1_v2_private as sk
from web import kp2027_english_sjk_y1_compact as sjk
from web import kp2027_english_sk_book_individual as revisions

def fixture():
    d=Document()
    d.sections[0].page_width=Cm(21);d.sections[0].page_height=Cm(29.7)
    r=d.add_paragraph('DAILY LESSON PLAN').runs[0];r.font.size=Pt(14);r.font.color.rgb=RGBColor(71,21,96)
    t=d.add_table(rows=1,cols=2)
    t.cell(0,0).text='Learning Standard';t.cell(0,1).text='Original book reference and text.'
    fill=OxmlElement('w:shd');fill.set(qn('w:fill'),'F2EAF6');t.cell(0,0)._tc.get_or_add_tcPr().append(fill)
    f=BytesIO();d.save(f)
    return f.getvalue()

def to_pdf(raw,pages,*,timeout):
    assert pages==1
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);(p/"test.docx").write_bytes(raw)
        subprocess.run(["soffice","-env:UserInstallation="+(p/"profile").as_uri(),"--headless",
                        "--convert-to","pdf","--outdir",tmp,str(p/"test.docx")],
                       check=True,timeout=timeout,capture_output=True)
        return (p/"test.pdf").read_bytes()

class EnglishVariantTypeTests(unittest.TestCase):
    def test_pdf_wrap_preserves_real_hyphen_and_words(self):
        self.assertTrue(sk.contains_pdf_field("avoid written-\nword clues", "avoid written-word clues"))
        self.assertTrue(sk.contains_pdf_field("avoid written-word\nclues", "avoid written-word clues"))
        self.assertFalse(sk.contains_pdf_field("avoid written-\nword clues", "avoid written clues"))
        self.assertFalse(sk.contains_pdf_field("avoid written-\nclues", "avoid written-word clues"))

    def test_identity_fills_and_formats(self):
        before=fixture(); archive=BytesIO()
        with ZipFile(archive,"w") as z:z.writestr("fixture.docx",before)
        config=dict(supabase_url="https://fixture.invalid",supabase_key="not-a-key")
        expected=["Original book reference and text."]
        for mod,key in ((sk,"BOOK"),(sjk,"SJK")):
            with self.subTest(key=key),patch.object(sk,"load_private",return_value=(archive.getvalue(),{1:{"sha256_word":sha256(before).hexdigest()}})),\
                 patch.object(revisions,"approved_revision",return_value=None),\
                 patch.object(sk,"verify_member",return_value=before),\
                 patch.object(sk,"personalize",return_value=(before,expected)),\
                 patch.object(sjk,"rph_word",return_value=(before,expected)),\
                 patch.object(sjk,"verify_rph",side_effect=lambda pdf,terms:pdf),\
                 patch.dict(os.environ,{"CIKGULAJU_RPH_BLACK_TYPE_ENABLED":"1",
                  "CIKGULAJU_RPH_BLACK_TYPE_KP2027_BI_"+key:"1"}):
                word,pdf=mod.render_pair(1,{},config,converter=to_pdf)
            d=Document(BytesIO(word));orig=Document(BytesIO(before))
            self.assertEqual(d.element.xpath(".//w:t/text()"),orig.element.xpath(".//w:t/text()"))
            self.assertEqual(d.element.xpath(".//w:shd/@w:fill"),["F2EAF6"])
            self.assertEqual(set(d.element.xpath(".//w:rPr/w:color/@w:val")),{"000000"})
            with fitz.open(stream=pdf,filetype="pdf") as p:
                self.assertEqual(len(p),1);self.assertIn(expected[0],p[0].get_text())
                self.assertEqual({s["color"] for b in p[0].get_text("dict")["blocks"] for l in b.get("lines",[]) for s in l["spans"] if s["text"].strip()},{0})


    def test_textbook_line_spacing_preserves_word_and_layout(self):
        d=Document(BytesIO(fixture()))
        for _ in range(3):
            p=d.add_paragraph(" ")
            p.paragraph_format.line_spacing=Pt(5)
            d.add_table(1,2).cell(0,1).text="Existing lesson text."
        sink=BytesIO()
        d.save(sink)
        raw=sink.getvalue()
        archive=BytesIO()
        with ZipFile(archive,"w") as z:
            z.writestr("fixture.docx",raw)
        expected=["Original book reference and text."]
        config={"supabase_url":"https://fixture.invalid","supabase_key":"not-a-key"}
        for mod, flag, black in (
            (sk,"CIKGULAJU_RPH_LINE_SPACING_KP2027_EN_SK_BOOK","CIKGULAJU_RPH_BLACK_TYPE_KP2027_BI_BOOK"),
            (sjk,"CIKGULAJU_RPH_LINE_SPACING_KP2027_EN_SJK_BOOK","CIKGULAJU_RPH_BLACK_TYPE_KP2027_BI_SJK"),
        ):
            docs=[]
            for enabled in ("0","1"):
                with self.subTest(flag=flag,enabled=enabled), patch.dict(os.environ,{flag:enabled,black:"1"}):
                    with patch.object(sk,"load_private",return_value=(archive.getvalue(),{1:{"sha256_word":sha256(raw).hexdigest()}})), patch.object(revisions,"approved_revision",return_value=None), patch.object(sk,"verify_member",return_value=raw), patch.object(sk,"personalize",return_value=(raw,expected)), patch.object(sjk,"rph_word",return_value=(raw,expected)), patch.object(sjk,"verify_rph",side_effect=lambda pdf,terms:pdf):
                        word,pdf=mod.render_pair(1,{},config,converter=to_pdf)
                    docs.append(Document(BytesIO(word)))
                    with fitz.open(stream=pdf,filetype="pdf") as result:
                        self.assertEqual(len(result),1)
                        self.assertIn(expected[0],result[0].get_text())
            before,after=docs
            self.assertEqual(before.element.xpath(".//w:t/text()"),after.element.xpath(".//w:t/text()"))
            self.assertEqual([p._p.xml for p in before.paragraphs],[p._p.xml for p in after.paragraphs])
            self.assertEqual([r.xml for r in before.element.iter(qn("w:rPr"))],
                             [r.xml for r in after.element.iter(qn("w:rPr"))])
            for t in after.tables:
                self.assertEqual(t.cell(0,1).paragraphs[0].paragraph_format.line_spacing,1.25)
