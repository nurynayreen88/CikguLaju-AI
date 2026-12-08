"""Default-disabled Moral SJKC delivery adapter; uses the same QA-tested Word masters."""
from functools import lru_cache
from io import BytesIO
import os
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from web import rpt_word_master_remote

FLAG="CIKGULAJU_KP2027_MORAL_SJKC_Y1_ENABLED"
RPT_FLAG="CIKGULAJU_KP2027_MORAL_SJKC_Y1_RPT_ENABLED"
ORDER_FLAG="CIKGULAJU_RPH_ORDER_KP2027_MORAL_SJKC"
BM_LAYOUT_FLAG="CIKGULAJU_RPH_BM_LAYOUT_KP2027_MORAL_SJKC"
CODE="moral_sjkc"
LABEL="Pendidikan Moral SJKC"
FILENAME="CIKGULAJU_KP2027_MORAL_SJKC_T1_RPT"
APPROVED=tuple(range(1,114))
RPT_PAGES=13

def word_builder():
    # Import document dependencies only when this edition is actually used.
    from tools import build_kp2027_moral_sjkc_y1_v2
    return build_kp2027_moral_sjkc_y1_v2

@lru_cache(maxsize=1)
def inventory():
    builder=word_builder()
    rows=builder.inventory()
    if tuple(row["number"] for row in rows)!=APPROVED:
        raise ValueError("Unexpected Moral SJKC inventory")
    return {row["number"]:row for row in rows}

def public_items(rows):
    return [{"no":n,"unit":row["theme"]+" — "+row["topic"],
             "tajuk":row["title"],"sp":row["learning_standard"]["code"]}
            for n,row in sorted(rows.items())]

def house_word_master(source):
    from docx import Document
    from tools.build_kp2027_moral_y1_rph_candidates import _split_house_order
    from web.rph_black_type import apply
    doc=Document(BytesIO(source))
    if len(doc.tables)!=1 or [row.cells[0].text for row in doc.tables[0].rows[-1:]]!=["Refleksi"]:
        raise ValueError("Unexpected Moral SJKC RPH structure")
    _split_house_order(doc,doc.tables[0])
    apply(doc)
    result=BytesIO()
    doc.save(result)
    return result.getvalue()


def render_pair(number,fields,converter=None):
    builder=word_builder()
    if type(number) is not int or number not in APPROVED:
        raise ValueError("Invalid lesson")
    row=inventory()[number]
    parsed=parse_teacher_fields(fields)
    teacher={"Kelas":parsed["Kelas:"],"Tarikh":parsed["Tarikh:"],
        "Masa":parsed["Masa:"],"Bil. Murid":parsed["Bil. Murid:"],
        "Refleksi":parsed["_reflection"]}
    out=BytesIO()
    builder.rph_word(row,out,teacher)
    word=out.getvalue()
    bm_layout=os.getenv(BM_LAYOUT_FLAG)=="1"
    if bm_layout:
        from web.kp2027_moral_sjkc_bm_layout import word_master
        word=word_master(word,row,parsed)
    elif os.getenv(ORDER_FLAG)=="1":
        word=house_word_master(word)
    pdf=(converter or rpt_word_master_remote.convert)(word,1,timeout=28)
    if bm_layout:
        builder.verify_rph(pdf,row,bm_layout=True)
    else:
        builder.verify_rph(pdf,row)
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as d:
        text=builder.pdf_layout_text(d[0].get_text())
        for key,val in teacher.items():
            if val and builder.pdf_layout_text(val) not in text:
                raise ValueError("Teacher field missing: "+key)
    return word,pdf

def render_rpt(identity=None,converter=None):
    builder=word_builder()
    rows=list(inventory().values())
    out=BytesIO()
    builder.rpt_word(rows,out,identity)
    word=out.getvalue()
    pdf=(converter or rpt_word_master_remote.convert)(word,RPT_PAGES,timeout=45)
    if builder.verify_rpt(pdf,rows)!=RPT_PAGES:
        raise ValueError("RPT pagination changed")
    return word,pdf


def check_production():
    """Opt-in synthetic production check, no session or quota mutation."""
    import logging
    log=logging.getLogger("gunicorn.error")
    try:
        rows=inventory()
        rpt_word_master_remote.warmup(timeout=90)
        fields={"teacher_class":"1 QA","teacher_date":"2027-01-04",
            "teacher_start":"08:00","teacher_end":"08:30","teacher_students":"25",
            "reflection_mode":"manual","reflection":"Refleksi ujian."}
        for n in (1,18,42,76,113):
            word,pdf=render_pair(n,fields)
            log.info("KP2027_MORAL_SJKC_RPH_PASS lesson=%03d",n)
        word,pdf=render_rpt()
        log.info("KP2027_MORAL_SJKC_REAL_QA_OK lessons=%d samples=5 rpt_pages=%d",len(rows),RPT_PAGES)
    except Exception as exc:
        log.warning("KP2027_MORAL_SJKC_REAL_QA_FAILED type=%s",type(exc).__name__)
