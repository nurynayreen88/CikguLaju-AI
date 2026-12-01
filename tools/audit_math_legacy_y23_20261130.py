"""Read-only audit of ordinary mainstream SK Maths Y2/Y3, never DPK."""
import argparse, hashlib, json, os, subprocess, re, sqlite3
from pathlib import Path
from io import BytesIO
import fitz
from docx import Document
from flask import Flask
from tools.bm_native_v26_navigation_audit import database
from web.telegram_verified_sequence_rph_bridge import create_native_sequence_rph_blueprint

PIN="1ca403698362ceddc850b0ac8f0aab758920bd48"
ROUTE="/internal/rph/v1/sequence"
AUTH="ci-only-math-legacy-audit-"+"a"*48

def inspect(data,fmt):
    if fmt=="word":
        doc=Document(BytesIO(data))
        return " ".join([*(p.text for p in doc.paragraphs),*(c.text for t in doc.tables for r in t.rows for c in r.cells)]),None
    with fitz.open(stream=data,filetype="pdf") as pdf:
        return " ".join(p.get_text() for p in pdf),len(pdf) == 1 and all(abs(p.rect.width-595.28)<2 and abs(p.rect.height-841.89)<2 for p in pdf)

def rehearse_mass_mapping(path, runtime, records):
    """Modify only the manifest-verified temporary copy; fail closed on schema/identity drift."""
    from web.telegram_verified_sequence_rph_bridge import _source
    before, units_before = _source(runtime, 2, "MATH")
    ids={r["lesson_id"] for r in records}
    assert ids=={"MT2-PDP-088","MT2-PDP-089"}
    def selected(rows, key):
        found=[r for r in rows if r.get("pdp_sequence_code")==key]
        assert len(found)==1, ("SOURCE_ROW_COUNT",key,len(found))
        return found[0]
    def check(row, record, corrected=False):
        assert row.get("sk_code")==record["sk"]
        assert row.get("pdp_title")==record["proposed_title" if corrected else "original_title"]
        assert row.get("sp_code")==record["proposed_sp" if corrected else "original_sp"]
        assert str(row.get("textbook_ref") or "").replace("–","-")==record["original_tb"]
    for record in records:
        check(selected(before,record["lesson_id"]),record)
    # The exact global lesson identifiers must identify one DB row each.
    # Schema absence or any ambiguity stops the rehearsal without a write.
    with sqlite3.connect(str(path)) as con:
        con.row_factory=sqlite3.Row
        def q(name):
            return '"' + name.replace('"','""') + '"'
        required={"pdp_sequence_code","pdp_title","sk_code","sp_code","textbook_ref"}
        candidates=[]
        schemas=[]
        for (table_name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
            cols={r[1] for r in con.execute("PRAGMA table_info("+q(table_name)+")")}
            if "pdp_title" in cols or "pdp_sequence_code" in cols:
                schemas.append({"table":table_name,"columns":sorted(cols)})
            if not required<=cols:
                continue
            table=q(table_name)
            found=con.execute("SELECT rowid AS qa_rowid,* FROM "+table+" WHERE pdp_sequence_code IN (?,?)",tuple(sorted(ids))).fetchall()
            if len(found)!=2 or {r["pdp_sequence_code"] for r in found}!=ids:
                continue
            by_id={r["pdp_sequence_code"]:dict(r) for r in found}
            try:
                for record in records:
                    check(by_id[record["lesson_id"]],record)
            except AssertionError:
                continue
            candidates.append((table_name,cols,by_id))
        print("MASS_MAPPING_SCHEMA",json.dumps(schemas,ensure_ascii=False),flush=True)
        assert len(candidates)==1, ("EXACT_SOURCE_TABLE_COUNT",len(candidates),[c[0] for c in candidates])
        table_name,cols,by_id=candidates[0]
        table=q(table_name)
        print("MASS_MAPPING_TABLE",table_name,flush=True)
        def other_digest():
            h=hashlib.sha256()
            for row in con.execute("SELECT * FROM "+table+" WHERE pdp_sequence_code IS NULL OR pdp_sequence_code NOT IN (?,?) ORDER BY rowid",tuple(sorted(ids))):
                h.update(json.dumps(list(row),ensure_ascii=False,default=str).encode("utf-8"))
                h.update(b"\n")
            return h.hexdigest()
        digest=other_digest()
        for rec in records:
            old=by_id[rec["lesson_id"]]
            changes={"pdp_title":rec["proposed_title"],"sp_code":rec["proposed_sp"]}
            if "sp_text" in cols:
                desc=rec.get("proposed_sp_description") or "; ".join(rec["proposed_sp_descriptions"])
                changes["sp_text"]=desc
            changed=con.execute("UPDATE "+table+" SET "+",".join(q(k)+"=?" for k in changes)+" WHERE rowid=? AND pdp_sequence_code=? AND sk_code=? AND sp_code=? AND pdp_title=?",
                (*changes.values(),old["qa_rowid"],rec["lesson_id"],rec["sk"],rec["original_sp"],rec["original_title"]))
            assert changed.rowcount==1
            new=dict(con.execute("SELECT rowid AS qa_rowid,* FROM "+table+" WHERE rowid=?",(old["qa_rowid"],)).fetchone())
            check(new,rec,True)
            assert {k for k in old if old[k]!=new[k]}<=set(changes)
        assert other_digest()==digest, "UNRELATED_SOURCE_ROWS_CHANGED"
        assert con.execute("PRAGMA quick_check").fetchone()[0]=="ok"
    after, units_after=_source(runtime,2,"MATH")
    assert units_before==units_after
    assert [r for r in before if r.get("pdp_sequence_code") not in ids]==[r for r in after if r.get("pdp_sequence_code") not in ids], "UNRELATED_NATIVE_ROWS_CHANGED"
    for record in records:
        check(selected(after,record["lesson_id"]),record,True)
    print("MASS_MAPPING_TEMP_DB_VERIFIED",json.dumps(sorted(ids)),flush=True)
    return sorted(ids)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--year",type=int,choices=(2,3),required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==PIN
    a.output.mkdir(parents=True,exist_ok=True)
    from tools import run_telegram_with_curriculum_api as live
    runtime=live.telegram_runtime
    if a.year in (2,3):
        # Local QA process only. Exact source identity and generic original
        # objective required; this does not install anything in production.
        revisions={}
        applied=set()
        batches=((1,12,"20261130"),(2,11,"20261130"),(3,11,"20261130"),(4,20,"20261201")) if a.year==2 else ((1,8,"20261201"),(2,22,"20261201"))
        for batch,count,stamp in batches:
            proposal_path=Path(__file__).resolve().parents[1]/f"audits/math_legacy_y{a.year}_ordinary_batch{batch:02d}_{stamp}.json"
            proposal=json.loads(proposal_path.read_text(encoding="utf-8"))
            assert proposal["source_commit"]==PIN and proposal["status"]=="QA_HOLD"
            assert len(proposal["records"])==count
            for record in proposal["records"]:
                assert record["ready"] is False and record["lesson_id"] not in revisions
                revisions[record["lesson_id"]]=record
        assert len(revisions)==(54 if a.year==2 else 30)
        followup_path=Path(__file__).resolve().parents[1]/"audits/math_legacy_y23_pdf_subclause_content_followup_20261201.json"
        followup=json.loads(followup_path.read_text(encoding="utf-8"))
        assert followup["source_commit"]==PIN and followup["status"]=="QA_HOLD" and len(followup["records"])==4
        exact_original={
            "MT2-PDP-002":"Pada akhir pembelajaran, murid dapat menunjukkan penguasaan berkaitan Kenali Nombor berdasarkan Standard Pembelajaran yang dipilih.",
            "MT3-PDP-009":"Pada akhir PdP, murid dapat membilang nombor hingga 10 000, menyusun sekurang-kurangnya lima nombor mengikut tertib menaik atau menurun, dan melengkapkan urutan nombor yang diberi dengan betul.",
            "MT3-PDP-041":"Pada akhir pembelajaran, murid dapat menunjukkan penguasaan berkaitan Tambah Pecahan berdasarkan Standard Pembelajaran yang dipilih.",
            "MT3-PDP-043":"Pada akhir pembelajaran, murid dapat menunjukkan penguasaan berkaitan Tolak Pecahan berdasarkan Standard Pembelajaran yang dipilih.",
        }
        assert {r["lesson_id"] for r in followup["records"]}==set(exact_original)
        for record in followup["records"]:
            assert record["ready"] is False
            if record["lesson_id"].startswith(f"MT{a.year}-PDP-"):
                assert record["lesson_id"] not in revisions
                revisions[record["lesson_id"]]=record
        assert len(revisions)==(55 if a.year==2 else 33)
        mass_records=[]
        if a.year==2:
            mass_path=Path(__file__).resolve().parents[1]/"audits/math_legacy_y2_jisim_source_mapping_20261201.json"
            mass=json.loads(mass_path.read_text(encoding="utf-8"))
            assert mass["source_commit"]==PIN and mass["status"]=="QA_HOLD" and mass["ready"] is False
            mass_records=mass["records"]
            assert len(mass_records)==2 and all(m["ready"] is False for m in mass_records)
            first,second=mass_records
            assert first["lesson_id"]=="MT2-PDP-088" and second["lesson_id"]=="MT2-PDP-089"
            assert revisions[first["lesson_id"]]["sp"]==first["original_sp"]
            revisions[first["lesson_id"]]={**revisions[first["lesson_id"]],"sp":first["proposed_sp"],"mapping_rehearsal":True}
            assert second["lesson_id"] not in revisions
            revisions[second["lesson_id"]]={"lesson_id":second["lesson_id"],"title":second["proposed_title"],"sk":second["sk"],"sp":second["proposed_sp"],"objective":second["proposed_objective"],"criteria":second["criteria"],"activities":second["activities"],"induction":"Guru bandingkan dua bungkusan berlainan saiz; murid ramal jisim dengan objek rujukan.","closure":"Murid nyatakan sebab anggaran boleh berbeza daripada timbangan sebenar.","materials":"Penimbang, bungkusan tanpa label, objek rujukan, jadual rekod","ready":False,"mapping_rehearsal":True}
            assert len(revisions)==56
        def parse_standard_codes(value):
            return {c.strip() for c in str(value or "").split(";") if c.strip()}
        original_rows=runtime._rph_rows
        def proposed_rows(state,*args,**kwargs):
            rows=original_rows(state,*args,**kwargs)
            edit=revisions.get(state.get("pdp_sequence_code"))
            if not edit or state.get("subject")!="Matematik" or state.get("year")!=f"Tahun {a.year}":
                return rows
            if state.get("pdp_title")!=edit["title"]:
                return rows
            pairs=state.get("_rph_verified_display_standard_pairs") or []
            for key in ("sk","sp"):
                actual=set().union(*(parse_standard_codes(pair.get(key+"_code")) for pair in pairs))
                if actual!=parse_standard_codes(edit[key]):
                    return rows
            original_objective=str(rows.get("OBJEKTIF PEMBELAJARAN",""))
            if edit["lesson_id"] in exact_original:
                if original_objective!=exact_original[edit["lesson_id"]]:
                    return rows
            elif not edit.get("mapping_rehearsal") and "menunjukkan pengetahuan atau kemahiran berdasarkan" not in original_objective:
                return rows
            applied.add(edit["lesson_id"])
            phases="\n\n".join("Aktiviti "+str(i)+" – "+label+"\n"+content for i,(label,content) in enumerate(zip(("Penerangan berpandu","Latihan pasangan","Pentaksiran individu"),edit["activities"]),1))
            return {**rows,"OBJEKTIF PEMBELAJARAN":edit["objective"],"KRITERIA KEJAYAAN":edit["criteria"],
                    "SET INDUKSI":edit["induction"],"AKTIVITI UTAMA":phases,"PENUTUP":edit["closure"],
                    "BAHAN BANTU MENGAJAR":edit["materials"]+"; "+str(rows.get("BAHAN BANTU MENGAJAR","")),
                    "PENTAKSIRAN":edit["activities"][2]}
        runtime._rph_rows=proposed_rows
    # Exact observed code-only strings in four original audit PDFs.
    # Keep each Roman-numeral subclause, not just its numeric parent.
    # Local QA only, with the existing document quality check unchanged.
    compound_codes={
        2:("1.1.1(i);1.1.1(ii);1.1.1(iii)",),
        3:("1.1.1(i);1.1.1(ii);1.1.1(iii);1.4.1",
           "3.1.5(i);3.1.5(ii);3.1.5(iii)",
           "3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(iv)")
    }
    approved={tuple(x.strip() for x in v.split(";")) for v in compound_codes[a.year]}
    previous_dedup=runtime._dedup_standard_lines_v25216
    def preserve_exact_subclauses(value):
        if isinstance(value,str):
            pieces=tuple(x.strip() for x in re.split(r"[;\n]+",value) if x.strip())
            if pieces in approved:
                return "; ".join(pieces)
        return previous_dedup(value)
    runtime._dedup_standard_lines_v25216=preserve_exact_subclauses
    temp,path=database()
    rows=[]
    try:
        runtime.DB_PATH=str(path)
        runtime.CIKGULAJU_DB_V2600_ACTIVE=True
        mapping_rehearsed=rehearse_mass_mapping(path,runtime,mass_records) if mass_records else []
        os.environ["CIKGULAJU_WEB_NATIVE_RPH_ENABLED"]="1"
        os.environ["CIKGULAJU_AUTHORITATIVE_API_TOKEN"]=AUTH
        app=Flask("private_math_legacy_audit")
        app.register_blueprint(create_native_sequence_rph_blueprint(runtime))
        client=app.test_client()
        headers={"Authorization":"Bearer "+AUTH}
        query={"year":a.year,"subject":"MATH"}
        def get(endpoint,params):
            res=client.get(ROUTE+"/"+endpoint,query_string=params,headers=headers)
            assert res.status_code==200,(endpoint,res.status_code,res.get_json(silent=True))
            return res.get_json()
        from web.telegram_verified_sequence_rph_bridge import _source,_unit_catalog,_available_groups
        source,units=_source(runtime,a.year,"MATH")
        catalog=_unit_catalog(units)
        choices=[]
        for unit in catalog:
            for lesson,group in _available_groups(source,unit,a.year,"MATH").items():
                choices.append((unit["value"],lesson,group))
        assert choices and len({(u,l) for u,l,_ in choices})==len(choices)
        for i,(unit,lesson,group) in enumerate(choices,1):
            row={"lesson_id":lesson,"unit":unit,"title":group[0].get("pdp_title"),"issues":[],"ready":False}
            selection={**query,"unit":unit,"lesson":lesson}
            # Inspect source rows separately from the actual delivery check.
            # This is an offline diagnostic on the temporary source database.
            row["source_standards"]=[{"sk":g.get("sk_code"),"sp":g.get("sp_code")} for g in group]
            print("LEGACY_SOURCE_IDENTITY",json.dumps({"lesson_id":lesson,"title":row["title"],"standards":row["source_standards"],"textbook_refs":list(dict.fromkeys(str(g.get("textbook_ref") or "") for g in group)),"skill_metadata":list(dict.fromkeys(str(g.get("skill_metadata") or "") for g in group))},ensure_ascii=False),flush=True)
            try:
                from web.telegram_verified_sequence_rph_bridge import _build_state,_source_text
                state=_build_state(runtime,a.year,"MATH",unit,lesson,{"class":"","date":"","time":"08:00 - 09:00","students":""})
                native=_source_text(runtime,state)
                fields=runtime._rph_rows(state,native)
                wanted=("STANDARD KANDUNGAN","STANDARD PEMBELAJARAN","OBJEKTIF PEMBELAJARAN","KRITERIA KEJAYAAN","SET INDUKSI","AKTIVITI UTAMA","PENUTUP","PENTAKSIRAN")
                row["source_fields"]={k:str(fields.get(k,"")) for k in wanted}
            except Exception as exc:
                row["source_error"]=type(exc).__name__+":"+str(exc)[:150]
                print("SOURCE_DIAGNOSTIC",lesson,row["source_error"],flush=True)
            teacher={"class":f"{a.year} Amanah","date":"2027-02-01","time":"08:00 - 09:00","students":"30","reflection":"Semak hasil murid."}
            stem=f"Y{a.year}_{i:03d}"
            for fmt in ("word","pdf"):
                try:
                    res=client.post(ROUTE+"/render",headers=headers,json={"selection":selection,"teacher":teacher,"format":fmt})
                    if res.status_code!=200:
                        row["issues"].append(f"{fmt}:HTTP_{res.status_code}:{res.get_json(silent=True)}")
                        continue
                    data=res.data
                    ext=".docx" if fmt=="word" else "_native.pdf"
                    (a.output/(stem+ext)).write_bytes(data)
                    text,geometry=inspect(data,fmt)
                    folded=" ".join(text.casefold().split())
                    row[fmt+"_sha256"]=hashlib.sha256(data).hexdigest()
                    if lesson in revisions:
                        objective=" ".join(revisions[lesson]["objective"].casefold().split())
                        if objective not in folded:
                            row["issues"].append(fmt+"_REVISED_OBJECTIVE_NOT_FOUND")
                    if geometry is False: row["issues"].append("NATIVE_PDF_PAGE_GEOMETRY")
                    for label in ("standard kandungan","standard pembelajaran","refleksi",teacher["class"].casefold()):
                        if label not in folded: row["issues"].append(fmt+"_MISSING_"+label)
                    # Each semicolon-separated source SP must be checked independently.
                    expected_sp_codes={c.strip().casefold() for g in group for c in str(g.get("sp_code") or "").split(";") if c.strip()}
                    if lesson in mapping_rehearsed:
                        if re.search(r"(?<![\d.])6\.2\.1(?![\d.])",folded):
                            row["issues"].append(fmt+"_STALE_SP_6.2.1")
                    for code in sorted(expected_sp_codes):
                        pattern=re.escape(code).replace(r"\(",r"\s*\(")
                        if not re.search(r"(?<![\d.])"+pattern+r"(?![\d.])",folded):
                            row["issues"].append(fmt+"_MISSING_SP_"+code)
                except Exception as e:
                    row["issues"].append(fmt+":"+type(e).__name__+":"+str(e)[:180])
            row["stem"]=stem
            rows.append(row)
    finally:
        temp.cleanup()
    files=list(a.output.glob("*.docx"))
    if files:
        subprocess.run(["libreoffice","-env:UserInstallation=file:///tmp/lo-math-legacy-"+str(a.year),"--headless","--convert-to","pdf","--outdir",str(a.output),*[str(x) for x in files]],check=True,timeout=600)
    for row in rows:
        try:
            _,geometry=inspect((a.output/(row["stem"]+".pdf")).read_bytes(),"pdf")
            if not geometry: row["issues"].append("WORD_PRINT_PAGE_GEOMETRY")
        except Exception as e: row["issues"].append("WORD_PRINT_ERROR:"+type(e).__name__)
    for row in rows:
        if row["lesson_id"] in revisions and row["lesson_id"] not in applied:
            row["issues"].append("PROPOSAL_NOT_APPLIED")
    report={"mapping_rehearsed":mapping_rehearsed,"proposal_count":len(revisions),"applied_proposal_ids":sorted(applied),"source_commit":PIN,"status":"QA_HOLD","year":a.year,"curriculum":"KSSR SK legacy, non-DPK","count":len(rows),"technical_pass":sum(not r["issues"] for r in rows),"records":rows,"ready":False}
    (a.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("LEGACY SK MATH",a.year,report["technical_pass"],"/",len(rows),flush=True)
    for row in rows:
        if row["issues"]:
            print(row["lesson_id"],row["issues"],flush=True)
            fields=row.get("source_fields",{})
            print("SOURCE_REVIEW",row["lesson_id"],json.dumps({k:fields.get(k,"") for k in ("STANDARD KANDUNGAN","STANDARD PEMBELAJARAN","OBJEKTIF PEMBELAJARAN","KRITERIA KEJAYAAN")},ensure_ascii=False),flush=True)
    assert len(rows)==111 and set(revisions)==applied and all(not r["issues"] for r in rows),"Review defects; no production mutation"
if __name__=="__main__": main()
