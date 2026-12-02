"""Private, source-locked mainstream SK Y2/Y3 5P archive. Default denied."""
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json, os, re
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zipfile import ZipFile
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from web import rpt_word_master_remote
FLAG="CIKGULAJU_MATH_SK_Y23_5P_ENABLED"
PREFIX="rph-premium/matematik-sk/20261202/"
ARCHIVE=("tahun-2-3.zip",14570028,"7942dda909800a88eca42b9de004076ff9063b6264ff7863d1bf761b15d68f5f")
REGISTER=("register.json",288720,"9eb479d1270978ce0c04a8e05dbc4b396ccb9e74f76466b997cefbaf225b7abe")
IDS=frozenset(f"MT{y}-PDP-{n:03d}" for y in (2,3) for n in range(1,112))
# Separate explicit academic/delivery release approval required. Never populate from raw QA records.
APPROVED=frozenset({"MT2-PDP-001", "MT2-PDP-002", "MT2-PDP-003", "MT2-PDP-004", "MT2-PDP-005", "MT2-PDP-006", "MT2-PDP-007", "MT2-PDP-008", "MT2-PDP-009", "MT2-PDP-010"})  # internal pilot review; see audits/math_sk_y23_5p_batch01_review_20261202.md
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def is_released(year,lesson):
    return (os.getenv(FLAG,"0")=="1" and type(year) is int and year in (2,3)
            and isinstance(lesson,str) and lesson in IDS and lesson in APPROVED
            and lesson.startswith(f"MT{year}-PDP-"))
@lru_cache(maxsize=2)
def fetch_locked(spec):
    from web_v1_telegram_auth_routes import _config
    from web.pi_696_private_bundle import _settings
    base,key=_settings(_config())
    name,size,digest=spec
    headers={"apikey":key}
    if not key.startswith("sb_secret_"): headers["Authorization"]="Bearer "+key
    url=base+"/storage/v1/object/authenticated/cikgulaju-materials/"+PREFIX+name
    with build_opener(NoRedirect()).open(Request(url,headers=headers),timeout=30) as r:
        raw=r.read(size+1)
    if len(raw)!=size or sha256(raw).hexdigest()!=digest: raise ValueError("Archive lock mismatch")
    return raw
@lru_cache(maxsize=1)
def inventory():
    data=json.loads(fetch_locked(REGISTER))
    rows=data["records"]
    if (data["schema"]!="math-sk-y23-5p-archive-register-v2" or data["status"]!="QA_HOLD"
            or data["ready"] is not False or data["archive"]["sha256"]!=ARCHIVE[2]
            or len(rows)!=222 or {r["lesson_id"] for r in rows}!=IDS):
        raise ValueError("Register mismatch")
    for r in rows:
        lesson=r["lesson_id"]; year=int(lesson[2]); n=lesson[-3:]
        if (r["year"]!=year or r["ready"] is not False or r["single_a4"] is not True
                or r["single_table"] is not True or r["effective_sk_sp_parent_match"] is not True
                or r["effective_title_match"] is not True
                or not re.fullmatch(r"u[a-f0-9]{24}",r["native_unit"])
                or r["word_path"]!=f"Tahun_{year}/Word/Matematik_SK_T{year}_5P_{n}.docx"
                or r["pdf_path"]!=f"Tahun_{year}/PDF/Matematik_SK_T{year}_5P_{n}.pdf"):
            raise ValueError("Register row mismatch")
    return {r["lesson_id"]:r for r in rows}
def select_verified(year,unit,lesson):
    if not is_released(year,lesson): raise ValueError("Not released")
    row=inventory()[lesson]
    if unit!=row["native_unit"]: raise ValueError("Wrong unit")
    check_native_identity(row)
    return row

def check_native_identity(row):
    from web import native_telegram_sequence_rph_client as native
    year,unit,lesson=row["year"],row["native_unit"],row["lesson_id"]
    route,args=native._selection(year,"MATH",unit,lesson)
    if route!=native.SEQUENCE_ROUTE: raise ValueError("Wrong curriculum")
    got=native._read("math-sk-y23-5p-identity",args,route=route)
    if (got.get("available") is not True or (got.get("year"),got.get("subject"),got.get("unit"),got.get("token"))!=(year,"MATH",unit,lesson)
            or sorted({(str(s["sk"]),str(s["sp"])) for s in got["standards"]})!=sorted({tuple(s) for s in row["native_standards"]})
            or got.get("topic") not in row["native_title"]
            or native.verified_native_sequence_available(year,"MATH",unit,lesson) is not True):
        raise ValueError("Native source identity changed")
    return row
def locked_file(row,fmt):
    if fmt not in ("word","pdf"): raise ValueError("Wrong format")
    with ZipFile(BytesIO(fetch_locked(ARCHIVE))) as z:
        info=z.getinfo(row[fmt+"_path"])
        if not 1000<=info.file_size<=15*1024*1024: raise ValueError("Invalid file size")
        raw=z.read(info)
    if sha256(raw).hexdigest()!=row[fmt+"_sha256"]: raise ValueError("File lock mismatch")
    return raw
