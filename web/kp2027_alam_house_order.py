"""Three-box Word master for already verified KP2027 Alam dan Manusia SK."""
from copy import deepcopy
from io import BytesIO
import os

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from web.kp2027_pilot_teacher_fields import TeacherFieldError, personalize_approved_rph
from web.rph_black_type import apply

_FIELDS = (
    "Kandungan Pembelajaran", "Standard Pembelajaran", "Objektif Pembelajaran",
    "Kriteria Kejayaan", "EMK / Nilai", "PAK21 / KBAT", "Bahan / BBM",
    "Set Induksi", "Aktiviti Utama", "Pengukuhan / PBD", "Penutup", "Pemulihan",
    "Pengayaan", "Refleksi (Auto / Manual)",
)
_HEAD = "ALAM DAN MANUSIA PEMBELAJARAN BERSEPADU"


def _label(row):
    return row.cells[0].text.strip().split("\n", 1)[0]


def _split(raw):
    d = Document(BytesIO(raw))
    shape = [len(t.rows) for t in d.tables]
    if shape not in ([15], [1, 14]):
        raise TeacherFieldError("Templat tiga kotak Alam tidak sepadan.")
    supplement = len(shape) == 2
    t = d.tables[-1]._tbl
    header = d.tables[0].rows[0]
    if (_label(header) != _HEAD or not header.cells[-1].text.startswith("Maklumat PdP")
            or tuple(_label(r) for r in d.tables[-1].rows) !=
            (_FIELDS if supplement else (_HEAD, *_FIELDS))):
        raise TeacherFieldError("Medan tiga kotak Alam tidak sepadan.")
    parts = ((0,7),(7,11),(11,14)) if supplement else ((0,1),(1,8),(8,12),(12,15))
    for i,(start,end) in enumerate(parts):
        if i or supplement:
            gap=d.add_paragraph()
            ff=gap.paragraph_format
            ff.space_before=ff.space_after=Pt(0)
            ff.line_spacing=Pt(3)
            t.addprevious(gap._p)
        box=deepcopy(t)
        for j,row in enumerate(list(box.findall(qn("w:tr")))):
            if not start<=j<end:
                box.remove(row)
        if i==0 and not supplement:
            grid=box.find(qn("w:tblGrid"))
            cols=grid.findall(qn("w:gridCol"))
            cells=box.findall(qn("w:tr"))[0].findall(qn("w:tc"))
            if len(cols)!=3 or len(cells)!=2:
                raise TeacherFieldError("Lajur maklumat Alam tidak sepadan.")
            tc=cells[0].find(qn("w:tcPr"))
            span=tc.find(qn("w:gridSpan"))
            if span is None or span.get(qn("w:val"))!="2":
                raise TeacherFieldError("Gabungan lajur maklumat Alam tidak sepadan.")
            cols[0].set(qn("w:w"),str(int(cols[0].get(qn("w:w")))+int(cols[1].get(qn("w:w")))))
            grid.remove(cols[1]);tc.remove(span)
        t.addprevious(box)
    t.getparent().remove(t)
    out=BytesIO();d.save(out)
    return out.getvalue()


def _align_teacher_header(d):
    from datetime import datetime
    from web.kp2027_pilot_teacher_fields import TeacherFieldError

    header=d.tables[0].rows[0]
    left,right=header.cells[0],header.cells[-1]
    l=list(left.paragraphs)
    r=list(right.paragraphs)
    if (len(l) != 4 or len(r) != 5 or l[0].text != _HEAD or l[1].text != "Tahun 1"
            or not l[2].text.startswith("Tajuk:") or not l[3].text.startswith("Kandungan:")
            or r[0].text != "Maklumat PdP"
            or any(not p.text.startswith(k+":") for p,k in zip(r[1:],("Kelas","Tarikh","Masa","Bil. Murid")))):
        raise TeacherFieldError("Kotak maklumat Alam tidak sepadan.")
    values=[p.text.split(":",1)[1].strip() for p in r[1:]]
    values=[v if v and set(v)!={"_"} else "" for v in values]
    day=""
    if values[1]:
        weekday=datetime.strptime(values[1],"%d/%m/%Y").weekday()
        day=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")[weekday]

    def set_text(p, text):
        runs=list(p.runs)
        run=next((x for x in runs if x.text.strip()),None)
        if run is None:
            run=runs[0] if runs else p.add_run()
        run.text=text
        for rr in runs:
            if rr._r is not run._r:
                rr.text=""

    def field(p, label, value, stop):
        fmt=p.paragraph_format
        fmt.tab_stops.clear_all()
        fmt.tab_stops.add_tab_stop(Pt(stop))
        fmt.left_indent=Pt(stop+7)
        fmt.first_line_indent=Pt(-stop-7)
        fmt.space_after=Pt(0)
        fmt.space_before=Pt(0)
        set_text(p,label+"\t:"+(" "+value if value else ""))

    for p,label,value in zip(l,("Subjek","Tahun","Tajuk","Kandungan"),
            ("Alam dan Manusia","1",l[2].text.split(":",1)[1].strip(),l[3].text.split(":",1)[1].strip()),strict=True):
        field(p,label,value,65)
    set_text(r[0],"Maklumat Kelas")
    r[2]._p.addnext(deepcopy(r[2]._p))
    for p,label,value in zip(right.paragraphs[1:],("Kelas","Tarikh","Hari","Masa","Bil. Murid"),
            (values[0],values[1],day,values[2],values[3]),strict=True):
        field(p,label,value,62)


