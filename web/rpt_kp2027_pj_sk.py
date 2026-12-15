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
EDITION="pj-sk-2027-02"
PINS={
    "pdf":"ad9e4c6c135a31ef86030c400e5c21975948129024f0e8a4cdf51dbeba8f810d",
    "docx":"eb0f71c9feba37e08fec222ad20c9efe7184f5f7e8a1496bec5547c08a90edd6",
}
TRANSISI_PINS={"pdf":"a91c2b31649b9cb9dda495098510ed05da8ee855e7602ca4556529e99f936f40","docx":"88e06cc8463582c6bcf5e9188b93ecacba979e27773f3991d2ff8c96f223f002"}
FORMATS={"pdf":"application/pdf","docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

def _approved_rows(*,with_payload=False,transisi=False):
    from web_v1_telegram_auth_routes import _config
    from web.kp2027_pj_private_web import _settings,_headers,NoRedirects
    config=_config()
    if not isinstance(config,dict) or config.get("account_backend")!="supabase":
        raise ValueError("PJ SK storage not configured")
    base,key=_settings(config)
    fields="format,sha256,payload_b64" if with_payload else "format,sha256"
    table="kp2027_pj_transisi_private_rpt" if transisi else "kp2027_pj_30_private_rpt"
    pins=TRANSISI_PINS if transisi else PINS
    params={"select":fields,"release_state":"eq.approved","limit":"2"}
    if not transisi:params["edition"]="eq."+EDITION
    q=urlencode(params)
    req=Request(base+"/rest/v1/"+table+"?"+q,headers=_headers(key),method="GET")
    limit=850_000 if with_payload else 2048
    with build_opener(NoRedirects()).open(req,timeout=8) as reply:
        if reply.status!=200:raise ValueError("RPT content unavailable")
        data=reply.read(limit+1)
    if len(data)>limit:raise ValueError("RPT response too large")
    rows=json.loads(data)
    if not isinstance(rows,list) or len(rows)!=2 or any(not isinstance(row,dict) for row in rows):
        raise ValueError("Approved RPT pair unavailable")
    if {row.get("format"):row.get("sha256") for row in rows}!=pins:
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
    try:
        return _verified_pair(transisi=True),20
    except (OSError,ValueError,TypeError):
        return _verified_pair(transisi=False),19

def _verified_pair(*,transisi):
    pins=TRANSISI_PINS if transisi else PINS
    out={}
    for row in _approved_rows(with_payload=True,transisi=transisi):
        fmt=row["format"]
        raw=b64decode(row["payload_b64"],validate=True)
        if sha256(raw).hexdigest()!=pins[fmt]:
            raise ValueError("Approved RPT file changed")
        out[fmt]=raw
    return out

def document(fmt,identity=None):
    if fmt not in FORMATS or not enabled():
        raise ValueError("PJ SK RPT unavailable")
    pair,page_count=_pair(int(monotonic()//30)); raw=pair[fmt]
    if not identity:return raw,False
    from web.kp2027_year1_rpt_personalize import _identity_fields
    school,teacher,_state,logo=_identity_fields(identity)
    if not(school or teacher or logo):return raw,False
    import fitz
    from web.rpt_approved_cover_20261201 import _fill
    with fitz.open(stream=pair["pdf"],filetype="pdf") as d:
        page=d[0]
        if len(d)!=page_count or abs(page.rect.width-841.89)>2 or abs(page.rect.height-595.28)>2:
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

