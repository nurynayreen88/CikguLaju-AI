"""Private identity gate for Mathematics SK Years 5–6; no release approval."""
import re
from web import native_telegram_sequence_rph_client as native
from web.math_sk_5p_y56_private import candidate

UNITS={1:"Nombor bulat dan operasi",2:"Pecahan, perpuluhan dan peratus",3:"Wang",4:"Masa dan waktu",5:"Ukuran dan sukatan",6:"Ruang",7:"Koordinat, nisbah dan kadaran",8:"Pengurusan data"}
def norm(s): return " ".join(str(s).split()).casefold()

def select_private(year,subject,unit,lesson):
    if type(year) is not int or year not in (5,6) or subject!="MATH":
        raise ValueError("Wrong scope")
    if not isinstance(unit,str) or not re.fullmatch(r"m[a-f0-9]{24}",unit):
        raise ValueError("Wrong native unit")
    if not isinstance(lesson,str) or not re.fullmatch(rf"SK27-MATH-Y{year}-L(?:00[1-9]|0[1-9][0-9]|10[0-9]|11[0-7])",lesson):
        raise ValueError("Wrong lesson")
    source,_,item=candidate(lesson)
    route,args=native._selection(year,subject,unit,lesson)
    if route!=native.MATH_SK_2027_ROUTE: raise ValueError("Wrong route")
    row=native._read("worksheet-identity",args,route=route)
    if not isinstance(row,dict) or row.get("available") is not True or (row.get("year"),row.get("subject"),row.get("unit"),row.get("token"))!=(year,subject,args["unit"],lesson):
        raise ValueError("Identity mismatch")
    number=int(item["sp_codes"][0].split(".")[0])
    name="Pengurusan data dan kebolehjadian" if (year,number)==(6,8) else UNITS[number]
    if norm(row.get("topic"))!=norm(item["title"]) or norm(row.get("unit_title"))!=norm(name):
        raise ValueError("Native title mismatch")
    pairs={(str(s["sk"]).strip(),str(s["sp"]).strip()) for s in row["standards"]}
    if pairs!={(source["sk"].split()[0],sp) for sp in item["sp_codes"]}:
        raise ValueError("Native standards mismatch")
    if native.verified_native_sequence_available(year,subject,unit,lesson) is not True:
        raise ValueError("Ordinary RPH unavailable")
    return item
