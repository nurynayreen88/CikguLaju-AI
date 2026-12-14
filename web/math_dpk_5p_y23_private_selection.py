"""Exact DPK selector; no fallback to SK or DLP sources, no approval."""
import re
from web import native_telegram_sequence_rph_client as native
from web.math_dpk_5p_y23_private import candidate
def norm(s): return " ".join(str(s).split()).casefold()
def select_private(year,subject,unit,lesson):
    if type(year) is not int or year not in (2,3) or subject!="MATH_DPK3":
        raise ValueError("Wrong DPK scope")
    if not isinstance(unit,str) or not re.fullmatch(r"d[a-f0-9]{24}",unit):
        raise ValueError("Wrong DPK token")
    if not isinstance(lesson,str) or not re.fullmatch(rf"SK27-DPK3-MATH-Y{year}-L(?:00[1-9]|0[1-9][0-9]|10[0-9]|11[0-7])",lesson):
        raise ValueError("Wrong DPK lesson")
    _,_,item=candidate(lesson)
    route,args=native._selection(year,subject,unit,lesson)
    if route!=native.MATH_SK_DPK_2027_ROUTE: raise ValueError("Wrong DPK route")
    row=native._read("worksheet-identity",args,route=route)
    if not isinstance(row,dict) or row.get("available") is not True or (row.get("year"),row.get("subject"),row.get("unit"),row.get("token"))!=(year,"MATH",args["unit"],lesson):
        raise ValueError("Identity mismatch")
    if norm(row.get("topic"))!=norm(item["title"]) or norm(row.get("unit_title"))!=norm(item["unit_title"]):
        raise ValueError("Native title mismatch")
    pairs={(str(s["sk"]).strip(),str(s["sp"]).strip()) for s in row["standards"]}
    if pairs!=set(item["sk_sp_pairs"]): raise ValueError("Native standards mismatch")
    if native.verified_native_sequence_available(year,subject,unit,lesson) is not True:
        raise ValueError("Ordinary RPH unavailable")
    return item
