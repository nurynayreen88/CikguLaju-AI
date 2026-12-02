"""Offline comparison with the exact deployed Telegram source commit.

This audit is deliberately not an authenticated live API check and never
marks a candidate ready. It compares all 234 identities, titles, standards,
durations and textbook references against the ordinary RPH catalogue.
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PIN="1ca403698362ceddc850b0ac8f0aab758920bd48"

def norm(s):
    return " ".join(str(s).split()).casefold()

def read_candidates():
    result={}
    for name in ("first10",*(f"batch{i:02}" for i in range(2,9))):
        p=ROOT/"audits"/f"math_sk_y5_y6_5p_{name}_20261130.json"
        for item in json.loads(p.read_text(encoding="utf-8"))["records"]:
            key=item["lesson_id"]
            if key in result or item["ready"] is not False:
                raise ValueError("Duplicate or approved candidate")
            result[key]=item
    if len(result)!=234: raise ValueError("Incomplete draft inventory")
    return result

def native_catalogue(path):
    if subprocess.check_output(["git","-C",str(path),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise ValueError("Wrong pinned live Telegram commit")
    code="""import json
from staging.matematik.documents_2027 import lessons_for_year
from staging.matematik.penjana_2027 import MathSK2027Runtime
rt=MathSK2027Runtime()
print(json.dumps([dict(lesson_id=p.code,year=p.year,number=p.number,unit=p.unit,unit_title=p.unit_title,title=p.title,sk=p.sk,sp_codes=list(p.standards),pages=p.pages,duration_minutes=p.minutes,bridge_rows=[r for r in rt._sm2542_rows(f'Tahun {p.year}','Matematik') if r['pdp_sequence_code']==p.code]) for y in (5,6) for p in lessons_for_year(y)],ensure_ascii=False))"""
    env={**os.environ,"PYTHONPATH":str(path.resolve())}
    raw=subprocess.check_output([sys.executable,"-c",code],cwd=path,env=env,text=True)
    return json.loads(raw.strip().splitlines()[-1])

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--native",type=Path,required=True)
    p.add_argument("--print-report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    draft=read_candidates()
    print_rows={r["lesson_id"]:r for r in json.loads(a.print_report.read_text(encoding="utf-8"))}
    rows=native_catalogue(a.native)
    ids=[r["lesson_id"] for r in rows]
    if len(ids)!=234 or len(set(ids))!=234 or set(ids)!=set(draft):
        raise ValueError("Native catalogue inventory mismatch")
    if set(print_rows)!=set(draft): raise ValueError("Print inventory mismatch")
    findings=[]
    for n in rows:
        key=n["lesson_id"]
        d,p=draft[key],print_rows[key]
        sk_code=p["sk"].split()[0]
        codes=p["sp_codes"]
        expected_pairs={(sk_code,s) for s in codes}
        bridge_pairs={(r["sk_code"],r["sp_code"]) for r in n["bridge_rows"]}
        checks={
            "year":d["year"]==n["year"],
            "number":d["lesson"]==n["number"],
            "title":norm(d["title"])==norm(n["title"]),
            "sk":sk_code==n["sk"],
            "sp":codes==n["sp_codes"],
            "minutes":d["duration_minutes"]==n["duration_minutes"],
            "pages":norm(d["pages"])==norm(n["pages"]),
            "bridge_pairs":expected_pairs==bridge_pairs,
            "bridge_title":all(norm(r["pdp_title"])==norm(n["title"]) and norm(r["unit_title"])==norm(n["unit_title"]) for r in n["bridge_rows"]),
        }
        failures=[k for k,v in checks.items() if not v]
        findings.append({"lesson_id":key,"status":"FAIL" if failures else "PASS","failures":failures,"draft_title":d["title"],"native_title":n["title"],"native_unit":n["unit_title"],"native_sk":n["sk"],"native_sp":n["sp_codes"],"native_pages":n["pages"],"draft_pages":d["pages"],"ready":False})
    result={"status":"QA_HOLD","native_commit":PIN,"authenticated_live_api_test":False,"count":len(findings),"pass":sum(r["status"]=="PASS" for r in findings),"records":findings,"ready":False}
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Native source identity:",result["pass"],"/",len(findings))
    for r in findings:
        if r["failures"]: print(r["lesson_id"],r["failures"],r["draft_title"],"|",r["native_title"],r["draft_pages"],"|",r["native_pages"])
    if result["pass"]!=234: raise SystemExit(1)

if __name__=="__main__":
    main()
