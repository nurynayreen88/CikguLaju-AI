"""Build a complete, non-release owner 283-slot index from source-locked proposals."""
import json,sys,subprocess
from pathlib import Path
from collections import Counter
from hashlib import sha256,sha1
ROOT=Path(__file__).resolve().parents[1]
A=ROOT/"audits"
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def load(name):return read(A/name)
def key(r):return r["year"],r["master_slot"]
def main():
    src=read(Path(sys.argv[1]));out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
    assert src["report"]["source_commit"]=="3787985ab714bfc3ef30aa9eb87d810f7e72173a"
    master={key(r):r for r in src["records"]};assert len(master)==283
    native={r["lesson_id"]:r for r in load("rph_5p_science_y2_y3_y4_consolidated_197_20261128.json")["records"]}
    ordinary_path="rph_science_y2_y4_167_ordinary_5p_sync_proposals_20261128.json"
    overlay_path="rph_science_y2_y4_167_objective_closure_overlay_20261129.json"
    ordinary={r["lesson_id"]:r for r in load(ordinary_path)["records"]}
    overlay={r["lesson_id"]:r for r in load(overlay_path)["records"]}
    assert set(ordinary)==set(overlay) and len(ordinary)==167
    retained_path="rph_science_27_retained_ordinary_review_proposals_20261129.json"
    retained={r["lesson_id"]:r for r in load(retained_path)["records"]}
    assert len(retained)==27 and not set(retained).intersection(ordinary)
    assert all(r["ready"] is False and r["source_draft_blob"]==native[cid]["draft_blob"] for cid,r in retained.items())
    retained_used=set()
    extra={}
    for name,n,kind in [
        ("rph_science_y2_27_owner_practice_proposals_20261129.json",27,"PRACTICE_DRAFT"),
        ("rph_science_y3_43_owner_practice_proposals_20261129.json",43,"PRACTICE_DRAFT"),
        ("rph_science_23_owner_grouped_scope_proposals_20261129.json",23,"GROUPED_SCOPE_DRAFT"),
        ("rph_science_6_owner_missing_sp_proposals_20261129.json",6,"MISSING_SP_DRAFT"),
        ("rph_science_12_owner_source_hold_resolution_links_20261129.json",12,"CORRECTION_LINK"),
        ("rph_science_y2_sp1016_two_source_resolution_proposals_20261129.json",2,"SOURCE_TEXT_PROPOSAL_HELD")]:
        records=load(name)["records"];assert len(records)==n
        for r in records:
            k=key(r);assert k not in extra and k in master and r["sp_codes"]==master[k]["sp_codes"] and r["ready"] is False
            extra[k]=(r,name,kind)
    assert len(extra)==113
    support_path="rph_science_70_owner_practice_support_20261129.json"
    support={key(r):r for r in load(support_path)["records"]};assert len(support)==70
    def ref(name):
        p=A/name
        return {"path":"audits/"+name,"sha256":sha256(p.read_bytes()).hexdigest()}
    result=[];used=set()
    for k,m in sorted(master.items()):
        row=dict(year=k[0],master_slot=k[1],sp_codes=m["sp_codes"],source_sk=m["sk"],source_sp=m["sp"],master_topic=m["master_topic"],practice=m["practice"],historical_week=m["historical_week"],historical_dates=m["historical_dates"],candidate_native_id=None,legacy_overlap_ids=m["overlap_ids"],content_refs=[],minutes=None,new_dates=None,ready=False)
        if k in extra:
            r,path,kind=extra[k];used.add(k);row["kind"]=kind;row["content_refs"].append(ref(path))
            if kind=="PRACTICE_DRAFT":
                assert m["practice"] and support[k]["sp_codes"]==r["sp_codes"]
                raw=(A/path).read_bytes()
                assert support[k]["source_blob"]==sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(), ("Practice support source changed",k)
                row["content_refs"].append(ref(support_path))
            elif kind=="GROUPED_SCOPE_DRAFT":
                assert m["status"]=="GROUPED_OR_PARTIAL_SP_REVIEW" and set(r["legacy_ids"])==set(m["overlap_ids"])
            elif kind=="MISSING_SP_DRAFT":
                assert m["status"]=="NO_NATIVE_SP_MATCH"
            elif kind=="CORRECTION_LINK":
                assert m["status"]=="SOURCE_HOLD" and r["legacy_id"] in m["exact_ids"]
                ident=r["legacy_id"];assert ordinary[ident]["sp_codes"]==r["sp_codes"]==overlay[ident]["sp_codes"]
                row["candidate_native_id"]=ident;row["content_refs"] += [ref(ordinary_path),ref(overlay_path)]
            else:
                assert r["sp_codes"]==["10.1.6"] and k in {(2,"091"),(2,"092")}
                row["proposed_sp_display"]=r["sp_display_proposed"]
                row["source_visual_approved"]=False
        else:
            assert m["status"]=="EXACT_SP_CANDIDATE_NOT_APPROVED" and len(m["exact_ids"])==1
            ident=m["exact_ids"][0];n=native[ident]
            assert n["sp_codes"]==m["sp_codes"] and n["five_phases_valid"] and n["draft_file"]
            row["candidate_native_id"]=ident
            row["content_refs"].append({"path":n["draft_file"],"git_blob":n["draft_blob"]})
            if ident in ordinary:
                assert ordinary[ident]["sp_codes"]==overlay[ident]["sp_codes"]==m["sp_codes"]
                row["kind"]="EXACT_UPDATED_ORDINARY_AND_5P"
                row["content_refs"] += [ref(ordinary_path),ref(overlay_path)]
            else:
                row["kind"]="EXACT_RETAIN_ORDINARY_REVIEW_5P"
                rr=retained[ident]
                assert key(rr)==k and rr["sp_codes"]==m["sp_codes"] and rr["source_draft_path"]==n["draft_file"]
                retained_used.add(ident)
                row["content_refs"].append(ref(retained_path))
                row["ordinary_source_review_required"]=True
                row["retained_review_proposal_linked"]=True
        result.append(row)
    assert used==set(extra) and len(result)==283
    assert retained_used==set(retained)
    counts=Counter(r["kind"] for r in result)
    assert counts=={"EXACT_UPDATED_ORDINARY_AND_5P":143,"EXACT_RETAIN_ORDINARY_REVIEW_5P":27,"PRACTICE_DRAFT":70,"GROUPED_SCOPE_DRAFT":23,"MISSING_SP_DRAFT":6,"CORRECTION_LINK":12,"SOURCE_TEXT_PROPOSAL_HELD":2}
    assert len({r["candidate_native_id"] for r in result if r["candidate_native_id"]})==182
    assert Counter(r["year"] for r in result)=={2:92,3:103,4:88}
    report={"status":"ALL_283_INDEXED_NOT_READY","source_commit":src["report"]["source_commit"],"counts":dict(counts),"years":{2:92,3:103,4:88},"visual_source_holds":2,"retained_ordinary_review":27,"retained_proposal_links_verified":len(retained_used),"practice_support_provenance_checked":len(support),"academic_approved":False,"dates_confirmed":False,"release":False}
    (out/"index.json").write_text(json.dumps({"report":report,"records":result},ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
