"""Format Bright Minds SK RPT from its already pinned private archive."""
from copy import deepcopy
from functools import lru_cache
from io import BytesIO
from itertools import groupby
import re
NAME="english_v2"
SUBJECT_MARKER="ENGLISH  •  YEAR 1"
PAGES=16
HEAD=("Week","Lesson","Unit / Topic","Content Standard & Learning Standard","Learning Activities / Assessment","Student Book")

def _cover_master(native):
    import fitz
    from docx import Document
    from docx.oxml.ns import qn
    from web.rpt_sjk_approved_cover_20261208 import _floating
    from web import rpt_kp_basic_approved_cover_20261208 as cover
    d=Document(BytesIO(native));b=d._element.body;orig=list(b)
    _,i,kind,marker,_=cover.TEXTBOOK[NAME]
    anchor=orig[i]
    if kind!="before" or marker not in " ".join(orig[2].xpath(".//w:t/text()")) or not anchor.xpath("./w:pPr/w:pageBreakBefore"):
        raise ValueError("Unexpected English textbook master")
    if any("SEMAKAN PELAKSANAAN" in "".join(n.xpath(".//w:t/text()")) or re.match(r"^\d.*PdP", "".join(n.xpath(".//w:t/text()"))) for n in orig[:i]):
        raise ValueError("Additional cover notes require review")
    with fitz.open() as buf:
        cover._front(buf,NAME,("","","",None))
        png=buf[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    pic=_floating(d,png);sect=d.sections[0]._sectPr
    blank=deepcopy(sect)
    for x in list(blank):
        if any(v in x.tag for v in ("Reference","titlePg","pgBorders")):blank.remove(x)
    for x in list(sect):
        if x.tag==qn("w:titlePg"):sect.remove(x)
    boundary=d.add_paragraph()._p
    boundary.get_or_add_pPr().append(blank)
    b.insert(b.index(anchor),boundary);b.insert(b.index(boundary),pic)
    for n in orig[:i]:b.remove(n)
    return d

def _set(c,msg):
    q=c.paragraphs[0]
    for o in c.paragraphs[1:]:o._p.getparent().remove(o._p)
    if q.runs:
        q.runs[0].text=msg
        for r in q.runs[1:]:r.text=""
    else:q.add_run(msg)

def _compact(d):
    from docx.table import _Cell
    serial=[]
    for t in d.tables:
        raw=[tuple(c.text for c in r.cells) for r in t.rows]
        if raw[0]!=HEAD:raise ValueError("Unexpected English timetable header")
        serial.extend(x[1] for x in raw[1:])
        blocks=[(w,list(rs)) for w,rs in groupby(range(1,len(raw)),key=lambda x:raw[x][0])]
        for row in t.rows:
            c,peer=row.cells[1:3]
            if c.width and peer.width:peer.width=peer.width+c.width
            c._tc.getparent().remove(c._tc)
        grid=t._tbl.tblGrid.gridCol_lst
        if grid[1].w and grid[2].w:grid[2].w+=grid[1].w
        grid[1].getparent().remove(grid[1])
        physical=t._tbl.tr_lst
        for week,rs in blocks:
            for j in rs:
                c=_Cell(physical[j].tc_lst[0],t)
                _set(c,week if j==rs[0] else "")
                if len(rs)>1:c._tc.get_or_add_tcPr().vMerge_val="restart" if j==rs[0] else "continue"
        if [x[:1]+x[2:] for x in raw]!=[tuple(c.text for c in r.cells) for r in t.rows]:
            raise ValueError("English textbook lesson row changed")
    if serial!=[f"{j:03}" for j in range(1,151)]:raise ValueError("English textbook coverage changed")

def word_from_native(native):
    d=_cover_master(native)
    _compact(d)
    out=BytesIO();d.save(out);return out.getvalue()

@lru_cache(maxsize=2)
def _generic(base,key):
    from web import kp2027_english_y1_v2_rpt as existing
    from web import rpt_word_master_remote as converter
    a,b=existing.source.load_private(base,key)
    raw=word_from_native(existing.repair_word(a,b))
    return raw,converter.convert(raw,PAGES,timeout=30)

def render(config,identity=None):
    from web import rpt_word_master_remote as converter
    from web.kp2027_year1_rpt_personalize import _identity_fields
    if not converter.configured():raise ValueError("No verified converter")
    word,pdf=_generic(config["supabase_url"],config["supabase_key"])
    school,teacher,_state,logo=_identity_fields(identity or {})
    if not(school or teacher or logo):return word,pdf
    import fitz
    from web.rpt_approved_cover_20261201 import _fill
    with fitz.open(stream=pdf,filetype="pdf") as d:
        p=d[0]
        if abs(p.rect.width-841.89)>2 or abs(p.rect.height-595.28)>2:
            raise ValueError("Unexpected English RPT cover geometry")
        if logo:p.insert_image(fitz.Rect(p.rect.width/2-32,75,p.rect.width/2+32,143),stream=logo,keep_proportion=True)
        _fill(p,(65,149,p.rect.width-65,181),school,20,"center")
        _fill(p,(348,406,607,433),teacher,12,"left")
        png=p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
        pdf=d.tobytes(garbage=4,deflate=True)
    from docx import Document
    from docx.oxml.ns import qn
    d=Document(BytesIO(word));images=d.paragraphs[0]._p.xpath(".//a:blip")
    if len(images)!=1:raise ValueError("Unexpected English approved Word cover")
    d.part.related_parts[images[0].get(qn("r:embed"))]._blob=png
    b=BytesIO();d.save(b);return b.getvalue(),pdf
