"""Exact source selection for private Mathematics 5P candidates.
Not registered in the production launcher; never approves a lesson.
"""
import re
import json
from pathlib import Path
from web import native_telegram_sequence_rph_client as native
from web.math_sk_5p_batch_expansion import NEW_IDS, record_for, UNIT_NAMES

from web import math_sk_5p_hour_batch as hour_batch

BANK=Path(__file__).resolve().parents[1]/"audits/rph_5p_math_sk_t4_batch01_20261130.json"

def norm(text):
    return " ".join(str(text).split()).casefold()

def select_candidate(year,subject,unit,lesson):
    if type(year) is not int or year!=4 or subject!="MATH":
        raise ValueError("Unsupported candidate scope")
    if not isinstance(unit,str) or not re.fullmatch(r"m[a-f0-9]{24}",unit):
        raise ValueError("Wrong native Mathematics unit")
    if not isinstance(lesson,str) or not re.fullmatch(r"SK27-MATH-Y4-L[0-9]{3}",lesson):
        raise ValueError("Wrong native Mathematics lesson")
    if lesson in hour_batch.HOUR_IDS:
        record=hour_batch.record_for(lesson)
    elif lesson in NEW_IDS:
        record=record_for(lesson)
    else:
        bank=json.loads(BANK.read_text(encoding="utf-8"))
        matches=[r for r in bank["records"] if r["lesson_id"]==lesson]
        if len(matches)!=1 or bank["status"]!="QA_HOLD":
            raise ValueError("No unique candidate")
        record=matches[0]
    if record["ready"] is not False or record["year"]!=year or record["curriculum"]!="KSSR SK":
        raise ValueError("Invalid candidate status")
    route,args=native._selection(year,subject,unit,lesson)
    if route!=native.MATH_SK_2027_ROUTE:
        raise ValueError("Wrong curriculum route")
    row=native._read("worksheet-identity",args,route=route)
    expected_unit=UNIT_NAMES[record["sp_codes"][0][0]]
    if not isinstance(row,dict) or row.get("available") is not True or (
        row.get("year"),row.get("subject"),row.get("unit"),row.get("token")
    )!=(year,subject,args["unit"],lesson):
        raise ValueError("Native selection mismatch")
    if norm(row.get("topic"))!=norm(record["title"]) or norm(row.get("unit_title"))!=norm(expected_unit):
        raise ValueError("Native topic or unit drift")
    pairs={(str(s["sk"]).strip(),str(s["sp"]).strip()) for s in row["standards"]}
    expected={(sp.rsplit(".",1)[0],sp) for sp in record["sp_codes"]}
    if pairs!=expected:
        raise ValueError("Native standard drift")
    if native.verified_native_sequence_available(year,subject,unit,lesson) is not True:
        raise ValueError("Ordinary RPH unavailable")
    return record
