"""Read-only exact v26 catalogue extract for mainstream SK Maths Y2/Y3."""
import json, sqlite3, re, hashlib
from collections import defaultdict
from pathlib import Path
from tools.bm_native_v26_navigation_audit import database
tmp, path = database()
try:
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as conn:
        conn.row_factory=sqlite3.Row
        cols=[r[1] for r in conn.execute("PRAGMA table_info(verified_pdp_sequence)")]
        print("SOURCE_COLUMNS",cols,flush=True)
        if "pdp_sequence_code" not in cols:
            raise ValueError("Expected source ID missing")
        fields=[c for c in cols if re.search(r"year|subject|curriculum|school|pdp_sequence|pdp_title|unit_code|unit_title|sk_code|sp_code|duration|minute|masa|time|period|skill_metadata|textbook_ref|source_sequence",c,re.I)]
        quoted=", ".join('"'+c.replace('"','""')+'"' for c in fields)
        rows=[dict(r) for r in conn.execute(f"SELECT {quoted} FROM verified_pdp_sequence WHERE pdp_sequence_code LIKE ? OR pdp_sequence_code LIKE ?",("MT2-PDP-%","MT3-PDP-%"))]
    grouped=defaultdict(list)
    for row in rows:
        grouped[row["pdp_sequence_code"]].append(row)
    expected={f"MT{y}-PDP-{n:03d}" for y in (2,3) for n in range(1,112)}
    if set(grouped)!=expected:
        raise ValueError("Catalogue mismatch: "+str(sorted(expected-set(grouped)))+" extra "+str(sorted(set(grouped)-expected)))
    records=[]
    for key, items in sorted(grouped.items()):
        duration_fields={c:sorted({str(r[c]) for r in items if r[c] not in (None,"")}) for c in fields if re.search(r"duration|minute|masa|time|period",c,re.I)}
        pairs=sorted({(str(r.get("sk_code","")),str(r.get("sp_code",""))) for r in items})
        record={"lesson_id":key,"source_rows":items,"duration_fields":duration_fields,"standards":pairs,"ready":False}
        records.append(record)
        print("SOURCE_DURATION",key,json.dumps(duration_fields,ensure_ascii=False),flush=True)
    output={"schema":"math-sk-y23-source-extract-v1","status":"QA_HOLD","source_manifest":json.loads(Path("v26_00_manifest.json").read_text())["sha256"],"source_columns":cols,"records":records}
    Path("math-y23-duration-source.json").write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
    print("SOURCE_EXTRACT_COUNT",len(records),flush=True)
finally:
    tmp.cleanup()
