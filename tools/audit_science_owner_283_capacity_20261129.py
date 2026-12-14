"""Draft annual capacity using all 283 master content identities.
A content item is not automatically a separate timetable period.
Do not publish dates or durations from this simulation.
"""
import json,sys
from pathlib import Path
from collections import Counter
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]
A=ROOT/"audits"
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def main():
    source=read(Path(sys.argv[1]))
    out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
    base=read(A/"rpt_science_y2_y4_capacity_scenario_20261129.json")
    assert source["report"]["source_commit"]=="3787985ab714bfc3ef30aa9eb87d810f7e72173a"
    windows=[w["w"] for w in base["years"][0]["windows"]]
    assert len(windows)==35 and windows[-1]=="M38" and not set(windows)&set(base["reserved_windows"])
    cal={(g,w):(a,b) for g,w,a,b in base["calendar"]}
    assert len(cal)==88
    result=[];summaries=[]
    for y,target,hours,embed_target in [(2,92,48,15),(3,103,48,25),(4,88,64,0)]:
        rows=sorted([r for r in source["records"] if r["year"]==y],key=lambda r:r["master_slot"])
        assert len(rows)==target and [int(r["master_slot"]) for r in rows]==list(range(1,target+1))
        # Select only immediately adjacent same-SP practice items, never source-held
        # content or practical/longitudinal tasks. Review every combination later.
        banned={2:{"4.1.5","5.1.2","5.1.3","6.1.3","6.1.4","7.1.2","7.1.3","7.1.5","8.1.2","8.1.3","8.1.4","9.2.5","10.1.2","10.1.3","10.1.6"},3:{"5.1.3","6.1.3","6.1.4","6.1.5","6.1.6","7.1.1","7.1.2","7.1.3","8.1.1","8.1.2","10.1.2","10.1.4"},4:set()}[y]
        eligible=[]
        for i,r in enumerate(rows):
            if i and r["practice"] and not (set(r["sp_codes"])&banned) and rows[i-1]["sp_codes"]==r["sp_codes"] and not rows[i-1]["practice"] and rows[i-1]["status"]!="SOURCE_HOLD":
                eligible.append(i)
        assert len(eligible)>=embed_target,(y,len(eligible),embed_target)
        # Spread candidate combined practice evenly across eligible positions.
        embedded=set()
        if embed_target:
            embedded={eligible[i*len(eligible)//embed_target] for i in range(embed_target)}
        blocks=[]
        for i,r in enumerate(rows):
            if i in embedded:
                assert blocks[-1]["sp_codes"]==r["sp_codes"] and len(blocks[-1]["slots"])==1
                blocks[-1]["slots"].append(r["master_slot"])
                blocks[-1]["shared_practice"]=True
            else:
                blocks.append({"slots":[r["master_slot"]],"sp_codes":r["sp_codes"],"shared_practice":False,"units":1,"source_hold":r["status"]=="SOURCE_HOLD" or (y==2 and r["sp_codes"]==["10.1.6"])})
        need=hours*2-len(blocks)
        assert 0<=need<=len(blocks)
        # Double-period priorities: longitudinal/practical scope, merged SP,
        # shared practice. Only a provisional capacity assignment, not pedagogy signoff.
        def priority(b):
            return (int(bool(set(b["sp_codes"])&banned))*3+int(len(b["sp_codes"])>1)*3+int(b["shared_practice"])*2, -int(b["slots"][0]))
        for i in sorted(range(len(blocks)),key=lambda i:priority(blocks[i]),reverse=True)[:need]:blocks[i]["units"]=2
        assert sum(b["units"] for b in blocks)==hours*2
        # Keep order. Short candidate weeks have lower provisional caps; don't
        # infer days from actual state holidays. Group A/B share the same index.
        short={"M01","M05","M10","M20","M30","M33","M35"}
        caps=[(3 if y==4 else 2) if w in short else (5 if y==4 else 4) for w in windows]
        pref=[(3 if y==4 else 2) if w in short else (4 if y==4 else 3) for w in windows]
        prefix=[0]
        for b in blocks:prefix.append(prefix[-1]+b["units"])
        @lru_cache(None)
        def solve(w,i):
            if w==len(windows):return (0,()) if i==len(blocks) else None
            best=None
            for j in range(i+1,len(blocks)+1):
                u=prefix[j]-prefix[i]
                if u>caps[w]:break
                tail=solve(w+1,j)
                if tail is None:continue
                cost=(u-pref[w])**2+tail[0]
                candidate=(cost,(j,)+tail[1])
                if best is None or candidate<best:best=candidate
            return best
        sol=solve(0,0);assert sol is not None,("no feasible provisional allocation",y)
        i=0;weeks=[]
        for w,j in zip(windows,sol[1]):
            batch=blocks[i:j];i=j
            weeks.append({"window":w,"A":cal["A",w],"B":cal["B",w],"proposed_minutes":30*sum(b["units"] for b in batch),"sessions":[{"master_slots":b["slots"],"sp_codes":b["sp_codes"],"proposed_minutes":30*b["units"],"shared_practice":b["shared_practice"],"source_hold":b["source_hold"],"approved":False} for b in batch]})
        assert [s for w in weeks for b in w["sessions"] for s in b["master_slots"]]==[r["master_slot"] for r in rows]
        assert sum(w["proposed_minutes"] for w in weeks)==hours*60
        summaries.append({"year":y,"content_slots":target,"separate_sessions":len(blocks),"embedded_practice":len(embedded),"session_30":sum(b["units"]==1 for b in blocks),"session_60":sum(b["units"]==2 for b in blocks),"hours":hours,"weekly_minutes":dict(Counter(w["proposed_minutes"] for w in weeks))})
        result.append({"year":y,"windows":weeks})
    report={"status":"PROVISIONAL_OWNER_CAPACITY_NOT_TIMETABLE","source_commit":source["report"]["source_commit"],"calendar_source":base["calendar_source_id"],"reserved_windows":base["reserved_windows"],"summary":summaries,"state_holidays_verified":False,"duration_approved":False,"academic_approved":False,"release":False}
    (out/"capacity.json").write_text(json.dumps({"report":report,"years":result},ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":main()
