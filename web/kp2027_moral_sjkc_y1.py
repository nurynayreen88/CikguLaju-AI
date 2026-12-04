"""Default-disabled Moral SJKC delivery adapter; uses the same QA-tested Word masters."""
from functools import lru_cache
from io import BytesIO
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from web import rpt_word_master_remote

FLAG="CIKGULAJU_KP2027_MORAL_SJKC_Y1_ENABLED"
RPT_FLAG="CIKGULAJU_KP2027_MORAL_SJKC_Y1_RPT_ENABLED"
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
    pdf=(converter or rpt_word_master_remote.convert)(word,1,timeout=28)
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
