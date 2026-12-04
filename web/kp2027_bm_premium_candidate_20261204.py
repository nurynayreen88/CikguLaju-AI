"""Private BM premium candidate: format approved in PdP001 sample on 4 Dec.
Never enable this draft automatically; requires full content and print review.
"""
from io import BytesIO
from functools import lru_cache
from docx import Document
from docx.shared import Cm, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from web import kp2027_bm_theme_candidate_20261204 as thematic
from web import kp2027_bm_rpt_aligned as bm

SOURCES = (
    ("001_003", "06bd6245bccd5a9a586865c2f3056509fbcd4bcb"),
    ("004_016", "ddcfff2fe2ce5051e9b9284fa995e2261c8d6c62"),
    ("017_033", "31fa7add3df5fd974ba88a3d50c6c813701e1173"),
    ("034_067", "54dcafba4ab10424942746731e04094edc74009c"),
    ("068_100", "b81f6389c60c02a4d6219b36a4e9347edb3c2a20"),
    ("101_129", "b319bf284dd4808c82211c352161ccd8c5bd1264"),
    ("130_152", "e5ff32f12a6bc620a4dae72e7443c0f997e73917"),
    ("153_178", "6d18fde4c28e2cfcee894af121710455fc3e3c80"),
)
COLOR = "E7EFF7"
BORDER = "A7B5C4"

@lru_cache(maxsize=1)
def expanded():
    result = {}
    for span, pin in SOURCES:
        data = thematic.read_pinned(
            "audits/kp2027_bm_expanded_activity_pdp"+span+"_20261204.json", pin)
        thematic.require(data["status"] == "DRAFT_NOT_FOR_PUBLICATION", "Draft required")
        first,last=map(int,span.split("_"))
        pin_theme=next((item[3] for item in thematic.SPECS if item[1]<=first<=last<=item[2]),None)
        thematic.require(pin_theme is not None and data["source_blob"]==pin_theme, "Theme source mismatch")
        thematic.require([x["pdp"] for x in data["records"]]==list(range(first,last+1)), "PdP sequence")
        for row in data["records"]:
            n=row["pdp"]
            source=thematic.candidate_lesson(n)
            thematic.require(n not in result and row["sp_code"]==source["sp_code"] and row["title"]==source["title"], "Lesson mismatch")
            thematic.require(len(row["activities"])==3 and all(
                a["title"].strip() and 3<=len(a["steps"])<=5 and all(s.strip() for s in a["steps"])
                for a in row["activities"]), "Incomplete activities")
            result[n]=row["activities"]
    thematic.require(list(result)==list(range(1,179)), "Incomplete Themes 1–6")
    return result

def _xml(parent,tag,attrs):
    child=OxmlElement("w:"+tag)
    for k,v in attrs.items():child.set(qn("w:"+k),str(v))
    parent.append(child)
    return child

def _table(d,count,widths):
    t=d.add_table(rows=count,cols=2)
    t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for i,w in enumerate(widths):
        t.columns[i].width=Cm(w)
        for row in t.rows:
            row.cells[i].width=Cm(w)
            row.cells[i].vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    pr=t._tbl.tblPr
    old=pr.find(qn("w:tblW"))
    if old is not None:pr.remove(old)
    _xml(pr,"tblW",{"w":10488,"type":"dxa"})
    edges=_xml(pr,"tblBorders",{})
    for edge in ("top","left","bottom","right","insideH","insideV"):
        _xml(edges,edge,{"val":"single","sz":4,"color":BORDER})
    mar=_xml(pr,"tblCellMar",{})
    for edge,w in (("top",32),("bottom",32),("left",92),("right",92)):
        _xml(mar,edge,{"w":w,"type":"dxa"})
    for row in t.rows:
        _xml(row.cells[0]._tc.get_or_add_tcPr(),"shd",{"fill":COLOR})
    return t

def _p(cell, text, *, bold=False, size=9, before=2, after=2, line=1.08, indent=False, first=False):
    p=cell.paragraphs[0] if first else cell.add_paragraph()
    p.clear()
    fmt=p.paragraph_format
    fmt.space_before=Pt(before);fmt.space_after=Pt(after);fmt.line_spacing=line
    if indent:
        fmt.left_indent=Pt(13);fmt.first_line_indent=Pt(-13)
        fmt.tab_stops.add_tab_stop(Pt(13))
    run=p.add_run(text);run.bold=bold;run.font.size=Pt(size)
    return p

def _gap(d):
    p=d.add_paragraph(" ");p.paragraph_format.space_before=Pt(0)
    p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=Pt(5)
    p.runs[0].font.size=Pt(5)

def _body_row(row,label,value):
    _p(row.cells[0],label,bold=True,first=True)
    _p(row.cells[1],value,first=True)

