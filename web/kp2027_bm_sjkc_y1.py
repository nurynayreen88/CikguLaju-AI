"""Approved BM SJKC Year 1 ordinary bank. Only ciphertext is public."""
from base64 import b64decode
from datetime import datetime
from functools import lru_cache
from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import logging
import os
import re
import subprocess
from web.kp2027_pilot_teacher_fields import parse_teacher_fields

KEY="CIKGULAJU_KP2027_BM_SJKC_Y1_KEY"
CODE="bm_sjkc"
LABEL="Bahasa Melayu SJKC"
FILENAME="CIKGULAJU_KP2027_BM_SJKC_T1_RPT"
APPROVED=tuple(range(1,159))
RPT_PAGES=40
FILES={"catalog.json","template.docx","rpt.docx",*(f"rph/{i:03d}.xml" for i in APPROVED)}
PATH=Path(__file__).parent

def enabled():
    if not re.fullmatch(r"[0-9a-f]{64}",os.environ.get(KEY,"")):
        return False
    try:
        _assets(os.environ[KEY])
        return True
    except (OSError,ValueError,subprocess.SubprocessError):
        return False

@lru_cache(maxsize=1)
def _assets(key):
    lock=json.loads((PATH/"kp2027_bm_sjkc_y1_lock.json").read_text("utf-8"))
    source=(PATH/"kp2027_bm_sjkc_y1_bank.b64").read_bytes()
    if len(source)>1_200_000:
        raise ValueError("Release exceeds expected limit")
    enc=b64decode(b"".join(source.split()),validate=True)
    if len(enc)!=lock["size"] or sha256(enc).hexdigest()!=lock["cipher"]:
        raise ValueError("Encrypted release does not match")
    plain=subprocess.run(
        ["openssl","enc","-d","-aes-256-cbc","-pbkdf2","-iter","200000","-md","sha256","-pass","env:"+KEY],
        input=enc,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=True,
        env={KEY:key,"PATH":os.defpath}).stdout
    if sha256(plain).hexdigest()!=lock["plain"]:
        raise ValueError("Release checksum does not match")
    with GzipFile(fileobj=BytesIO(plain)) as gz:
        buf=gz.read(6_000_001)
    if len(buf)>6_000_000:
        raise ValueError("Release archive exceeds expected limit")
    with ZipFile(BytesIO(buf)) as z:
        if len(z.namelist())!=len(FILES) or set(z.namelist())!=FILES:
            raise ValueError("Unexpected release archive files")
        if sum(i.file_size for i in z.infolist())>6_000_000:
            raise ValueError("Archive members exceed expected limit")
        contents={name:z.read(name) for name in FILES}
    catalog=json.loads(contents["catalog.json"].decode("utf-8"))
    if tuple(x["no"] for x in catalog)!=APPROVED or len({x["unit"] for x in catalog})!=6:
        raise ValueError("Unexpected BM SJKC catalog")
    return contents,catalog

def inventory():
    return {x["no"]:dict(x) for x in _assets(os.environ[KEY])[1]}

def public_items(rows):
    return [rows[n] for n in APPROVED]

def _rebuild(typ,n):
    files,_=_assets(os.environ[KEY])
    if typ=="rpt":
        return files["rpt.docx"]
    out=BytesIO()
    with ZipFile(BytesIO(files["template.docx"])) as src, ZipFile(out,"w",ZIP_DEFLATED) as dst:
        for name in src.namelist():
            dst.writestr(name,files[f"rph/{n:03d}.xml"] if name=="word/document.xml" else src.read(name))
    return out.getvalue()

def _set(p,text):
    if p.runs:
        p.runs[0].text=text
        for r in p.runs[1:]:
            r.text=""
    else:
        p.add_run(text)

def _render(word,pages,timeout,converter=None):
    import fitz
    from web import rpt_word_master_remote
    pdf=(converter or rpt_word_master_remote.convert)(word,pages,timeout=timeout)
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=pages:
            raise ValueError("Unexpected PDF page count")
    return word,pdf

