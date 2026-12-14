"""Three-section Word master for the seven source-checked ordinary Science RPH."""
from copy import deepcopy
from io import BytesIO
import re
from docx import Document
from docx.shared import Cm,Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from dataclasses import dataclass
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
@dataclass(frozen=True)
class Palette:
    title: str
    header: str
    label: str
    border: str

def _element(tag, **attrs):
    e = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        e.set(qn("w:" + key), str(value))
    return e

TITLE="RANCANGAN PENGAJARAN HARIAN"
FIELDS=("topic","sk","sp","objective","criteria","emk","pak21","bbm","assessment",
        "induction","activities","closure","remedial_enrichment","reflection")
LABELS=("Bidang / Tajuk","Standard Kandungan","Standard Pembelajaran","Objektif","Kriteria Kejayaan",
        "EMK / Nilai","PAK21 / KBAT","BBM","Pentaksiran / PBD","Set Induksi","Aktiviti Utama",
        "Penutup","Pemulihan / Pengayaan","Refleksi")
def activity_lines(v):
    return [(x,bool(re.fullmatch(r"Aktiviti\s+\d+\s*[:\-–—]\s*.+",x,re.I))) for x in v.splitlines()]
def render_word(record, fields, profile):
    palette = Palette("E4F1E5", "E4F1E5", "E4F1E5", "9AB2B7")
    doc=Document();sec=doc.sections[0]
    sec.page_width,sec.page_height=Cm(21),Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.5);sec.top_margin=sec.bottom_margin=Cm(1.25)
    style=doc.styles["Normal"];style.font.name="Arial";style.font.size=Pt(9)
    style.paragraph_format.space_before=style.paragraph_format.space_after=Pt(0)
    style.paragraph_format.line_spacing=1.0
    t=doc.add_table(rows=2+len(FIELDS),cols=3);t.style="Table Grid";t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for j,w in enumerate((4.2,7.8,6.0)):
        t.columns[j].width=Cm(w)
        for row in t.rows:row.cells[j].width=Cm(w)
    pr=t._tbl.tblPr;borders=_element("tblBorders")
    for side in ("top","left","bottom","right","insideH","insideV"):borders.append(_element(side,val="single",sz=5,color=palette.border))
    pr.append(borders);mar=_element("tblCellMar")
    for side,w in (("top",55),("bottom",55),("left",100),("right",100)):mar.append(_element(side,w=w,type="dxa"))
    pr.append(mar)
    for row in t.rows:row._tr.get_or_add_trPr().append(_element("cantSplit"))
    def put(cell,value,*,bold=False,fill=None,size=9,center=False,activity=False):
        cell.paragraphs[0].clear();cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
        if fill:cell._tc.get_or_add_tcPr().append(_element("shd",fill=fill,val="clear"))
        lines=activity_lines(value) if activity else [(x,bold) for x in value.split("\n")]
        for i,(line,strong) in enumerate(lines):
            p=cell.paragraphs[0] if i==0 else cell.add_paragraph()
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
            r=p.add_run(line);r.bold=strong;r.font.name="Arial";r.font.size=Pt(size)
    put(t.cell(0,0).merge(t.cell(0,2)),TITLE,bold=True,fill=palette.title,size=14,center=True)
    def header(cell, title, rows, tab_cm):
        put(cell, title, bold=True, fill=palette.header)
        cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP
        for label, value in rows:
            p=cell.add_paragraph()
            p.paragraph_format.tab_stops.add_tab_stop(Cm(tab_cm))
            p.paragraph_format.tab_stops.add_tab_stop(Cm(tab_cm+0.32))
            r=p.add_run(label+"\t:"+("\t"+str(value) if value else ""))
            r.bold=False
            r.font.name="Arial"
            r.font.size=Pt(9)
    header(t.cell(1,0).merge(t.cell(1,1)), "Maklumat Subjek",
           (("Subjek", "Sains SK"), ("Tahun", record["year"]),
            ("Tajuk", record["title"])), 1.5)
    labels=zip(("Kelas", "Tarikh", "Hari", "Masa", "Bil. Murid"),
               ("class", "date", "day", "time", "students"))
    header(t.cell(1,2), "Maklumat Kelas",
           ((label, profile.get(key)) for label,key in labels), 1.65)
    for i,(key,label) in enumerate(zip(FIELDS,LABELS),2):
        put(t.cell(i,0),label,bold=True,fill=palette.label)
        put(t.cell(i,1).merge(t.cell(i,2)),fields[key] if key!="reflection" else fields[key] or "\n\n",activity=key=="activities")
    # Title remains separate, then the three established body boxes.
    original=t._tbl
    activities_start=2+FIELDS.index("induction")
    followup_start=2+FIELDS.index("remedial_enrichment")
    for group,(start,end) in enumerate(((0,1),(1,activities_start),
            (activities_start,followup_start),(followup_start,len(t.rows)))):
        if group:
            p=doc.add_paragraph()
            p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.line_spacing=Pt(5)
            original.addprevious(p._p)
        box=deepcopy(original)
        for index,row in enumerate(list(box.findall(qn("w:tr")))):
            if not start<=index<end: box.remove(row)
        original.addprevious(box)
    original.getparent().remove(original)
    from web.rph_black_type import apply as apply_house_type
    apply_house_type(doc)
    out=BytesIO();doc.save(out);return out.getvalue()

