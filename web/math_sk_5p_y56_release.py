"""Fail-closed publication gate for Year 5/6. Initially no approved lessons."""
import os
import json
import hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FLAG="CIKGULAJU_MATH_SK_Y56_5P_ENABLED"
MANIFEST=ROOT/"audits/math_sk_y5_y6_5p_release_manifest_20261130.json"
def fingerprint(source,companion,item):
    raw=json.dumps({"source":source,"phases":companion["phases"],"teacher_evidence":item["teacher_evidence"]},ensure_ascii=False,sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()

def _manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))

def is_released(year,lesson):
    if os.getenv(FLAG,"0")!="1" or type(year) is not int or year not in (5,6) or not isinstance(lesson,str):
        return False
    try:
        data=_manifest()
        if data["schema"]!="math-sk-y56-5p-release-v1" or data["status"]!="APPROVED":
            return False
        rows=[r for r in data["records"] if r["lesson_id"]==lesson]
        if len(rows)!=1: return False
        row=rows[0]
        if row["year"]!=year or not all(row[k] is True for k in ("academic_review","print_review","native_authenticated_review","approved")):
            return False
        from web.math_sk_5p_y56_private import revised_candidate
        source,c,item=revised_candidate(lesson)
        return item["year"]==year and row["fingerprint"]==fingerprint(source,c,item)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return False
