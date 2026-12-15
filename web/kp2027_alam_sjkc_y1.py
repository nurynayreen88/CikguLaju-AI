"""Independent default-off textbook Alam dan Manusia SJKC adapter, loaded only on use."""
from functools import lru_cache
from io import BytesIO
import os
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from web import rpt_word_master_remote

FLAG="CIKGULAJU_KP2027_ALAM_SJKC_Y1_ENABLED"
RPT_FLAG="CIKGULAJU_KP2027_ALAM_SJKC_Y1_RPT_ENABLED"
ORDER_FLAG="CIKGULAJU_RPH_ORDER_KP2027_ALAM_SJKC"
BM_LAYOUT_FLAG="CIKGULAJU_RPH_BM_LAYOUT_KP2027_ALAM_SJKC"
CODE="alam_sjkc"
LABEL="Alam dan Manusia SJKC"
FILENAME="CIKGULAJU_KP2027_ALAM_SJKC_T1_RPT"
APPROVED=tuple(range(1,94))
RPT_PAGES=12

def word_builder():
    from tools import build_kp2027_alam_sjkc_y1
    return build_kp2027_alam_sjkc_y1

@lru_cache(maxsize=1)
def inventory():
    rows=word_builder().inventory()
    if tuple(r["number"] for r in rows)!=APPROVED:
        raise ValueError("Unexpected Alam dan Manusia SJKC lesson inventory")
    return {r["number"]:r for r in rows}

def public_items(rows):
    return [{"no":n,"unit":"Tema "+r["standards"][0]["code"].split(".")[0]+": "+r["theme"],"tajuk":r["title"],
             "sp":r["standards"][0]["code"]} for n,r in sorted(rows.items())]

def _render_word(number,fields):
    if type(number) is not int or number not in APPROVED:
        raise ValueError("Invalid lesson")
    b=word_builder()
    row=inventory()[number]
    parsed=parse_teacher_fields(fields)
    teacher={"Kelas":parsed["Kelas:"],"Tarikh":parsed["Tarikh:"],
        "Masa":parsed["Masa:"],"Bil. Murid":parsed["Bil. Murid:"],
        "Refleksi":parsed["_reflection"]}
    out=BytesIO()
    b.rph_word(row,out,teacher)
    word=out.getvalue()
    bm_layout=os.getenv(BM_LAYOUT_FLAG)=="1"
    if bm_layout:
        from web.kp2027_alam_sjkc_bm_layout import word_master
        word=word_master(word,row,parsed)
    elif os.getenv(ORDER_FLAG)=="1":
        from web.kp2027_alam_sjkc_house_order import group_word_master
        word=group_word_master(word)
    return word, row, teacher, bm_layout

def render_word(number,fields):
    return _render_word(number,fields)[0]

def render_pair(number,fields,converter=None):
    word,row,teacher,bm_layout=_render_word(number,fields)
    b=word_builder()
    pdf=(converter or rpt_word_master_remote.convert)(word,1,timeout=28)
    if bm_layout:
        b.check_pdf(pdf,[row],bm_layout=True)
    else:
        b.check_pdf(pdf,[row])
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as d:
        text=b.norm(d[0].get_text())
        auto=("Bilangan murid belum menguasai: ______" if bm_layout else b.default_reflection(row))
        if not teacher.get("Refleksi") and b.norm(auto) not in text:
            raise ValueError("Criterion-specific reflection missing")
        for key,val in teacher.items():
            if val and b.norm(val) not in text:
                raise ValueError("Teacher field missing: "+key)
    return word,pdf

def render_rpt(identity=None,converter=None):
    b=word_builder()
    rows=list(inventory().values())
    out=BytesIO()
    b.rpt_word(rows,out,identity)
    word=out.getvalue()
    pdf=(converter or rpt_word_master_remote.convert)(word,RPT_PAGES,timeout=45)
    if b.check_pdf(pdf,rows,rpt=True)!=RPT_PAGES:
        raise ValueError("RPT pagination changed")
    return word,pdf


def check_production():
    """Opt-in synthetic converter checks, never access accounts or debit quota."""
    import logging
    log=logging.getLogger("gunicorn.error")
    try:
        rows=inventory()
        rpt_word_master_remote.warmup(timeout=90)
        fields={"teacher_class":"1 QA","teacher_date":"2027-01-04",
            "teacher_start":"08:00","teacher_end":"08:30","teacher_students":"25",
            "reflection_mode":"manual","reflection":"Refleksi ujian."}
        for n in (1,21,40,65,93):
            word,pdf=render_pair(n,fields)
            log.info("KP2027_ALAM_SJKC_RPH_PASS lesson=%03d",n)
        word,pdf=render_rpt({"school":"SJKC Ujian","teacher":"Guru Ujian"})
        import fitz
        with fitz.open(stream=pdf,filetype="pdf") as doc:
            cover=word_builder().norm(doc[0].get_text())
            if not all(v in cover for v in ("SJKC Ujian","Guru Ujian")):
                raise ValueError("Personalized cover missing")
        log.info("KP2027_ALAM_SJKC_REAL_QA_OK lessons=%d samples=5 rpt_pages=%d",len(rows),RPT_PAGES)
    except Exception as exc:
        log.warning("KP2027_ALAM_SJKC_REAL_QA_FAILED type=%s",type(exc).__name__)
