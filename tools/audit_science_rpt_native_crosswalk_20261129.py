"""Crosswalk historical packaged RPT source to current pinned native RPH identities.
Read only; no calendar assignment, no source or production changes.
"""
import argparse,json,re,subprocess,sys,unicodedata,hashlib
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PIN="514f562b95867b8f6954d169b9397a3c2af2e144"
BUILDER_BLOB="5beb6296b0fbdc32be1099c3b69d0e87033765f8"
EXPECTED={2:51,3:45,4:79}
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def normalized(t):
    t=unicodedata.normalize("NFKC",str(t)).casefold()
    return re.sub(r"[^\w]+"," ",t).strip()
def main():
    p=argparse.ArgumentParser(); p.add_argument("--historical-root",type=Path,required=True); p.add_argument("--out",type=Path,required=True); a=p.parse_args()
    old=a.historical_root.resolve(); out=a.out.resolve(); out.mkdir(parents=True,exist_ok=False)
    assert subprocess.check_output(["git","-C",str(old),"rev-parse","HEAD"],text=True).strip()==PIN
    raw=(old/"scripts/build_rpt_2027_sains_342_actual_source_staging.py").read_bytes()
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==BUILDER_BLOB
    # Call the actual source builder in its original checkout, not a synthetic timetable.
    code="import json; from scripts.build_rpt_2027_sains_342_actual_source_staging import source_records; print(json.dumps(source_records(),ensure_ascii=False))"
    historical=json.loads(subprocess.check_output([sys.executable,"-c",code],cwd=old,text=True))
    idx=read(ROOT/"audits/rph_5p_science_y2_y3_y4_consolidated_197_20261128.json")["records"]
    sync=read(ROOT/"audits/rph_science_y2_y4_167_ordinary_5p_sync_proposals_20261128.json")["records"]
    proposals={r["lesson_id"]:r for r in sync}
    native={r["lesson_id"]:r for r in idx}
    assert len(native)==197 and len(proposals)==167
    all_rows=[]; summary=[]
    for y,count in EXPECTED.items():
        source=historical[str(y)]
        assert len(source)==count and len({r["display_id"] for r in source})==count
        seen=set()
        rows=[]
        for r in source:
            cid=r["display_id"]; n=native.get(cid); q=proposals.get(cid)
            if n:seen.add(cid)
            same_year=bool(n and n["year"]==y)
            same_sp=bool(same_year and n["sp_codes"]==[r["sp"]])
            same_title=bool(same_year and normalized(n["title"])==normalized(r["raw_pdp_title"]))
            proposed_title=q["proposed_title"] if q else None
            status=("HOLD_ID_OR_YEAR" if not same_year else "HOLD_SP_CONFLICT" if not same_sp else
                    "HOLD_DSKP_TEXT" if cid=="SCI-Y2-PDP-048" else
                    "PROPOSED_TITLE_REPAIR" if q and q["kind"]=="CODE_PRESERVING_TITLE_REPAIR" else
                    "HOLD_TITLE_DIFFERENCE" if not same_title else "EXACT_ID_SP_RAW_TITLE")
            rows.append({"year":y,"historical_id":cid,"native_id":cid if n else None,
                "historical_sp":r["sp"],"historical_sk_display":r["sk_display"],"historical_sp_display":r["sp_display"],
                "historical_raw_title":r["raw_pdp_title"],"historical_display_title":r["topic"],
                "native_title":n["title"] if n else None,"native_sp_codes":n["sp_codes"] if n else None,
                "proposal_title":proposed_title,"proposal_dskp":q.get("dskp") if q else None,
                "historical_week":r["week"],"historical_A":[r["a_start"],r["a_end"]],
                "historical_B":[r["b_start"],r["b_end"]],
                "historical_week_status":"PROPOSED_NOT_TEACHER_TIMETABLE","same_sp":same_sp,"same_raw_title":same_title,
                "status":status,"minutes":None,"new_week":None,"ready":False})
        for n in idx:
            if n["year"]==y and n["lesson_id"] not in seen:
                rows.append({"year":y,"native_id":n["lesson_id"],"historical_id":None,"native_title":n["title"],
                    "native_sp_codes":n["sp_codes"],"status":"OPENING_NOT_IN_HISTORICAL_RPT" if n["opening"] else "HOLD_NATIVE_ONLY",
                    "minutes":None,"new_week":None,"ready":False})
        summary.append({"year":y,"historical_count":count,"native_count":sum(n["year"]==y for n in idx),
                        "status_counts":dict(Counter(r["status"] for r in rows)),
                        "same_sp":sum(r.get("same_sp",False) for r in rows),"same_raw_title":sum(r.get("same_raw_title",False) for r in rows)})
        all_rows+=rows
    report={"status":"SOURCE_CROSSWALK_ONLY","historical_source_commit":PIN,"native_catalogue_source_commit":"495d0b24d5ded8026f5e85cf4b39d45cbe2debb7",
            "summary":summary,"historical_total":175,"native_total":197,"duration_and_calendar_approved":False,
            "academic_approved":False,"release":False,"records":all_rows}
    (out/"crosswalk.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="records"},ensure_ascii=False))
    # Conflicts are an expected audit outcome, not approval.
    return 0
if __name__=="__main__":raise SystemExit(main())
