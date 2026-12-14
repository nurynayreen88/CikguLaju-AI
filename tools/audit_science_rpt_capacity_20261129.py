"""Read-only validation of the proposed Science RPT capacity scenario."""
import json
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]/"audits"
def read(name):return json.loads((ROOT/name).read_text(encoding="utf-8"))
def main():
    p=read("rpt_science_y2_y4_capacity_scenario_20261129.json")
    seq=read("rpt_science_y2_y4_197_rebased_order_proposal_20261129.json")["records"]
    scopes=read("rpt_science_y2_y4_six_missing_sp_five_scope_proposals_20261129.json")["records"]
    cal={(g,w):(a,b) for g,w,a,b in p["calendar"]}
    assert p["status"]=="PROPOSED_CAPACITY_ONLY" and len(cal)==88
    windows=[f"M{i:02d}" for i in range(1,39) if i not in (6,18,19)]
    report=[]
    for y in p["years"]:
        year=y["year"]; ws=y["windows"]
        assert [w["w"] for w in ws]==windows
        flat=[item for w in ws for item in w["lessons"]]
        assert len(flat)==len({i for i,m in flat})=={2:60,3:57,4:85}[year]
        assert [i for i,m in flat if not i.startswith("QA-SCOPE-")]==[r["native_id"] for r in seq if r["year"]==year]
        assert {i for i,m in flat if i.startswith("QA-SCOPE-")}=={"QA-SCOPE-"+str(year)+"-"+"_".join(r["codes"]) for r in scopes if r["year"]==year}
        assert all(m in (30,60) for i,m in flat)
        assert sum(m for i,m in flat)==y["minutes"]=={2:2880,3:2880,4:3840}[year]
        assert sum(m==30 for i,m in flat)==y["session30"]
        assert sum(m==60 for i,m in flat)==y["session60"]
        for w in ws:
            assert w["w"] not in p["reserved_windows"]
            assert 60<=w["minutes"]<=120 and w["minutes"]==sum(m for i,m in w["lessons"])
            assert all((g,w["w"]) in cal for g in ("A","B"))
        assert cal["A","M38"][1]=="2027-10-21" and cal["B","M38"][1]=="2027-10-22"
        report.append({"year":year,"slots":len(flat),"minutes":y["minutes"],"windows":len(ws),"weekly_minutes":dict(Counter(w["minutes"] for w in ws))})
    assert [y["year"] for y in p["years"]]==[2,3,4]
    assert sum(r["kind"]=="DSKP_TEXT_HOLD" for r in seq)==1
    print(json.dumps({"status":"STRUCTURE_ONLY","years":report,"academic_approved":False,"state_timetable_verified":False,"release":False}))
if __name__=="__main__":main()
