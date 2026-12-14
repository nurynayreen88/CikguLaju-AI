"""Compare all DPK candidates to the pinned live Telegram ordinary RPH catalogue.
Offline, read-only, never approves publication.
"""
import argparse, json, os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PIN="1ca403698362ceddc850b0ac8f0aab758920bd48"
def norm(value): return " ".join(str(value).split()).casefold()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--native",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    assert subprocess.check_output(["git","-C",str(a.native),"rev-parse","HEAD"],text=True).strip()==PIN
    code="""import json
from staging.matematik.documents_2027 import lessons_for_year
from staging.matematik.penjana_2027 import MathSK2027Runtime
rt=MathSK2027Runtime(dpk=True)
print(json.dumps([dict(lesson_id=p.code,year=p.year,number=p.number,unit=p.unit,unit_title=p.unit_title,title=p.title,sk=p.sk,sp_codes=list(p.standards),pages=p.pages,minutes=p.minutes,fields=p.parts[1],activities=p.parts[2],evidence=p.parts[3],bridge_rows=[r for r in rt._sm2542_rows(f'Tahun {p.year}','Matematik') if r['pdp_sequence_code']==p.code]) for y in (2,3) for p in lessons_for_year(y,dpk=True)],ensure_ascii=False))"""
    raw=subprocess.check_output([sys.executable,"-c",code],cwd=a.native,env={**os.environ,"PYTHONPATH":str(a.native.resolve())},text=True)
    native=json.loads(raw.strip().splitlines()[-1])
    source={}
    for y in (2,3):
        rows=json.loads((ROOT/"audits"/f"math_dpk_y{y}_5p_source_register_20261130.json").read_text(encoding="utf-8"))["records"]
        for r in rows: source[r["lesson_id"]]=r
    assert len(native)==len(source)==234 and len({p["lesson_id"] for p in native})==234
    assert {p["lesson_id"] for p in native}==set(source)
    results=[]
    for p in native:
        r=source[p["lesson_id"]]
        expected={(s["code"].rsplit(".",1)[0],s["code"]) for s in r["sp"]}
        bridge={(b["sk_code"],b["sp_code"]) for b in p["bridge_rows"]}
        checks={"year":p["year"]==r["year"],"number":p["number"]==r["lesson"],"unit":p["unit"]==r["unit"],"unit_title":norm(p["unit_title"])==norm(r["unit_title"]),"title":norm(p["title"])==norm(r["title"]),"sk":p["sk"]==r["sk"][0]["code"],"sp":p["sp_codes"]==[s["code"] for s in r["sp"]],"minutes":p["minutes"]==r["minutes"],"pages":norm(p["pages"])==norm(f"Jilid {r['volume']}, hlm. {r['pages']}"),"bridge":bridge==expected and all(norm(b["pdp_title"])==norm(p["title"]) and norm(b["unit_title"])==norm(p["unit_title"]) and b["dpk_minutes"]==p["minutes"] for b in p["bridge_rows"])}
        failures=[k for k,v in checks.items() if not v]
        row={"lesson_id":p["lesson_id"],"status":"FAIL" if failures else "PASS","failures":failures,"native_pages":p["pages"],"source_pages":r["pages"],"ready":False}
        if p["lesson_id"]=="SK27-DPK3-MATH-Y2-L017":
            row["special_renderer"]={"reference":dict(p["fields"]).get("Rujukan"),"evidence":dict(p["evidence"]).get("Evidens PBD"),"assessment":[x for x in p["activities"] if "PBD Individu" in x[0]]}
        results.append(row)
    output={"status":"QA_HOLD","native_commit":PIN,"authenticated_live_api_test":False,"count":len(results),"pass":sum(r["status"]=="PASS" for r in results),"records":results,"ready":False}
    a.output.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Offline catalogue checks",output["pass"],"/234")
    for r in results:
        if r["failures"]: print(r["lesson_id"],r["failures"],r["native_pages"],r["source_pages"])
        if r.get("special_renderer"): print("L017 special renderer:",r["special_renderer"])
    assert output["pass"]==234
if __name__=="__main__": main()
