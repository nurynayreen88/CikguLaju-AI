"""Reproduce the active ordinary Sains SK catalogue, without accounts or writes."""
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from collections import defaultdict

p = Path(sys.argv[1]).resolve()
commit = sys.argv[2]
assert subprocess.check_output(["git", "-C", str(p), "rev-parse", "HEAD"], text=True).strip() == commit
sys.path.insert(0, str(p))
from web.sains_unit_awal import add_opening_units

original = p / "CikguLaju_Curriculum_Master_v25_68_SCIENCE_MATH_UPLOAD_READY.db"
new = p / "CikguLaju_Curriculum_Master_v25_70_SCIENCE_SEQUENCE_REPAIRED.db"
if new.is_file():
    source = new
elif original.is_file():
    source = original
else:
    source = Path("/tmp/y4-science-curriculum.db")
    with source.open("wb") as dest:
        for n in ("00", "01", "02"):
            with Path(f"{original}.part{n}").open("rb") as file:
                while block := file.read(1024*1024):
                    dest.write(block)

with sqlite3.connect(source.as_uri()+"?mode=ro", uri=True) as cx:
    assert cx.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    cx.row_factory = sqlite3.Row
    raw = [
        dict(row)
        for row in cx.execute("""
            SELECT id, unit_code, unit_title, theme, pdp_sequence_code, source_sequence_no,
                   pdp_title, sk_code, sp_code, textbook_ref, activitybook_ref, verification_status
            FROM verified_pdp_sequence WHERE year_label=? AND subject=?
                AND COALESCE(pdp_sequence_code,'')<>''
                AND COALESCE(verification_status,'') NOT IN ('REJECT_NON_SK','SOURCE_NONCORE','REJECTED')
            ORDER BY COALESCE(source_sequence_no,9999), id
        """, ("Tahun 4", "Sains"))
    ]
assert raw
rows = add_opening_units(4,raw)

def clean(x):
    return str(x or "").strip()

units = []
for row in rows:
    code, title = clean(row.get("unit_code")), clean(row.get("unit_title"))
    if not title:
        code, title = "", clean(row.get("theme"))
    if title and len(code) <= 80 and len(title) <= 250 and (code, title) not in units:
        units.append((code,title))

total=0
skills=set()
for unit_code, title in units:
    groups=defaultdict(list)
    for row in rows:
        rcode,rtitle=clean(row.get("unit_code")),clean(row.get("unit_title"))
        identity=clean(row.get("pdp_sequence_code"))
        if ((rcode,rtitle)==(unit_code,title) or
            (not unit_code and not rtitle and clean(row.get("theme"))==title)) and identity:
            groups[identity].append(row)
    token="u"+hashlib.sha256((unit_code+"\0"+title).encode()).hexdigest()[:24]
    print("S4U "+json.dumps(dict(unit=title,code=unit_code,token=token),ensure_ascii=False))
    for key,records in groups.items():
        a=records[0]
        pairs=sorted({(clean(x.get("sk_code")),clean(x.get("sp_code"))) for x in records})
        if len(key)>100 or any(ord(c)<32 for c in key) or not any(sk and sp for sk,sp in pairs):
            continue
        total+=1
        skills.update(sp for sk,sp in pairs if sk and sp)
        print("S4P "+json.dumps(dict(id=key,unit=title,unit_token=token,
            number=a.get("source_sequence_no"),title=clean(a.get("pdp_title")) or key,
            pairs=pairs,bt=list(dict.fromkeys(clean(x.get("textbook_ref")) for x in records if clean(x.get("textbook_ref")))),
            opening=bool(a.get("_sains_opening_lesson"))),ensure_ascii=False,separators=(",",":")))
print("S4SUM "+json.dumps(dict(raw_ids=len({x["pdp_sequence_code"] for x in raw}),
    native_ids=total, standards=len(skills), commit=commit)))
