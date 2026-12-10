"""Server-only Pendidikan Jasmani SK RPT; approved pair stored privately."""
from io import BytesIO
from web import kp2027_pj_drive as drive

CODE="pj_sk"
LABEL="Pendidikan Jasmani SK"
FILENAME="CIKGULAJU_KP2027_PJ_SK_T1_RPT"
EDITION="pj-sk-2027-02"
PINS={fmt:drive.PINS[fmt][1] for fmt in ('docx','pdf')}
FORMATS={"pdf":"application/pdf","docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

def enabled():
    try:
        drive.snapshot()
        return True
    except drive.Unavailable:
        return False

def document(fmt,identity=None):
    if fmt not in FORMATS:
        raise ValueError("PJ SK RPT unavailable")
    raw=drive.snapshot()[2 if fmt=="pdf" else 1]
    if not identity:return raw,False
    from web.kp2027_year1_rpt_personalize import _identity_fields
    school,teacher,_state,logo=_identity_fields(identity)
    if not(school or teacher or logo):return raw,False
    import fitz
    from web.rpt_approved_cover_20261201 import _fill
    with fitz.open(stream=pair["pdf"],filetype="pdf") as d:
        page=d[0]
        if len(d)!=19 or abs(page.rect.width-841.89)>2 or abs(page.rect.height-595.28)>2:
            raise ValueError("Unexpected PJ SK cover geometry")
        if logo:
            mid=page.rect.width/2
            # Hide the printed placeholder when a validated school crest is supplied.
            page.draw_rect(fitz.Rect(mid-29,76,mid+29,140),color=None,fill=(1,1,1),overlay=True)
            page.insert_image(fitz.Rect(mid-32,75,mid+32,143),stream=logo,keep_proportion=True)
        _fill(page,(65,149,page.rect.width-65,181),school,20,"center")
        _fill(page,(348,406,607,433),teacher,12,"left")
        if fmt=="pdf":
            return d.tobytes(garbage=4,deflate=True),True
        png=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    from docx import Document
    from docx.oxml.ns import qn
    doc=Document(BytesIO(raw))
    cover=doc.paragraphs[0]._p.xpath(".//a:blip")
    if len(cover)!=1:
        raise ValueError("Unexpected PJ SK Word cover")
    img=doc.part.related_parts[cover[0].get(qn("r:embed"))]
    img._blob=png
    out=BytesIO();doc.save(out);return out.getvalue(),True


