"""Independent default-off textbook PJ SJKC adapter, loaded only on use."""
from functools import lru_cache
from io import BytesIO
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from web import rpt_word_master_remote

FLAG="CIKGULAJU_KP2027_PJ_SJKC_Y1_ENABLED"
RPT_FLAG="CIKGULAJU_KP2027_PJ_SJKC_Y1_RPT_ENABLED"
CODE="pj_sjkc"
LABEL="Pendidikan Jasmani SJKC"
FILENAME="CIKGULAJU_KP2027_PJ_SJKC_T1_RPT"
APPROVED=tuple(range(1,65))
RPT_PAGES=13

def word_builder():
    from tools import build_kp2027_pj_sjkc_y1
    return build_kp2027_pj_sjkc_y1

@lru_cache(maxsize=1)
def inventory():
    rows=word_builder().inventory()
    if tuple(r["number"] for r in rows)!=APPROVED:
        raise ValueError("Unexpected PJ SJKC lesson inventory")
    return {r["number"]:r for r in rows}

def public_items(rows):
    return [{"no":n,"unit":r["subfield"],"tajuk":r["title"],
             "sp":r["standards"][0]["code"]} for n,r in sorted(rows.items())]

def render_pair(number,fields,converter=None):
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
    pdf=(converter or rpt_word_master_remote.convert)(word,1,timeout=28)
    b.check_pdf(pdf,[row])
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as d:
        text=b.norm(d[0].get_text())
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