def render_pair(number,fields,converter=None):
    if type(number) is not int or number not in APPROVED:
        raise ValueError("Invalid lesson")
    parsed=parse_teacher_fields(fields)
    word=_rebuild("rph",number)
    if any(parsed[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:","_reflection")):
        from docx import Document
        d=Document(BytesIO(word))
        table=d.tables[0]
        if len(table.rows)!=2 or table.cell(0,1).text!="Maklumat Kelas":
            raise ValueError("Unexpected RPH header")
        header=table.cell(1,0).paragraphs
        if len(header)!=1 or not header[0].text.startswith("Kelas: "):
            raise ValueError("Unexpected RPH metadata row")
        day="_____"
        if parsed["Tarikh:"]:
            day=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")[datetime.strptime(parsed["Tarikh:"],"%d/%m/%Y").weekday()]
        meta=(f"Kelas: {parsed['Kelas:'] or '_____'} | Tarikh: {parsed['Tarikh:'] or '_____'} | "
              f"Hari: {day} | Masa: {parsed['Masa:'] or '_____'} | "
              f"Bil. Murid: {parsed['Bil. Murid:'] or '___'} | Tempoh: 60 minit")
        _set(header[0],meta)
        if parsed["_reflection"]:
            cell=d.tables[-1].rows[-1].cells[1]
            _set(cell.paragraphs[0],parsed["_reflection"])
            for p in list(cell.paragraphs)[1:]:
                p._p.getparent().remove(p._p)
        o=BytesIO()
        d.save(o)
        word=o.getvalue()
    return _render(word,1,28,converter)

class _UnexpectedTimetable(ValueError):
    pass


def _hide_rpt_sequence(document):
    """Remove display numbers only from the approved timetable cells."""
    rows = []
    headings = []
    for table in document.tables:
        heading = [cell.text for cell in table.rows[0].cells]
        if heading[:3] != ["Minggu / tarikh", "PdP / tema dan tajuk", "Standard Pembelajaran"]:
            continue
        title = table.rows[0].cells[1].paragraphs[0]
        if len(title.runs) != 1:
            raise _UnexpectedTimetable("Unexpected BM SJKC timetable heading")
        headings.append(title.runs[0])
        for row in table.rows[1:]:
            paragraph = row.cells[1].paragraphs[0]
            if len(paragraph.runs) != 1:
                raise _UnexpectedTimetable("Unexpected BM SJKC timetable formatting")
            run = paragraph.runs[0]
            match = re.fullmatch(r"([0-9]{3})\s+([0-9]+ minit)", run.text)
            if not match:
                raise _UnexpectedTimetable("Unexpected BM SJKC timetable row")
            rows.append((int(match[1]), run, match[2]))
    if tuple(number for number, _, _ in rows) != APPROVED:
        raise _UnexpectedTimetable("Unexpected BM SJKC timetable sequence")
    for run in headings:
        run.text = "Tema, tajuk dan tempoh"
    for _, run, duration in rows:
        run.text = duration


def render_rpt(identity=None,converter=None,*,_strict=False):
    from docx import Document

    source=_rebuild("rpt",1)
    d=Document(BytesIO(source))
    try:
        _hide_rpt_sequence(d)
    except _UnexpectedTimetable:
        if _strict:
            raise
        logging.getLogger("gunicorn.error").warning("KP2027_BM_SJKC_RPT_SEQUENCE_FALLBACK")
        if not identity:
            return _render(source,RPT_PAGES,50,converter)
    if identity:
        from docx.shared import Mm, Pt
        for p in d.paragraphs[:8]:
            if re.fullmatch(r"_{20,}",p.text.strip()) and identity.get("school"):
                _set(p,identity["school"])
                for r in p.runs:
                    r.font.size=Pt(10)
                break
        if identity.get("teacher") and identity["teacher"].casefold()!="cikgu":
            _set(d.tables[1].cell(0,1).paragraphs[0],identity["teacher"])
        if identity.get("logo"):
            p=d.tables[0].cell(0,0).paragraphs[0]
            _set(p,"")
            p.add_run().add_picture(BytesIO(identity["logo"]),height=Mm(22))
    o=BytesIO()
    d.save(o)
    return _render(o.getvalue(),RPT_PAGES,50,converter)

def check_production():
    """Synthetic render check; no user account or quota use."""
    if not enabled():
        return
    log=logging.getLogger("gunicorn.error")
    try:
        from web import rpt_word_master_remote
        rpt_word_master_remote.warmup(timeout=90)
        render_pair(1,{"teacher_class":"1 QA","teacher_students":"25"})
        render_rpt(_strict=True)
        log.info("KP2027_BM_SJKC_READY lessons=158 rpt_pages=40 WORD_OK PDF_OK RPT_NO_SEQUENCE")
    except Exception as exc:
        log.warning("KP2027_BM_SJKC_QA_FAILED %s",type(exc).__name__)
