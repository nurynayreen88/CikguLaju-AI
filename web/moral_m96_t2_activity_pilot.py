"""Default-off, four-record activity pilot for ordinary Moral SK Year 2 Web."""
import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path

FLAG = "CIKGULAJU_MORAL_T2_U1_ACTIVITY_PILOT"
SESSIONS = {1, 2, 3, 5}
PAYLOAD = Path(__file__).with_suffix(".json")


@lru_cache(maxsize=1)
def _data():
    rows = json.loads(PAYLOAD.read_text(encoding="utf-8"))
    if set(rows) != {str(n) for n in SESSIONS}:
        raise ValueError("Wrong Moral pilot cohort")
    for row in rows.values():
        activities = row["activities"]
        if len(activities) != 3 or any(len(a) != 3 or any(not x for x in a) for a in activities):
            raise ValueError("Moral pilot needs three activities with two steps")
    return rows


def apply(doc, plan, selection):
    """On mismatch, leave the verified native activity unchanged."""
    if (
        os.environ.get(FLAG) != "1"
        or selection.get("year") != 2
        or selection.get("lesson") not in SESSIONS
        or selection.get("subject") != "MORAL"
        or selection.get("source") != "existing-standalone-rph"
        or selection.get("source_variant") != "moral-rpt-2027"
        or selection.get("selection") != f"m96-2-{selection['lesson']:03d}"
    ):
        return False
    from web.moral_rpt_rph_source import BASE
    row = _data()[str(selection["lesson"])]
    if row["path"] != plan["path"] or not plan["unit"].startswith("Unit 01"):
        return False
    original = (BASE / plan["path"]).read_bytes()
    pin = hashlib.sha1(f"blob {len(original)}\x00".encode() + original).hexdigest()
    if pin != row["blob"] or re.findall(r"(?<![\d.])\d+\.\d+(?![\d.])", plan["fields"]["STANDARD PEMBELAJARAN"]) != row["sp"]:
        return False
    if len(doc.tables) != 4:
        return False
    table = doc.tables[2]
    if len(table.rows) != 4 or any(len(r.cells) != 3 for r in table.rows):
        return False
    if [r.cells[0].text.strip() for r in table.rows] != ["Fasa", "Set Induksi", "Aktiviti Utama", "Penutup"]:
        return False
    body = table.cell(2, 1)
    if len(body.paragraphs) != 1 or not body.paragraphs[0].runs or body._tc.xpath(".//w:drawing|.//w:hyperlink|.//w:object|.//w:pict"):
        return False
    if re.findall(r"(?m)^Aktiviti\s+([0-9])\b", body.text) != ["1", "2"]:
        return False
    p = body.paragraphs[0]
    from copy import deepcopy
    style = deepcopy(p.runs[0]._r.rPr)
    for run in p.runs:
        p._p.remove(run._r)
    for index, (title, first, second) in enumerate(row["activities"], 1):
        for j, value in enumerate((f"Aktiviti {index}: {title}", f"1. {first}", f"2. {second}")):
            r = p.add_run(("" if (index,j) == (1,0) else "\n") + value)
            if style is not None:
                r._r.append(deepcopy(style))
            r.bold = j == 0
    return True
