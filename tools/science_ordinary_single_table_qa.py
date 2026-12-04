"""Private Science ordinary RPH single-table proof, not a production route."""
from io import BytesIO
from hashlib import sha256
from html import escape
import json,re
from docx import Document
from docx.shared import Cm,Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from dataclasses import dataclass
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
HEX = re.compile(r"[0-9A-Fa-f]{6}")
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
FIELDS=("topic","sk","sp","objective","criteria","induction","activities","assessment","closure","bbm","pak21","emk","remedial_enrichment","reflection")
LABELS=("Bidang / Tajuk","Standard Kandungan","Standard Pembelajaran","Objektif","Kriteria Kejayaan","Set Induksi","Aktiviti Utama","Pentaksiran","Penutup","BBM","PAK21 / KBAT","EMK / Nilai","Pemulihan / Pengayaan","Refleksi")
PROFILE=("class","date","time","students")
PLABELS=("Kelas","Tarikh","Masa","Bil. Murid")
DRAFT="DRAF QA - BUKAN UNTUK PdP"
def validate(s,raw,palette,profile):
    assert isinstance(raw,bytes) and json.loads(raw)==s
    assert s["subject"]=="SAINS SK" and s["year"] in (2,3,4) and s["ready"] is False
    assert re.fullmatch(r"QA-ORD-Y[234]-\d{3}",s["lesson_id"])
    assert all(isinstance(s[k],str) and (s[k].strip() or k=="reflection") for k in FIELDS)
    assert all(HEX.fullmatch(getattr(palette,k)) for k in ("title","header","label","border"))
    assert set(profile)==set(PROFILE) and all(isinstance(v,str) for v in profile.values())
    return sha256(raw).hexdigest()
def activity_lines(v):
    return [(x,bool(re.fullmatch(r"Aktiviti\s+\d+\s*[-–—]\s*.+",x,re.I))) for x in v.splitlines()]
def header(s):
    return f"SAINS SK\nTAHUN {s['year']}\n{DRAFT}"
def render_word(s,*,raw,palette,profile):
    validate(s,raw,palette,profile)
    doc=Document();sec=doc.sections[0]
    sec.page_width,sec.page_height=Cm(21),Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.5);sec.top_margin=sec.bottom_margin=Cm(1.25)
    style=doc.styles["Normal"];style.font.name="Arial";style.font.size=Pt(9)
    style.paragraph_format.space_before=style.paragraph_format.space_after=Pt(0)
    style.paragraph_format.line_spacing=1.0
    t=doc.add_table(rows=2+len(FIELDS),cols=2);t.style="Table Grid";t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for j,w in enumerate((4.2,13.8)):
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
    put(t.cell(0,0).merge(t.cell(0,1)),TITLE,bold=True,fill=palette.title,size=14,center=True)
    put(t.cell(1,0),"\n".join(f"{label}: {profile[key]}".rstrip() for label,key in zip(PLABELS,PROFILE)),bold=True,fill=palette.header)
    put(t.cell(1,1),header(s),bold=True,fill=palette.header,size=11,center=True)
    for i,(key,label) in enumerate(zip(FIELDS,LABELS),2):
        put(t.cell(i,0),label,bold=True,fill=palette.label)
        put(t.cell(i,1),s[key] if key!="reflection" else s[key] or "\n\n",activity=key=="activities")
    out=BytesIO();doc.save(out);return out.getvalue()
def render_pdf(s,*,raw,palette,profile):
    import fitz
    validate(s,raw,palette,profile)
    w,h=595.28,841.89;x0,x1,x2=42.52,161.58,552.76
    def rgb(v):return tuple(int(v[i:i+2],16)/255 for i in (0,2,4))
    def html(v,strong=False):return ("<b>" if strong else "")+escape(v,quote=False).replace("\n","<br/>")+("</b>" if strong else "")
    def css(size,center=False):return f"body{{font-family:sans-serif;font-size:{size}pt;line-height:1.10;margin:0;padding:0;color:#17232b;"+("text-align:center;" if center else "")+"}p{margin:0;padding:0;}"
    def measure(v,width,size,center=False):
        more,box=fitz.Story(v,user_css=css(size,center)).place(fitz.Rect(0,0,width-10,780))
        if more:raise ValueError("Row exceeds A4")
        return box[3]-box[1]+2
    d=fitz.open()
    try:
        p=d.new_page(width=w,height=h);y=35.5
        def cell(l,t,r,b,v,size,fill=None,center=False):
            p.draw_rect(fitz.Rect(l,t,r,b),color=rgb(palette.border),fill=rgb(fill) if fill else (1,1,1),width=.55)
            mh=measure(v,r-l,size,center);yy=t+(b-t-mh)/2
            spare,scale=p.insert_htmlbox(fitz.Rect(l+5,yy,r-5,yy+mh),v,css=css(size,center),scale_low=1)
            if spare<0 or scale!=1:raise ValueError("Text overflow; no scaling permitted")
        def row(l,r,fill=None,rightfill=None,rightsize=9,center=False):
            nonlocal y
            height=max(measure(l,x1-x0,9),measure(r,x2-x1,rightsize,center))+3.5
            if y+height>h-35.5:raise ValueError("Single A4 capacity exceeded; no content truncation")
            cell(x0,y,x1,y+height,l,9,fill or palette.label)
            cell(x1,y,x2,y+height,r,rightsize,rightfill,center)
            y+=height
        title=html(TITLE,True);height=measure(title,x2-x0,14,True)+5
        cell(x0,y,x2,y+height,title,14,palette.title,True);y+=height
        row(html("\n".join(f"{l}: {profile[k]}".rstrip() for l,k in zip(PLABELS,PROFILE)),True),html(header(s),True),palette.header,palette.header,11,True)
        for k,label in zip(FIELDS,LABELS):
            v=s[k] or "\u00a0\n\u00a0\n\u00a0"
            text="<br/>".join(html(line,b) for line,b in activity_lines(v)) if k=="activities" else html(v)
            row(html(label,True),text)
        return d.tobytes(garbage=4,deflate=True)
    finally:d.close()
