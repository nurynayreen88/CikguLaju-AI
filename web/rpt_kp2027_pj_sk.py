"""Default-off Pendidikan Jasmani SK RPT, isolated from SK/SJKC RPH."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json,os,re,subprocess
CODE="pj_sk"
LABEL="Pendidikan Jasmani SK"
FILENAME="CIKGULAJU_KP2027_PJ_SK_T1_RPT"
FLAG="CIKGULAJU_KP2027_PJ_SK_RPT_ENABLED"
KEY="CIKGULAJU_KP2027_PJ_SK_RPT_KEY"
ASSETS=Path(__file__).with_name("assets-pj-sk-rpt")
FORMATS={"pdf":"application/pdf","docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

def _digest(raw):
    return sha256(raw).hexdigest()

@lru_cache(maxsize=4)
def _pair(key):
    if not isinstance(key,str) or not re.fullmatch(r"[a-f0-9]{64}",key):
        raise ValueError("Missing PJ SK document key")
    pins=json.loads((ASSETS/"manifest.json").read_text())
    result={}
    for fmt in FORMATS:
        enc=b64decode((ASSETS/(fmt+".b64")).read_bytes())
        if _digest(enc)!=pins[fmt]["cipher"]:
            raise ValueError("PJ SK sealed asset mismatch")
        # Key stays out of the repository, argv and subprocess output.
        output=subprocess.run(["openssl","enc","-d","-aes-256-cbc","-pbkdf2","-iter","200000",
                               "-md","sha256","-pass","env:CIKGULAJU_PJ_RPT_UNLOCK"],
                               input=enc,capture_output=True,check=True,timeout=6,
                               env={"PATH":os.defpath,"CIKGULAJU_PJ_RPT_UNLOCK":key}).stdout
        if _digest(output)!=pins[fmt]["plain"]:
            raise ValueError("PJ SK decoded asset mismatch")
        result[fmt]=output
    return result

def enabled():
    if os.environ.get(FLAG)!="1":return False
    try:
        _pair(os.environ.get(KEY))
        return True
    except (OSError,ValueError,subprocess.SubprocessError):
        return False

def document(fmt,identity=None):
    if fmt not in FORMATS or not enabled():
        raise ValueError("PJ SK RPT unavailable")
    pair=_pair(os.environ.get(KEY)); raw=pair[fmt]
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