def personalized_word(raw,teacher):
    from docx import Document
    doc=Document(BytesIO(raw))
    parsed=parse_teacher_fields(teacher)
    if len(doc.tables)!=1 or len(doc.tables[0].columns)!=3: raise ValueError("Wrong layout")
    table=doc.tables[0]
    fields=table.cell(0,0).paragraphs
    labels=("Kelas","Tarikh","Hari","Masa","Bilangan Murid")
    if tuple(p.text.rstrip("\t") for p in fields)!=labels or any(len(p.runs)!=2 for p in fields):
        raise ValueError("Unexpected metadata panel")
    date=parsed["Tarikh:"]
    day=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")[datetime.strptime(date,"%d/%m/%Y").weekday()] if date else ""
    for p,value in zip(fields,(parsed["Kelas:"],date,day,parsed["Masa:"],parsed["Bil. Murid:"])):
        p.runs[-1].text=value
    if parsed["_reflection_mode"]=="manual":
        row=table.rows[-1]
        if row.cells[0].text!="Refleksi": raise ValueError("Unexpected reflection")
        ps=row.cells[1].paragraphs
        if not ps or not ps[0].runs: raise ValueError("Unexpected reflection runs")
        ps[0].runs[0].text=parsed["_reflection"]
        for run in ps[0].runs[1:]: run.text=""
        for p in ps[1:]: p._element.getparent().remove(p._element)
    out=BytesIO();doc.save(out);return out.getvalue()
def render_published(row,fmt,teacher):
    if not is_released(row["year"],row["lesson_id"]) or row!=inventory()[row["lesson_id"]]:
        raise ValueError("Not released")
    parsed=parse_teacher_fields(teacher)
    raw=locked_file(row,"word")
    has_fields=any(parsed[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:","_reflection"))
    if not has_fields:
        return raw if fmt=="word" else locked_file(row,fmt)
    word=personalized_word(raw,teacher)
    if fmt=="word": return word
    if fmt=="pdf":
        # Same personalized Word master; fail closed on converter or page mismatch.
        return rpt_word_master_remote.convert(word,1)
    raise ValueError("Wrong format")


def check_storage_integrity():
    """Read-only exact-object and individual-file verification. No release changes."""
    rows=inventory()
    with ZipFile(BytesIO(fetch_locked(ARCHIVE))) as z:
        for row in rows.values():
            for fmt in ("word","pdf"):
                info=z.getinfo(row[fmt+"_path"])
                if not 1000<=info.file_size<=15*1024*1024:
                    raise ValueError("Invalid file size")
                if sha256(z.read(info)).hexdigest()!=row[fmt+"_sha256"]:
                    raise ValueError("File lock mismatch")
    return len(rows)

def check_production():
    """Run once in a background startup probe, never charge or activate lessons."""
    import logging
    logger=logging.getLogger("gunicorn.error")
    try:
        count=check_storage_integrity()
        logger.info("MATH_SK_Y23_5P_STORAGE_VERIFIED %s lessons %s documents",count,count*2)
    except Exception as exc:
        logger.warning("MATH_SK_Y23_5P_STORAGE_PENDING %s",type(exc).__name__)
        return
    try:
        for lesson in ("MT2-PDP-001","MT2-PDP-089","MT3-PDP-009","MT3-PDP-025"):
            check_native_identity(inventory()[lesson])
        logger.info("MATH_SK_Y23_5P_NATIVE_IDENTITY_VERIFIED 4 samples")
    except Exception as exc:
        logger.warning("MATH_SK_Y23_5P_NATIVE_IDENTITY_PENDING %s",type(exc).__name__)


def check_pilot_conversion():
    """Internal synthetic preflight, independent of the customer release flag.

    Uses the existing immutable masters and the same personalization/converter
    path as delivery. Does not invoke a download route, consume quota or alter
    approved IDs. The service stays fail-closed on any exception.
    """
    import logging
    from docx import Document
    import fitz
    logger=logging.getLogger("gunicorn.error")
    teacher={"teacher_class":"2 QA", "teacher_date":"2027-02-01",
             "teacher_start":"08:00", "teacher_end":"09:00",
             "teacher_students":"29", "reflection_mode":"manual",
             "reflection":"Semakan sintetik RPH."}
    try:
        rows=inventory()
        rpt_word_master_remote.warmup()
        for lesson in ("MT2-PDP-001","MT2-PDP-010"):
            if lesson not in APPROVED:
                raise ValueError("Pilot approval missing")
            row=rows[lesson]
            check_native_identity(row)
            word=personalized_word(locked_file(row,"word"),teacher)
            doc=Document(BytesIO(word))
            fields=doc.tables[0].cell(0,0).text
            for value in ("2 QA","01/02/2027","08:00","09:00","29"):
                if value not in fields:
                    raise ValueError("Personalized field missing")
            if teacher["reflection"] not in doc.tables[0].rows[-1].cells[1].text:
                raise ValueError("Personalized reflection missing")
            pdf=rpt_word_master_remote.convert(word,1)
            with fitz.open(stream=pdf,filetype="pdf") as parsed:
                if len(parsed)!=1:
                    raise ValueError("Pilot pagination mismatch")
                text=" ".join(parsed[0].get_text().split())
                for value in ("2 QA","01/02/2027","08:00","09:00","29",teacher["reflection"]):
                    if value not in text:
                        raise ValueError("Converted field missing")
            logger.info("MATH_SK_Y2_5P_PILOT_CONVERTER_PASS %s",lesson)
        logger.info("MATH_SK_Y2_5P_PILOT_CONVERTER_VERIFIED 2 samples; synthetic only")
        return True
    except Exception as exc:
        logger.warning("MATH_SK_Y2_5P_PILOT_CONVERTER_PENDING %s",type(exc).__name__)
        return False
