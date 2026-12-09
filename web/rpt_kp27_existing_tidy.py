"""Four narrowly scoped KP2027 formats, built from already approved RPT sources."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from itertools import groupby
from web import rpt_kp27_three_schedule as three
import re
CODES={"bahasa_inggeris_sk":(151,39),"bahasa_arab":(113,38),
       "pendidikan_islam":(113,38),"pendidikan_moral":(113,38)}
_SEQ=re.compile(r'[AB]:\s*[0-9٠-٩]{3}(?:\n[AB]:\s*(?:[0-9٠-٩]{3}|—))?')

def _cell_set(c,msg):
    a=c.paragraphs[0]
    for b in c.paragraphs[1:]:b._p.getparent().remove(b._p)
    if a.runs:
        a.runs[0].text=msg
        for r in a.runs[1:]:r.text=""
    else:a.add_run(msg)

def _format_master(raw,subject):
    from docx import Document
    from docx.table import _Cell
    d=Document(BytesIO(raw))
    if subject in three.SUBJECTS:
        if len(d.tables)<2:raise ValueError("Unexpected combined RPT table count")
        three.format_table(d.tables[0],_cell_set)
        buf=BytesIO();d.save(buf);return buf.getvalue()
    n,w=CODES[subject]
    if len(d.tables)!=1:raise ValueError("Unexpected RPT table count")
    t=d.tables[0]
    rows=[[cell.text for cell in r.cells] for r in t.rows]
    if len(rows)!=n+1 or len(rows[0])!=5 or not all(_SEQ.fullmatch(x[0].strip()) for x in rows[1:]):
        raise ValueError("Unexpected RPT lesson index")
    _cell_set(t.rows[0].cells[0],"Week" if subject=="bahasa_inggeris_sk" else "Minggu")
    blocks=[(when,list(rs)) for when,rs in groupby(range(1,n+1),key=lambda i:rows[i][1])]
    if len(blocks)!=w:raise ValueError("Unexpected RPT planning blocks")
    raw_rows=t._tbl.tr_lst
    for ix,(date,indices) in enumerate(blocks,1):
        for col,label in ((0,str(ix)),(1,date)):
            for j in indices:
                c=_Cell(raw_rows[j].tc_lst[col],t)
                _cell_set(c,label if j==indices[0] else "")
                if len(indices)>1:c._tc.get_or_add_tcPr().vMerge_val="restart" if j==indices[0] else "continue"
    after=[[cell.text for cell in row.cells] for row in t.rows]
    if [x[1:] for x in after[1:]]!=[x[1:] for x in rows[1:]]:
        raise ValueError("Academic material changed")
    buf=BytesIO();d.save(buf);return buf.getvalue()

@lru_cache(maxsize=7)
def _master(subject):
    from web import kp2027_year1_rpt_revised_combined as r
    from web import kp2027_year1_rpt_combined as ab
    from web import rpt_kp_basic_approved_cover_20261208 as cover
    old,_,_=(ab if subject in three.SUBJECTS else r).document(subject,"docx")
    if sha256(old).hexdigest()!=cover.ENTRIES[subject][1]["docx"]:
        raise ValueError("Different approved RPT edition")
    generic=cover._word(old,subject,("","","",None))
    return _format_master(generic,subject)

# Set from tests using the same LibreOffice line used to render production Word masters.
PAGES={"bahasa_inggeris_sk":22,"bahasa_arab":15,"pendidikan_islam":12,"pendidikan_moral":14,"bahasa_melayu":40,"matematik":26,"alam_dan_manusia":34}

@lru_cache(maxsize=7)
def _generic_pdf(subject):
    from web import rpt_word_master_remote as export
    return export.convert(_master(subject),PAGES[subject],timeout=32)

def document(subject,fmt,fields):
    if subject not in CODES and subject not in three.SUBJECTS:return None
    if fmt not in ("docx","pdf"):return None
    from web import rpt_word_master_remote as export
    if not export.configured():return None
    school,teacher,_state,logo=fields
    raw=_master(subject)
    pdf=_generic_pdf(subject)
    if not (school or teacher or logo):return raw if fmt=="docx" else pdf
    import fitz
    from web.rpt_approved_cover_20261201 import _fill
    with fitz.open(stream=pdf,filetype="pdf") as d:
        page=d[0]
        if abs(page.rect.width-841.89)>2 or abs(page.rect.height-595.28)>2:
            raise ValueError("Unexpected RPT cover geometry")
        if logo:page.insert_image(fitz.Rect(page.rect.width/2-32,75,page.rect.width/2+32,143),stream=logo,keep_proportion=True)
        _fill(page,(65,149,page.rect.width-65,181),school,20,"center")
        _fill(page,(348,406,607,433),teacher,12,"left")
        if fmt=="pdf":return d.tobytes(garbage=4,deflate=True)
        png=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    from docx import Document
    from docx.oxml.ns import qn
    master=Document(BytesIO(raw))
    cover=master.paragraphs[0]._p.xpath(".//a:blip")
    if len(cover)!=1:raise ValueError("Unexpected RPT Word cover")
    master.part.related_parts[cover[0].get(qn("r:embed"))]._blob=png
    out=BytesIO();master.save(out);return out.getvalue()
