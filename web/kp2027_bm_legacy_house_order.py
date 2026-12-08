"""Three-box layout for previously approved ordinary BM SK legacy Word masters."""
from copy import deepcopy
from io import BytesIO
import os
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from web.rph_black_type import apply

LABELS=('Kandungan / Tajuk','Standard Kandungan (SK)','Standard Pembelajaran (SP)',
        'Objektif Pembelajaran','Kriteria Kejayaan','EMK / Nilai','PAK21 / KBAT',
        'Bahan / BBM','Set Induksi','Aktiviti Utama','Pengukuhan / PBD','Penutup',
        'Pemulihan','Pengayaan','Refleksi')

def format_word(raw):
    d=Document(BytesIO(raw))
    if [len(t.rows) for t in d.tables]!=[1,15] or tuple(r.cells[0].text for r in d.tables[1].rows)!=LABELS:
        raise ValueError('Templat BM asal tidak sepadan')
    t=d.tables[1]._tbl
    for i,(start,end) in enumerate(((0,8),(8,12),(12,15))):
        if i:
            p=d.add_paragraph()
            p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.line_spacing=Pt(3)
            t.addprevious(p._p)
        q=deepcopy(t)
        for n,row in enumerate(list(q.findall(qn('w:tr')))):
            if not start<=n<end:q.remove(row)
        t.addprevious(q)
    t.getparent().remove(t)
    for table in d.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.line_spacing=1
                    if p.paragraph_format.space_after is not None and p.paragraph_format.space_after.pt>1:
                        p.paragraph_format.space_after=Pt(1)
    for sec in d.sections:
        sec.top_margin=Pt(27)
        sec.bottom_margin=Pt(25)
    apply(d)
    out=BytesIO()
    d.save(out)
    word = out.getvalue()
    if os.getenv('CIKGULAJU_RPH_LINE_SPACING_KP2027_BM_SK_LEGACY') == '1':
        from web.rph_table_spacing import apply_rph_line_spacing, only_title_and_tables
        word = apply_rph_line_spacing(only_title_and_tables(word))
    return word

def render(raw, fmt, converter=None):
    if fmt not in ("word", "pdf"):
        raise ValueError("Format RPH tidak sah")
    word = format_word(raw)
    if fmt == "word":
        return word
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter = convert
    pdf = converter(word, 1, timeout=60)
    import fitz
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        if len(doc) != 1:
            raise ValueError("PDF BM mesti satu muka")
        p = doc[0]
        if abs(p.rect.width-595.28)>2 or abs(p.rect.height-841.89)>2:
            raise ValueError("PDF BM mesti bersaiz A4")
        text = " ".join(p.get_text().split())
        if not all(key in text for key in ("Set Induksi", "Pengukuhan / PBD", "Refleksi")):
            raise ValueError("Kandungan PDF BM tidak dapat disahkan")
    return pdf