def word_master(raw, fields):
    d=Document(BytesIO(personalize_approved_rph(_split(raw),"word",fields)))
    _align_teacher_header(d)
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields
    if parse_teacher_fields(fields)["_reflection_mode"] == "auto":
        rows=[row for t in d.tables for row in t.rows]
        names={row.cells[0].text.strip():row.cells[-1] for row in rows}
        if any(name not in names for name in ("Kriteria Kejayaan", "Pemulihan", "Refleksi")):
            raise TeacherFieldError("Medan refleksi Alam tidak sepadan.")
        criterion=" ".join(names["Kriteria Kejayaan"].text.split())
        support=" ".join(names["Pemulihan"].text.split())
        cell=names["Refleksi"]
        text=(criterion+"\nBilangan murid menguasai: \n"
              "Bilangan murid belum menguasai:     Susulan: "+support)
        p=cell.paragraphs[0]
        run=p.runs[0] if p.runs else p.add_run()
        run.text=text
        for other in p.runs[1:]:
            other.text=""
    for t in d.tables:
        for r in t.rows:
            for c in r.cells:
                for line in c.paragraphs:
                    fmt=line.paragraph_format
                    fmt.line_spacing=1
                    if fmt.space_after is not None and fmt.space_after.pt>1:
                        fmt.space_after=Pt(1)
    for line in d.paragraphs:
        if not line.text.strip():
            continue
        fmt=line.paragraph_format
        fmt.line_spacing=1
        if fmt.space_after is not None:fmt.space_after=Pt(0)
        if fmt.space_before is not None:fmt.space_before=Pt(0)
    for sec in d.sections:
        sec.top_margin=Pt(22)
        sec.bottom_margin=Pt(20)
    # Keep every line of the existing lesson. Small, bounded padding changes
    # avoid pushing the teacher reflection or source note onto page two.
    for table in d.tables[1:]:
        for edge in table._tbl.xpath(".//w:tcMar/w:top | .//w:tcMar/w:bottom"):
            if edge.get(qn("w:type"))=="dxa":
                edge.set(qn("w:w"),str(min(29,int(edge.get(qn("w:w"))))))
    apply(d)
    out=BytesIO();d.save(out)
    result_bytes=out.getvalue()
    if os.getenv("CIKGULAJU_RPH_TITLE_TABLE_KP2027_ALAM_SK")=="1":
        from web.rph_table_spacing import apply_rph_line_spacing, only_title_and_tables
        result_bytes=apply_rph_line_spacing(only_title_and_tables(result_bytes),
                                           line_spacing=1.10, max_body_v_padding_pt=1.45,
                                           page_vertical_margins_pt=(21, 20))
    return result_bytes


def render(raw_word, fmt, fields, *, converter=None):
    if fmt not in ("word","pdf"):
        raise ValueError("Format Alam tidak disokong.")
    word=word_master(raw_word,fields)
    if fmt=="word":
        return word
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter=convert
    output=converter(word,1,timeout=60)
    import fitz
    with fitz.open(stream=output,filetype="pdf") as d:
        if len(d)!=1:
            raise ValueError("PDF Alam bukan satu muka.")
        p=d[0]
        if abs(p.rect.width-595.28)>2 or abs(p.rect.height-841.89)>2:
            raise ValueError("Saiz PDF Alam bukan A4.")
        content=" ".join(p.get_text().split())
        if not all(k in content for k in ("Kriteria Kejayaan","Set Induksi","Refleksi")):
            raise ValueError("Medan PDF Alam tidak dapat disahkan.")
    return output
