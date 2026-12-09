"""Scope-limited formatting upgrade for four existing KP2027 RPT subjects."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json,os,re,subprocess
FLAG="CIKGULAJU_RPT_KP27_EXISTING_TIDY_ENABLED"
KEY="CIKGULAJU_RPT_KP27_EXISTING_TIDY_KEY"
CODES=frozenset(("bahasa_inggeris_sk","bahasa_arab","pendidikan_islam","pendidikan_moral"))
_ASSETS=Path(__file__).with_name("rpt_kp27_tidy")

def _sha(raw):return sha256(raw).hexdigest()

@lru_cache(maxsize=12)
def _pair(subject,key):
    if subject not in CODES or not re.fullmatch("[a-f0-9]{64}", key):raise ValueError("Missing RPT asset")
    manifest=json.loads((_ASSETS/"manifest.json").read_text(encoding="utf-8"))
    out={}
    for fmt in ("pdf","docx"):
        p=manifest[subject][fmt]
        enc=b64decode((_ASSETS/f"{subject}.{fmt}.b64").read_bytes())
        if _sha(enc)!=p["sealed"]:raise ValueError("Sealed RPT changed")
        dec=subprocess.run(["openssl","enc","-d","-aes-256-cbc","-pbkdf2","-iter","200000",
                "-md","sha256","-pass","env:CIKGULAJU_RPT_FILE_KEY"],input=enc,
                capture_output=True,check=True,timeout=6,env={"PATH":os.defpath,"CIKGULAJU_RPT_FILE_KEY":key}).stdout
        if _sha(dec)!=p["clear"]:raise ValueError("Decoded RPT changed")
        out[fmt]=dec
    return out

def document(subject,fmt,fields):
    if os.getenv(FLAG)!="1" or subject not in CODES or fmt not in ("pdf","docx"):return None
    try:
        pair=_pair(subject,os.getenv(KEY,""))
        school,teacher,_state,logo=fields
        if not (school or teacher or logo):return pair[fmt]
        import fitz
        from web.rpt_approved_cover_20261201 import _fill
        with fitz.open(stream=pair["pdf"],filetype="pdf") as doc:
            page=doc[0]
            if abs(page.rect.width-841.89)>2 or abs(page.rect.height-595.28)>2:
                raise ValueError("Unexpected RPT cover dimensions")
            if logo:page.insert_image(fitz.Rect(page.rect.width/2-32,75,page.rect.width/2+32,143),stream=logo,keep_proportion=True)
            _fill(page,(65,149,page.rect.width-65,181),school,20,"center")
            _fill(page,(348,406,607,433),teacher,12,"left")
            if fmt=="pdf":return doc.tobytes(garbage=4,deflate=True)
            png=page.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
        from docx import Document
        from docx.oxml.ns import qn
        master=Document(BytesIO(pair["docx"]))
        cover=master.paragraphs[0]._p.xpath(".//a:blip")
        if len(cover)!=1:raise ValueError("Unexpected RPT Word cover")
        master.part.related_parts[cover[0].get(qn("r:embed"))]._blob=png
        buf=BytesIO();master.save(buf);return buf.getvalue()
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError):
        return None  # Existing route falls back to the currently approved edition.
