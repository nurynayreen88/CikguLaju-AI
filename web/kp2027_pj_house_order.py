"""Ordinary PJ KP2027: split the stock personalized Word before PDF export."""
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from web.rph_black_type import apply

labels=("Maklumat PdP","Kandungan Pembelajaran","Standard Pembelajaran","Objektif Pembelajaran",
        "Kriteria Kejayaan","EMK / Nilai","PAK21 / KBAT","Bahan / BBM","Set Induksi",
        "Aktiviti Utama","Pengukuhan / PBD","Penutup","Pemulihan","Pengayaan","Refleksi")

def word_master(personalized):
    d=Document(BytesIO(personalized))
    if len(d.tables)!=1 or tuple(r.cells[0].text.splitlines()[0].strip() for r in d.tables[0].rows)!=labels:
        raise ValueError("Unexpected approved PJ layout")
    t=d.tables[0]._tbl
    for i,(start,end) in enumerate(((0,8),(8,12),(12,15))):
      if i:
        gap=d.add_paragraph()
        gap.paragraph_format.space_before=gap.paragraph_format.space_after=Pt(0)
        gap.paragraph_format.line_spacing=Pt(3)
        t.addprevious(gap._p)
      q=deepcopy(t)
      for j,row in enumerate(list(q.findall(qn("w:tr")))):
        if not start<=j<end:q.remove(row)
      t.addprevious(q)
    t.getparent().remove(t)
    for t in d.tables:
      for r in t.rows:
       for c in r.cells:
        for p in c.paragraphs:
         p.paragraph_format.line_spacing=1
         if p.paragraph_format.space_after is not None and p.paragraph_format.space_after.pt>1:p.paragraph_format.space_after=Pt(1)
    for p in d.paragraphs:
      if p.text.strip():
       p.paragraph_format.line_spacing=1
       p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(0)
    for sec in d.sections:sec.top_margin=Pt(27);sec.bottom_margin=Pt(24)
    apply(d)
    saved=BytesIO();d.save(saved)
    return saved.getvalue()

def format_bytes(personalized,fmt,converter=None):
    if fmt not in ("word","pdf"):
        raise ValueError("Unsupported PJ format")
    w=word_master(personalized)
    if fmt=="word":
        return w
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter=convert
    pdf=converter(w,1,timeout=60)
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=1:
            raise ValueError("PJ PDF is not one page")
        p=d[0];t=" ".join(p.get_text().split())
        if abs(p.rect.width-595.28)>2 or abs(p.rect.height-841.89)>2 or not all(k in t for k in ("Pengukuhan / PBD","Refleksi")):
            raise ValueError("Cannot verify PJ PDF")
    return pdf