def draft_word(n, fields=None):
    """Return private Word candidate only; no quota or production route."""
    if type(n) is not int or n not in expanded():raise bm.Unavailable("PdP premium belum tersedia")
    r=thematic.candidate_lesson(n);fields=fields or {}
    d=Document();sec=d.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.25)
    sec.top_margin=Cm(1.2);sec.bottom_margin=Cm(1.15)
    normal=d.styles["Normal"];normal.font.name="Arial";normal.font.size=Pt(9)
    normal.paragraph_format.space_after=Pt(0)
    title=d.add_paragraph();title.alignment=1
    title.paragraph_format.space_after=Pt(8)
    run=title.add_run("RANCANGAN PENGAJARAN HARIAN");run.bold=True;run.font.size=Pt(14)
    head=_table(d,1,(11.6,6.9))
    left,right=head.rows[0].cells
    _xml(right._tc.get_or_add_tcPr(),"shd",{"fill":COLOR})
    theme=r["theme_label"].removeprefix("Tema ")
    for i,(label,value) in enumerate((("Subjek","Bahasa Melayu SK"),("Tahun","1"),
        ("Tema",theme),("Tajuk",r["title"]),("Kemahiran",r["skill"]))):
        p=_p(left,label,bold=True,size=11,before=0,after=1,line=1,first=i==0)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(75.1))
        run=p.add_run("\t: "+value);run.bold=False;run.font.size=Pt(11)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    for label in ("Kelas:","Tarikh:","Masa:","Bil. Murid:"):
        val=bm._safe_value(fields,label)
        _p(right,label+(" "+val if val else ""),before=0,after=1)
    _gap(d)
    rows=[
        ("Standard Kandungan",r["sk_code"]+" "+r["sk"]),
        ("Standard Pembelajaran",r["sp_code"]+" "+r["sp"]),
        ("Objektif Pembelajaran",r["objective"]),("Kriteria Kejayaan",r["criteria"]),
        ("EMK / Nilai","Bahasa; komunikasi berhemah; kerjasama; hormat-menghormati; tanggungjawab."),
        ("PAK21 / KBAT","Kolaborasi, komunikasi, pemikiran kritis; menerangkan sebab dan membuat pilihan yang bersesuaian."),
        ("BBM",r["material"]),("Pentaksiran / PBD",r["pbd"]),
    ]
    if n==1:
        rows[5]=("PAK21 / KBAT","Kolaborasi, komunikasi dan pemikiran kritis melalui padanan dan pengecaman bunyi.")
        rows[6]=("BBM","Rakaman atau tiruan lima bunyi rumah dan kad gambar sumber bunyi.")
    t=_table(d,len(rows),(4.65,13.85))
    for row,(label,value) in zip(t.rows,rows):_body_row(row,label,value)
    _gap(d)
    act=_table(d,3,(4.65,13.85))
    for row,label in zip(act.rows,("Set Induksi","Aktiviti Utama","Penutup")):
        _p(row.cells[0],label,bold=True,first=True)
    induction=[r["induction"]];closure=[r["closure"]]
    if n==1:
        induction=["Guru memperdengarkan bunyi ketukan pintu tanpa menunjukkan gambar.","Murid meneka sumber bunyi dan guru mengaitkannya dengan tajuk."]
        closure=["Murid menamakan satu bunyi di rumah daripada rakaman akhir.","Guru mengukuhkan jawapan murid dan merumuskan pembelajaran."]
    for cell,steps in ((act.cell(0,1),induction),(act.cell(2,1),closure)):
        for i,step in enumerate(steps,1):_p(cell,f"{i}.\t{step}",before=0,after=1,indent=True,first=i==1)
    cell=act.cell(1,1)
    for i,a in enumerate(expanded()[n],1):
        _p(cell,f"Aktiviti {i} – "+a["title"],bold=True,before=4 if i>1 else 0,after=1,first=i==1)
        for j,step in enumerate(a["steps"],1):_p(cell,f"{j}.\t{step}",before=0,after=1,indent=True)
    _gap(d)
    footer=_table(d,2,(4.65,13.85))
    for i,label in enumerate(("Pemulihan / Pengayaan","Refleksi")):
        _p(footer.cell(i,0),label,bold=True,first=True)
    c=footer.cell(0,1)
    for i,(label,key) in enumerate((("Pemulihan: ","remedial"),("Pengayaan: ","extension"))):
        p=_p(c,label,bold=True,before=0,after=1,first=i==0)
        p.add_run(r[key])
    reflection=bm._reflection(r,fields)
    _p(footer.cell(1,1),reflection,first=True)
    b=BytesIO();d.save(b);return b.getvalue()
