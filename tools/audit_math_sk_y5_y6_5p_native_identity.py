"""Read-only native identity preflight for Y5/Y6 5P, never calls render or debit.

Run only in an authorized environment with the existing native backend configuration:
PYTHONPATH=. python tools/audit_math_sk_y5_y6_5p_native_identity.py --print-report qa_math_y56/report.json --output identity_report.json

No release is inferred from a successful response. No production writes.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from web import native_telegram_sequence_rph_client as native
from web.math_sk_5p_y56_private import revised_candidate
from web.math_sk_5p_y56_release import fingerprint

ROOT=Path(__file__).resolve().parents[1]
UNITS={
    1:"Nombor bulat dan operasi",2:"Pecahan, perpuluhan dan peratus",
    3:"Wang",4:"Masa dan waktu",5:"Ukuran dan sukatan",6:"Ruang",
    7:"Koordinat, nisbah dan kadaran",8:"Pengurusan data",
}
def norm(value):
    return " ".join(str(value).split()).casefold()

def candidates():
    names=("first10",*(f"batch{i:02}" for i in range(2,9)))
    records={}
    for name in names:
        p=ROOT/"audits"/f"math_sk_y5_y6_5p_{name}_20261130.json"
        for r in json.loads(p.read_text(encoding="utf-8"))["records"]:
            key=r["lesson_id"]
            if key in records or r["ready"] is not False:
                raise ValueError("Duplicate or approved candidate")
            records[key]=r
    if len(records)!=234: raise ValueError("Wrong candidate count")
    return records

def verify(row,print_row,identity,unit):
    y=row["year"]
    lesson=row["lesson_id"]
    if not re.fullmatch(r"m[a-f0-9]{24}",unit):
        raise ValueError("Invalid native unit")
    codes=print_row["sp_codes"]
    if not codes or print_row["lesson_id"]!=lesson or print_row["ready"] is not False:
        raise ValueError("Invalid print identity")
    expected={(sp.rsplit(".",1)[0],sp) for sp in codes}
    number=int(codes[0].split(".")[0])
    expected_unit="Pengurusan data dan kebolehjadian" if (y,number)==(6,8) else UNITS[number]
    if not isinstance(identity,dict) or identity.get("available") is not True:
        raise ValueError("Native identity unavailable")
    if (identity.get("year"),identity.get("subject"),identity.get("unit"),identity.get("token"))!=(y,"MATH","u"+unit[1:],lesson):
        raise ValueError("Native year/subject/unit/lesson mismatch")
    if norm(identity.get("topic"))!=norm(row["title"]):
        raise ValueError("Native topic mismatch")
    if norm(identity.get("unit_title"))!=norm(expected_unit):
        raise ValueError("Native unit title mismatch")
    actual={(str(s["sk"]).strip(),str(s["sp"]).strip()) for s in identity["standards"]}
    if actual!=expected:
        raise ValueError("Native standard mismatch")
    return True

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--print-report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.output.exists(): raise FileExistsError("Refusing to overwrite audit output")
    # Fail before making network requests if the existing authorized environment is absent.
    native._backend()
    cand=candidates()
    pr=json.loads(a.print_report.read_text(encoding="utf-8"))
    print_rows={r["lesson_id"]:r for r in pr}
    if len(pr)!=234 or set(print_rows)!=set(cand):
        raise ValueError("Print report inventory mismatch")
    locks={}
    for lesson,row in print_rows.items():
        source,companion,item=revised_candidate(lesson)
        phase_hash=hashlib.sha256(json.dumps(companion["phases"],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        if row["render"]!="PASS" or row["source_sha256"]!=companion["source_sha256"] or row.get("phase_sha256")!=phase_hash:
            raise ValueError("Print revision mismatch: "+lesson)
        locks[lesson]=fingerprint(source,companion,item)
    output=[]
    for y in (5,6):
        expected_ids={k for k,r in cand.items() if r["year"]==y}
        try:
            found={}
            for unit in native.list_native_units(y,"MATH"):
                token=unit["value"]
                for item in native.list_native_lessons(y,"MATH",token):
                    key=item["value"]
                    if key in found: raise ValueError("Duplicate native lesson")
                    found[key]=token
            if set(found)!=expected_ids: raise ValueError("Native catalogue inventory mismatch")
        except Exception as exc:
            output.extend({"lesson_id":k,"status":"FAIL","reason":type(exc).__name__,"ready":False} for k in sorted(expected_ids))
            continue
        for lesson in sorted(expected_ids):
            try:
                unit=found[lesson]
                route,args=native._selection(y,"MATH",unit,lesson)
                if route!=native.MATH_SK_2027_ROUTE: raise ValueError("Wrong curriculum route")
                identity=native._read("worksheet-identity",args,route=route)
                verify(cand[lesson],print_rows[lesson],identity,unit)
                if native.verified_native_sequence_available(y,"MATH",unit,lesson) is not True:
                    raise ValueError("Ordinary RPH unavailable")
                output.append({"lesson_id":lesson,"status":"PASS","fingerprint":locks[lesson],"ready":False})
            except Exception as exc:
                output.append({"lesson_id":lesson,"status":"FAIL","reason":str(exc),"ready":False})
    report={"status":"QA_HOLD","print_report_sha256":hashlib.sha256(a.print_report.read_bytes()).hexdigest(),"records":output,"pass":sum(r["status"]=="PASS" for r in output),"ready":False}
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Native identity checks: {report['pass']}/234; no release")
    if report["pass"]!=234: raise SystemExit(1)

if __name__=="__main__":
    main()
