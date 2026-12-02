"""Private Y5/Y6 candidate audit; never sets READY or changes Web runtime."""
import argparse, hashlib, importlib.util, json, re, subprocess
from pathlib import Path
from web.rph_5p_v5_layout import render_word, MATH_V5, PHASE_KEYS
from tools.audit_science_5p_native_pdf_20261128 import render_pdf
from docx import Document
from io import BytesIO

ROOT=Path(__file__).resolve().parents[1]
AUDIT=ROOT/"audits"
PREFIX="math_sk_y5_y6_5p_"
SUFFIX="_20261130.json"
FIELD=re.compile(r"^\*\*(.+?):\*\* (.+)$",re.M)
CODE=re.compile(r"\b\d+\.\d+\.\d+(?=\s+—)")
PIN="4113b6105b7b6f5dbd36237463d8fb4f8f0e8a55"

def read(name):
    return json.loads((AUDIT/(PREFIX+name+SUFFIX)).read_text(encoding="utf-8"))

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(subprocess.check_output(["git","-C",str(a.source),"rev-parse","HEAD"],text=True).strip()==PIN,"Pinned source mismatch")
    spec=importlib.util.spec_from_file_location("pinned_math_source",a.source/"rph_standalone/matematik/v60_source_loader.py")
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    orig={y:m.load_year(y) for y in (5,6)}
    register=read("source_register")
    expected={}
    for group in register["source_sets"]:
        raw=(a.source/group["path"]).read_bytes()
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        require(blob==group["blob_sha"],"TSV source drift")
        actual={int(line.split("|")[0]):line for line in raw.decode().splitlines()}
        for r in group["rows"]:
            require(actual[r["lesson"]]==r["source_row"],"TSV row drift")
            key=(group["year"],r["lesson"])
            require(key not in expected,"Duplicate source")
            expected[key]=(group["minutes"],r)
    overlay={r["lesson_id"]:r for r in read("objectives")["records"]}
    rows=[r for name in ("first10",*(f"batch{i:02}" for i in range(2,9))) for r in read(name)["records"]]
    require(len(rows)==len(overlay)==len(expected)==234,"Inventory mismatch")
    require(len({r["lesson_id"] for r in rows})==234,"Duplicate lesson")
    a.output.mkdir(parents=True,exist_ok=True)
    report=[]
    for r in sorted(rows,key=lambda x:(x["year"],x["lesson"])):
        y,n,lesson=r["year"],r["lesson"],r["lesson_id"]
        minutes,src=expected[y,n]
        o=overlay[lesson]
        require(lesson==f"SK27-MATH-Y{y}-L{n:03d}" and o["year"]==y and o["lesson"]==n,"Identity drift")
        require(r["ready"] is False and o["ready"] is False,"Unexpected approval")
        require(r["duration_minutes"]==minutes==o["duration_minutes"],"Duration mismatch")
        require(sum(r["phase_minutes"])+r["closure_minutes"]==minutes,"Phase time mismatch")
        require(r["source_row"]==src["source_row"] and r["phases"]["evaluation"]==src["pbd_task"] and r["teacher_answer"]==src["pbd_evidence"],"PBD drift")
        md=orig[y][n-1]
        fields=dict(FIELD.findall(md))
        sk,sp=fields["SK"],fields["SP"]
        codes=CODE.findall(sp)
        require(bool(codes) and bool(sk.strip()),"Missing standards "+lesson)
        if minutes==30:
            require(codes==r["sp_code"].split(", "),"SP mismatch "+lesson)
        phases={k:f"({t} minit) "+r["phases"][k] for k,t in zip(PHASE_KEYS,r["phase_minutes"],strict=True)}
        source={"subject":"Matematik","year":y,"lesson_id":lesson,"curriculum":"KSSR SK","topic":r["title"],"sk":sk,"sp":sp,"objective":o["objective"],"criteria":o["success_criteria"],"closure":f"({r['closure_minutes']} minit) "+r["closure"],"aids_pak21_emk":r["materials"]+" / "+r["pak21"]+" / "+r["emk"],"remedial_enrichment":"Pemulihan: "+r["remedial"]+" Pengayaan: "+r["enrichment"],"reflection":"","reference":f"Rujukan: DSKP Matematik Tahun {y}; Buku Teks hlm. {r['pages']}. DRAF QA DALAMAN — BELUM TERBIT."}
        locked=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
        digest=hashlib.sha256(locked).hexdigest()
        c={k:source[k] for k in ("subject","year","lesson_id","curriculum")}
        c.update(source_sha256=digest,phases=phases)
        entry={"lesson_id":lesson,"sk":sk,"sp":sp,"sp_codes":codes,"markdown_sha256":hashlib.sha256(md.encode()).hexdigest(),"source_sha256":digest,"ready":False,"native_identity_pending":True,"academic_review_pending":True}
        from web.math_sk_5p_y56_private import revised_candidate, alignment_overlay
        revised_source,revised_companion,_=revised_candidate(lesson)
        edit=alignment_overlay().get(lesson)
        expected_source=dict(source,objective=revised_source["objective"])
        if edit and edit["field"]=="success_criteria":
            require(source["criteria"]==edit["original"],"Criteria baseline drift")
            expected_source["criteria"]=edit["proposed"]
        require(revised_source==expected_source,"Revision altered unauthorized source field")
        entry["alignment_revision"]=bool(edit)
        require(revised_source["objective"]!=source["objective"],"Objective revision missing")
        entry["baseline_source_sha256"]=digest
        source=revised_source
        locked=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
        digest=hashlib.sha256(locked).hexdigest()
        require(revised_companion["source_sha256"]==digest,"Revised source hash mismatch")
        entry["source_sha256"]=digest
        c["source_sha256"]=digest
        entry["objective_revision"]=True
        expected_evaluation=phases["evaluation"]
        if edit and edit["field"]=="evaluation":
            prefix=expected_evaluation.split(" minit) ",1)[0]+" minit) "
            require(expected_evaluation==prefix+edit["original"],"PBD baseline drift")
            expected_evaluation=prefix+edit["proposed"]
        require(revised_companion["phases"]["evaluation"]==expected_evaluation,"Unauthorized PBD revision")
        entry["phase_revision"]=revised_companion["phases"]!=phases
        phases=revised_companion["phases"]
        c["phases"]=phases
        entry["phase_sha256"]=hashlib.sha256(json.dumps(phases,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        try:
            heading=f"MATEMATIK SK\nTAHUN {y}"
            profile={"class":f"{y} Amanah","date":"1/2/2027","time":"08:00–08:30" if minutes==30 else "08:00–09:00","students":"30"}
            word=render_word(source,c,source_bytes=locked,palette=MATH_V5,subject_heading=heading,profile=profile)
            doc=Document(BytesIO(word))
            require(len(doc.tables)==1 and len(doc.tables[0].rows)==21,"Wrong V5 table")
            for i,k in enumerate(PHASE_KEYS):
                require(doc.tables[0].cell(8+i*2,1).text==phases[k],"Phase content drift")
            (a.output/f"{lesson}.docx").write_bytes(word)
            (a.output/f"{lesson}_native.pdf").write_bytes(render_pdf(source,c,locked,profile,MATH_V5,heading))
            entry["render"]="PASS"
        except Exception as exc:
            entry["render"]="FAIL"
            entry["error"]=str(exc)
        (a.output/f"{lesson}_source.json").write_bytes(locked)
        report.append(entry)
    (a.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    from web.math_sk_5p_y56_private import pedagogy_overlay, alignment_overlay
    phase_ids={k[0] for k in pedagogy_overlay()} | {k for k,v in alignment_overlay().items() if v["field"]!="success_criteria"}
    require({r["lesson_id"] for r in report if r["phase_revision"]}==phase_ids,"Wrong phase revision inventory")
    require(sum(r["alignment_revision"] for r in report)==6,"Wrong alignment revision count")
    require(sum(r["objective_revision"] for r in report)==234,"Wrong objective revision count")
    fails=[r for r in report if r["render"]!="PASS"]
    print(f"Standards extracted: {len(report)}; render failures: {len(fails)}; QA_HOLD")
    for r in fails: print(r["lesson_id"],r["error"])
    require(not fails,"One or more render failures; inspect report, do not publish")

if __name__=="__main__":
    main()
