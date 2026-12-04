"""Compare the prior owner-target 283 RPT slots against exact native IDs.
No scheduling or release. Keep repeated practice distinct from ordinary lessons.
"""
import json,sys,subprocess
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
PIN="3787985ab714bfc3ef30aa9eb87d810f7e72173a"
def main():
    master=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
    assert subprocess.check_output(["git","-C",str(master),"rev-parse","HEAD"],text=True).strip()==PIN
    sys.path.insert(0,str(master))
    from scripts.build_rpt2027_sains_kssr2017_complete_y2y3_20261110 import annual_source_plan as lower
    from scripts.build_rpt2027_sains_kssr2017_complete_y4y5_20261110 import annual_source_plan as upper
    audit=ROOT/"audits"
    native=json.loads((audit/"rph_5p_science_y2_y3_y4_consolidated_197_20261128.json").read_text())["records"]
    overlay=json.loads((audit/"rph_science_y2_y4_167_objective_closure_overlay_20261129.json").read_text())["records"]
    proposals=json.loads((audit/"rpt_science_y2_y4_six_missing_sp_five_scope_proposals_20261129.json").read_text())["records"]
    overlay_ids={x["lesson_id"] for x in overlay}
    records=[];summary=[]
    for year,target,sp_count in ((2,92,64),(3,103,60),(4,88,91)):
        plan=(lower if year<4 else upper)(year)
        source=[r for r in native if r["year"]==year]
        assert len(plan)==target and len({c for r in plan for c in r["source_official_sp_codes"]})==sp_count
        seen=set();year_rows=[]
        for r in plan:
            codes=set(r["source_official_sp_codes"])
            practice=bool(r.get("is_sourced_sp_practice",False))
            if year==4:assert not practice
            assert practice==bool(codes<=seen)
            seen.update(codes)
            exact=[x for x in source if set(x["sp_codes"])==codes]
            overlap=[x for x in source if codes.intersection(x["sp_codes"])]
            usable=[x for x in exact if x["status"]!="HOLD"]
            extra=[x["codes"] for x in proposals if x["year"]==year and codes.intersection(x["codes"])]
            if practice:status="PRACTICE_DISTINCT_PLAN_REQUIRED"
            elif len(usable)==1 and len(exact)==1:status="EXACT_SP_CANDIDATE_NOT_APPROVED"
            elif exact and not usable:status="SOURCE_HOLD"
            elif exact:status="MULTIPLE_EXACT_CANDIDATES_REVIEW"
            elif overlap:status="GROUPED_OR_PARTIAL_SP_REVIEW"
            else:status="NO_NATIVE_SP_MATCH"
            year_rows.append(dict(year=year,master_slot=r["id"],master_topic=r["topic"],sp_codes=sorted(codes),sk=r["sk_display"],sp=r["sp_display"],historical_week=r["week"],historical_dates=[r["a_start"],r["a_end"],r["b_start"],r["b_end"]],practice=practice,exact_ids=[x["lesson_id"] for x in exact],overlap_ids=[x["lesson_id"] for x in overlap],updated_ordinary_ids=[x["lesson_id"] for x in usable if x["lesson_id"] in overlay_ids],extra_scope_candidates=extra,status=status,approved_native_id=None,minutes=None,new_dates=None,ready=False))
        assert len(year_rows)==target and len({r["master_slot"] for r in year_rows})==target
        records+=year_rows
        summary.append(dict(year=year,target=target,distinct_sp=sp_count,status_counts=dict(Counter(r["status"] for r in year_rows))))
    assert len(records)==283
    out.mkdir(parents=True,exist_ok=False)
    report={"source_commit":PIN,"status":"OWNER_TARGET_CROSSWALK_ONLY","summary":summary,"supersedes_202_capacity_for_release":True,"academic_approved":False,"release":False}
    (out/"crosswalk.json").write_text(json.dumps({"report":report,"records":records},ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
