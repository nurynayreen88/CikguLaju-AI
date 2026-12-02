"""Render all 234 DPK Year 2/3 candidates privately; retain draft watermark."""
import argparse, hashlib, json, subprocess
from collections import Counter
from io import BytesIO
from pathlib import Path
from docx import Document
from web.rph_5p_v5_layout import render_word, MATH_V5, PHASE_KEYS
from tools.audit_science_5p_native_pdf_20261128 import render_pdf
ROOT=Path(__file__).resolve().parents[1]
PIN="1ca403698362ceddc850b0ac8f0aab758920bd48"
def require(ok,message):
    if not ok: raise ValueError(message)
def read(year,name):
    path=ROOT/"audits"/f"math_dpk_y{year}_5p_{name}_20261130.json"
    raw=path.read_bytes()
    return json.loads(raw),hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    require(subprocess.check_output(["git","-C",str(a.source),"rev-parse","HEAD"],text=True).strip()==PIN,"Wrong source commit")
    a.output.mkdir(parents=True,exist_ok=True)
    report=[]
    for y in (2,3):
        register,lock=read(y,"source_register")
        require(register["source_commit"]==PIN,"Source commit drift")
        for blob in register["source_blobs"]:
            raw=(a.source/blob["path"]).read_bytes()
            require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==blob["sha"],"Source blob drift")
        rows=[]
        for i in range(1,6):
            batch,_=read(y,f"batch{i:02}")
            require(batch["source_blob"]==lock,"Register lock mismatch")
            rows.extend(batch["records"])
        rows.sort(key=lambda r:r["lesson"])
        require(len(rows)==117 and [r["lesson"] for r in rows]==list(range(1,118)),"Wrong inventory")
        require(Counter(r["duration_minutes"] for r in rows)=={30:42,60:75},"Wrong slots")
        for r,s in zip(rows,register["records"],strict=True):
            lesson=r["lesson_id"]
            require(lesson==s["lesson_id"]==f"SK27-DPK3-MATH-Y{y}-L{r['lesson']:03d}","Identity mismatch")
            require(r["ready"] is False and s["ready"] is False,"Unexpected approval")
            require(r["sk"]==s["sk"] and r["sp"]==s["sp"] and r["title"]==s["title"],"Curriculum drift")
            require(r["phases"]["evaluation"]==s["source_pbd_task"] and r["teacher_evidence"]==s["source_evidence"],"PBD drift")
            minutes=r["duration_minutes"]
            require(minutes==s["minutes"]==sum(r["phase_minutes"])+r["closure_minutes"],"Timing drift")
            require(all(r[k].strip() for k in ("materials","pak21","emk","objective","criteria","remedial","enrichment","closure")),"Missing field")
            source={"subject":"Matematik","year":y,"lesson_id":lesson,"curriculum":"KSSR SK (DPK Edisi 3)","topic":r["title"],"sk":"\n".join(x["code"]+" "+x["text"] for x in r["sk"]),"sp":"\n".join(x["code"]+" — "+x["text"] for x in r["sp"]),"objective":r["objective"],"criteria":r["criteria"],"closure":f"({r['closure_minutes']} minit) "+r["closure"],"aids_pak21_emk":r["materials"]+" / "+r["pak21"]+" / "+r["emk"],"remedial_enrichment":"Pemulihan: "+r["remedial"]+" Pengayaan: "+r["enrichment"],"reflection":"","reference":"Rujukan: "+r["reference"]+". DRAF QA DALAMAN — BELUM TERBIT."}
            if lesson=="SK27-DPK3-MATH-Y2-L017":
                special,_=read(2,"special_review")
                require(special["lesson_id"]==lesson and special["ready"] is False,"Special lesson identity")
                require(special["source_catalogue_pages"]==f"Jilid {s['volume']}, hlm. {s['pages']}","Special catalogue drift")
                source["reference"]="Rujukan: "+special["reviewed_session_reference"]+". DRAF QA DALAMAN — BELUM TERBIT."
                source["criteria"]=special["criteria"]
                source["objective"]="Pada akhir PdP, murid dapat menolak dua nombor dalam lingkungan 1000 dengan mengumpul semula serta menyemak satu hasil melalui operasi tambah."
            raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
            c={k:source[k] for k in ("subject","year","lesson_id","curriculum")}
            phases={k:f"({t} minit) "+r["phases"][k] for k,t in zip(PHASE_KEYS,r["phase_minutes"],strict=True)}
            c.update(source_sha256=hashlib.sha256(raw).hexdigest(),phases=phases)
            from web.math_dpk_5p_y23_private import candidate, pbd_overlay, measurable_objectives, pedagogy_overlay
            revised_source,revised_companion,item=candidate(lesson)
            require({k:v for k,v in revised_source.items() if k!="objective"}=={k:v for k,v in source.items() if k!="objective"},"Revision changed non-objective source")
            require(revised_source["objective"]==measurable_objectives()[lesson],"Objective revision mismatch")
            source=revised_source
            raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
            require(revised_companion["source_sha256"]==hashlib.sha256(raw).hexdigest(),"Revised source hash mismatch")
            overlay=pbd_overlay().get(lesson)
            edit=pedagogy_overlay().get(lesson)
            expected_phases=dict(phases)
            if overlay:
                expected_phases["evaluation"]=f"({r['phase_minutes'][4]} minit) "+overlay["revised_task"]
            if edit:
                k=edit["phase"]
                prefix=f"({r['phase_minutes'][PHASE_KEYS.index(k)]} minit) "
                require(expected_phases[k]==prefix+edit["original"],"Pedagogy baseline drift")
                expected_phases[k]=prefix+edit["revised"]
            require(revised_companion["phases"]==expected_phases,"Unauthorized phase revision")
            require(item["teacher_evidence"]==(overlay["revised_evidence"] if overlay else r["teacher_evidence"]),"Teacher evidence mismatch")
            c=revised_companion
            phases=c["phases"]
            entry={"lesson_id":lesson,"year":y,"duration_minutes":minutes,"sp_codes":[x["code"] for x in r["sp"]],"source_sha256":c["source_sha256"],"phase_sha256":hashlib.sha256(json.dumps(phases,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),"ready":False,"render":"FAIL","pedagogy_revision":bool(edit)}
            try:
                heading=f"MATEMATIK SK (DPK EDISI 3)\nTAHUN {y}"
                profile={"class":f"{y} Amanah","date":"1/2/2027","time":"08:00–08:30" if minutes==30 else "08:00–09:00","students":"30"}
                word=render_word(source,c,source_bytes=raw,palette=MATH_V5,subject_heading=heading,profile=profile)
                doc=Document(BytesIO(word))
                require(len(doc.tables)==1 and len(doc.tables[0].rows)==21,"Wrong V5 table")
                for i,k in enumerate(PHASE_KEYS): require(doc.tables[0].cell(8+i*2,1).text==phases[k],"Phase text drift")
                (a.output/f"{lesson}.docx").write_bytes(word)
                (a.output/f"{lesson}_native.pdf").write_bytes(render_pdf(source,c,raw,profile,MATH_V5,heading))
                entry["render"]="PASS"
            except Exception as exc:
                entry["error"]=str(exc)
            (a.output/f"{lesson}_source.json").write_bytes(raw)
            report.append(entry)
    (a.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    failures=[r for r in report if r["render"]!="PASS"]
    print("Rendered",len(report),"failures",len(failures),"QA_HOLD")
    for r in failures: print(r["lesson_id"],r.get("error"))
    require(len(report)==234 and not failures,"Render failure")
    require(sum(r["pedagogy_revision"] for r in report)==8,"Wrong pedagogy revision count")
if __name__=="__main__":
    main()
