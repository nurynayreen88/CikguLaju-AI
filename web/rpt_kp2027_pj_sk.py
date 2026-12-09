"""Server-only Pendidikan Jasmani SK RPT; approved pair stored privately."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from time import monotonic
from urllib.parse import urlencode
from urllib.request import Request,build_opener
import json

CODE="pj_sk"
LABEL="Pendidikan Jasmani SK"
FILENAME="CIKGULAJU_KP2027_PJ_SK_T1_RPT"
EDITION="pj-sk-2027-01"
PINS={
    "pdf":"4d592c1586a48f02196f40908e9aa0cf33bf9635d398903d765ca5e868548c1f",
    "docx":"e9711bfc4ad5e26441a415513c5f7b1be8fc2deb8450de996656cc7419f84ac6",
}
FORMATS={"pdf":"application/pdf","docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

def _approved_rows(*,with_payload=False):
    from web_v1_telegram_auth_routes import _config
    from web.kp2027_pj_private_web import _settings,_headers,NoRedirects
    config=_config()
    if not isinstance(config,dict) or config.get("account_backend")!="supabase":
        raise ValueError("PJ SK storage not configured")
    base,key=_settings(config)
    fields="format,sha256,payload_b64" if with_payload else "format,sha256"
    q=urlencode({"select":fields,"edition":"eq."+EDITION,"release_state":"eq.approved","limit":"2"})
    req=Request(base+"/rest/v1/kp2027_pj_sk_rpt_release?"+q,headers=_headers(key),method="GET")
    limit=850_000 if with_payload else 2048
    with build_opener(NoRedirects()).open(req,timeout=8) as reply:
        if reply.status!=200:raise ValueError("RPT content unavailable")
        data=reply.read(limit+1)
    if len(data)>limit:raise ValueError("RPT response too large")
    rows=json.loads(data)
    if not isinstance(rows,list) or len(rows)!=2 or any(not isinstance(row,dict) for row in rows):
        raise ValueError("Approved RPT pair unavailable")
    if {row.get("format"):row.get("sha256") for row in rows}!=PINS:
        raise ValueError("RPT registry changed")
    return rows

@lru_cache(maxsize=2)
def _ready(_period):
    try:
        _approved_rows()
        return True
    except (OSError,ValueError,TypeError):
        return False

def enabled():
    return _ready(int(monotonic()//30))

@lru_cache(maxsize=2)
def _pair(_period):
    out={}
    for row in _approved_rows(with_payload=True):
        fmt=row["format"]
        raw=b64decode(row["payload_b64"],validate=True)
        if sha256(raw).hexdigest()!=PINS[fmt]:
            raise ValueError("Approved RPT file changed")
        out[fmt]=raw
    return out

def document(fmt,identity=None):
    if fmt not in FORMATS or not enabled():
        raise ValueError("PJ SK RPT unavailable")
    pair=_pair(int(monotonic()//30)); raw=pair[fmt]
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
        if logo:page.insert_image(fitz.Rect(page.rect.width/2-32,75,page.rect.width/2+32,143),stream=logo,keep_proportion=True)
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

