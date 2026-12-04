"""Read-only exact native catalogue extract, mainstream SK Maths Y2/Y3."""
import json, re
from pathlib import Path
from tools.bm_native_v26_navigation_audit import database
from tools import run_telegram_with_curriculum_api as live
from web import telegram_verified_sequence_rph_bridge as bridge
tmp,path=database()
runtime=live.telegram_runtime
try:
    runtime.DB_PATH=str(path)
    runtime.CIKGULAJU_DB_V2600_ACTIVE=True
    records=[]
    for year in (2,3):
        rows,units=bridge._source(runtime,year,"MATH",for_rph=False)
        groups={}
        for unit in bridge._unit_catalog(units):
            for key,items in bridge._available_groups(rows,unit,year,"MATH").items():
                if key in groups: raise ValueError("Duplicate lesson "+key)
                groups[key]=(unit,items)
        expected={f"MT{year}-PDP-{n:03d}" for n in range(1,112)}
        if set(groups)!=expected: raise ValueError("Catalogue inventory mismatch")
        for key,(unit,items) in sorted(groups.items()):
            fields=set().union(*(r.keys() for r in items))
            duration={c:sorted({str(r.get(c)) for r in items if r.get(c) not in (None,"")}) for c in sorted(fields) if re.search(r"duration|minute|masa|time|period",c,re.I)}
            metadata={c:sorted({str(r.get(c)) for r in items if r.get(c) not in (None,"")}) for c in sorted(fields) if c in ("notes","skill_metadata","source_kind","textbook_ref","pdp_title")}
            record={"lesson_id":key,"year":year,"unit":unit["value"],"unit_title":unit["_unit_title"],"standards":sorted({(str(r.get("sk_code","")),str(r.get("sp_code",""))) for r in items}),"duration_fields":duration,"source_metadata":metadata,"ready":False}
            records.append(record)
            print("SOURCE_DURATION",key,json.dumps(duration,ensure_ascii=False),flush=True)
    output={"schema":"math-sk-y23-source-extract-v1","status":"QA_HOLD","source_manifest":json.loads(Path("v26_00_manifest.json").read_text())["sha256"],"records":records}
    Path("math-y23-duration-source.json").write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
    print("SOURCE_EXTRACT_COUNT",len(records),flush=True)
finally:
    tmp.cleanup()
