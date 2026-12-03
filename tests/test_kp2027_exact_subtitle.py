"""Only the owner-approved standalone subtitle may disappear."""
from io import BytesIO
import fitz
from docx import Document
from docx.shared import Pt
from web.kp2027_pilot_teacher_fields import (
    remove_kp2027_word_subtitle, mark_kp2027_pdf_subtitle,
)

def test_word_preserves_header_runs_table_footer_and_content():
    d = Document()
    title = d.add_paragraph()
    title.add_run("RANCANGAN PENGAJARAN HARIAN").bold = True
    subtitle = d.add_paragraph()
    subtitle.add_run("KP2027 • ").font.size = Pt(9)
    subtitle.add_run("TAHUN 1 • PdP 001").font.size = Pt(9)
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).paragraphs[0].add_run("MATEMATIK").bold = True
    t.cell(0, 0).add_paragraph("Tahun 1").runs[0].bold = False
    t.cell(0, 1).paragraphs[0].add_run("Maklumat PdP").bold = True
    d.add_paragraph("Rujukan DK KP2027: halaman 34.")
    footer = d.sections[0].footer.paragraphs[0]
    footer.add_run("CIKGULAJU • KP2027 TAHUN 1 • Rujukan").bold = True
    original_table = t._tbl.xml
    original_title = title._p.xml
    original_footer = footer._p.xml
    remove_kp2027_word_subtitle(d)
    assert subtitle.text == ""
    assert len(subtitle.runs) == 2
    assert all(run.font.size == Pt(9) for run in subtitle.runs)
    assert t._tbl.xml == original_table
    assert title._p.xml == original_title
    assert footer._p.xml == original_footer
    assert d.paragraphs[-1].text == "Rujukan DK KP2027: halaman 34."

def test_pdf_preserves_every_other_span_and_graphic():
    d = fitz.open()
    page = d.new_page(width=595.28, height=841.89)
    page.insert_text((165, 44), "RANCANGAN PENGAJARAN HARIAN", fontname="tibo", fontsize=14)
    page.insert_text((220, 66), "KP2027 · TAHUN 1 · PdP 001", fontname="tiro", fontsize=9)
    page.draw_rect(fitz.Rect(36, 80, 560, 150), color=(.6,.6,.6), fill=(.9,.95,.98))
    page.insert_text((44, 100), "MATEMATIK", fontname="tibo")
    page.insert_text((44, 115), "Tahun 1", fontname="tiro")
    page.insert_text((390, 100), "Maklumat PdP", fontname="tibo")
    page.insert_text((40, 790), "Rujukan DK KP2027: halaman 34.", fontname="tiro")
    def other_spans():
        return [(s["text"], s["font"], s["flags"], s["bbox"])
                for b in page.get_text("dict")["blocks"]
                for l in b.get("lines", ())
                for s in l["spans"] if "TAHUN 1" not in s["text"]]
    before = other_spans()
    clip = fitz.Rect(0, 80, page.rect.width, page.rect.height)
    pixels = page.get_pixmap(clip=clip).samples
    mark_kp2027_pdf_subtitle(page)
    page.apply_redactions(images=0, graphics=0, text=0)
    assert "PdP 001" not in page.get_text()
    assert other_spans() == before
    assert page.get_pixmap(clip=clip).samples == pixels
    assert "Rujukan DK KP2027" in page.get_text()
    d.close()

def test_noop_when_no_subtitle():
    d = Document()
    p = d.add_paragraph("RANCANGAN PENGAJARAN HARIAN")
    original = p._p.xml
    remove_kp2027_word_subtitle(d)
    assert p._p.xml == original
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((40, 60), "CIKGULAJU KP2027 TAHUN 1")
    mark_kp2027_pdf_subtitle(page)
    assert not list(page.annots() or [])
    pdf.close()
