"""Approved CikguLaju BM layout applied to the already verified PJ SK Word."""
from io import BytesIO
import os
import re

from docx import Document
from docx.shared import Cm, Pt
from web.kp2027_bm_premium_candidate_20261204 import COLOR, _gap, _p, _table, _xml
from web.kp2027_pilot_teacher_fields import parse_teacher_fields

ORDER_FLAG = "CIKGULAJU_RPH_BM_LAYOUT_KP2027_PJ_SK"
_RAW_LABELS = ("Maklumat PdP", "Kandungan Pembelajaran", "Standard Pembelajaran",
    "Objektif Pembelajaran", "Kriteria Kejayaan", "EMK / Nilai", "PAK21 / KBAT",
    "Bahan / BBM", "Set Induksi", "Aktiviti Utama", "Pengukuhan / PBD",
    "Penutup", "Pemulihan", "Pengayaan", "Refleksi (Auto / Manual)")
_CLASS_LABELS = ("Kelas:", "Tarikh:", "Masa:", "Bil. Murid:")

def _source(raw):
    src=Document(BytesIO(raw))
    if len(src.tables)!=1 or tuple(r.cells[0].text for r in src.tables[0].rows)!=_RAW_LABELS:
        raise ValueError("Templat sumber PJ tidak sepadan")
    fields={r.cells[0].text:[p.text for p in r.cells[1].paragraphs if p.text.strip()] for r in src.tables[0].rows}
    if any(not fields[key] for key in _RAW_LABELS[1:-1]):
        raise ValueError("Medan pengajaran PJ tidak lengkap")
    titles=[p.text[len("Tajuk: "):] for p in src.paragraphs if p.text.startswith("Tajuk: ")]
    refs=[p.text for p in src.paragraphs if p.text.startswith("Rujukan DK rasmi")]
    if len(titles)!=1 or len(refs)!=1 or not titles[0].strip():
        raise ValueError("Tajuk atau rujukan PJ tidak sepadan")
    return fields,titles[0],refs[0]

def _step(p,n):
    s=re.match(r"^(\d+)\.\s+(.+)$",p,flags=re.S)
    return f"{s[1]}.\t{s[2]}" if s else f"{n}.\t{p}"

def word_master(raw, data):
    cls=parse_teacher_fields(data)
    source,title,ref=_source(raw)
    out=Document(); sec=out.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.25)
    sec.top_margin=Cm(1.2);sec.bottom_margin=Cm(1.15)
    normal=out.styles["Normal"]
    normal.font.name="Arial";normal.font.size=Pt(9)
    normal.paragraph_format.space_after=Pt(0)
    p=out.add_paragraph();p.alignment=1
    p.paragraph_format.space_after=Pt(8)
    r=p.add_run("RANCANGAN PENGAJARAN HARIAN");r.bold=True;r.font.size=Pt(14)
    left,right=_table(out,1,(11.6,6.9)).rows[0].cells
    _xml(right._tc.get_or_add_tcPr(),"shd",{"fill":COLOR})
    for i,(label,value) in enumerate((("Subjek","Pendidikan Jasmani SK"),("Tahun","1"),("Tajuk",title))):
        p=_p(left,label,bold=True,size=11,before=0,after=1,line=1,first=i==0)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(75.1))
        r=p.add_run("\t: "+value);r.bold=False;r.font.size=Pt(11)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    for label in _CLASS_LABELS:
        _p(right,label+(" "+cls[label] if cls[label] else ""),before=0,after=1)
    _gap(out)
    info=_table(out,8,(4.65,13.85))
    rows=[(key,key) for key in _RAW_LABELS[1:7]]+[("BBM","Bahan / BBM"),("Pentaksiran / PBD","Pengukuhan / PBD")]
    for row,(label,key) in zip(info.rows,rows,strict=True):
        _p(row.cells[0],label,bold=True,first=True)
        _p(row.cells[1],"\n".join(source[key]),first=True)
    _gap(out)
    act=_table(out,3,(4.65,13.85))
    for row,label in zip(act.rows,("Set Induksi","Aktiviti Utama","Penutup"),strict=True):
        _p(row.cells[0],label,bold=True,first=True)
    active=0;step=0
    for i,text in enumerate(source["Aktiviti Utama"]):
        m=re.match(r"^Aktiviti\s+(\d+)\s*[:–-]\s*(.+)$",text)
        if m:
            active+=1;step=0
            if int(m[1])!=active:raise ValueError("Turutan aktiviti PJ tidak sepadan")
            _p(act.cell(1,1),f"Aktiviti {active} – {m[2]}",bold=True,before=4 if active>1 else 0,after=1,first=i==0)
        else:
            if active<1:raise ValueError("Tajuk aktiviti PJ tiada")
            step+=1
            _p(act.cell(1,1),_step(text,step),before=0,after=1,indent=True)
    if active!=3:raise ValueError("Bilangan aktiviti PJ tidak sepadan")
    for index,label in ((0,"Set Induksi"),(2,"Penutup")):
        for i,text in enumerate(source[label],1):
            _p(act.cell(index,1),_step(text,i),before=0,after=1,indent=True,first=i==1)
    _gap(out)
    follow=_table(out,2,(4.65,13.85))
    for i,label in enumerate(("Pemulihan / Pengayaan","Refleksi")):
        _p(follow.cell(i,0),label,bold=True,first=True)
    for i,key in enumerate(("Pemulihan","Pengayaan")):
        p=_p(follow.cell(0,1),key+": ",bold=True,before=0,after=1,first=i==0)
        p.add_run("\n".join(source[key]))
    if cls["_reflection_mode"]=="manual":
        reflection=cls["_reflection"]
    else:
        reflection="\n".join(source["Kriteria Kejayaan"]+[
            "Bilangan murid menguasai: ______",
            "Bilangan murid belum menguasai: ______",
            "Tindakan susulan: Bimbingan kumpulan kecil melalui contoh langkah demi langkah dan pentaksiran semula.",
        ])
    _p(follow.cell(1,1),reflection,first=True,before=2,after=2)
    p=out.add_paragraph(ref)
    p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(0)
    p.runs[0].font.size=Pt(8)
    out.core_properties.title=f"Pendidikan Jasmani SK Tahun 1 - {title}"
    out.core_properties.author="CikguLaju"
    result=BytesIO();out.save(result)
    result_bytes=result.getvalue()
    if os.getenv("CIKGULAJU_RPH_TITLE_TABLE_KP2027_PJ_SK")=="1":
        from web.rph_table_spacing import apply_rph_line_spacing, only_title_and_tables
        result_bytes=apply_rph_line_spacing(only_title_and_tables(result_bytes), line_spacing=1.2)
    return result_bytes

def render(raw,fmt,data,converter=None):
    if fmt not in ("word","pdf"):raise ValueError("Format RPH PJ tidak sah")
    word=word_master(raw,data)
    if fmt=="word":return word
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter=convert
    pdf=converter(word,1,timeout=60)
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=1:raise ValueError("PDF PJ bukan satu muka")
        p=d[0];s=" ".join(p.get_text().split())
        if abs(p.rect.width-595.28)>2 or abs(p.rect.height-841.89)>2 or not all(x in s for x in ("Pentaksiran / PBD","Refleksi","Maklumat Kelas")):
            raise ValueError("PDF PJ tidak sepadan")
    return pdf
