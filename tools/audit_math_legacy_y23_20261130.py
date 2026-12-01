"""Read-only audit of ordinary mainstream SK Maths Y2/Y3, never DPK."""
import argparse, hashlib, json, os, subprocess, re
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

def rehearse_source_mapping(path, runtime, records, target_year):
    """QA-only native reader overlay; original SQLite and production remain unchanged."""
    from web.telegram_verified_sequence_rph_bridge import _source
    import copy
    def db_digest():
        h=hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda:f.read(1024*1024),b""):
                h.update(block)
        return h.hexdigest()
    original_db_hash=db_digest()
    before, units_before=_source(runtime,target_year,"MATH")
    before=copy.deepcopy(before)
    units_before=copy.deepcopy(units_before)
    ids={r["lesson_id"] for r in records}
    expected={2:{"MT2-PDP-088","MT2-PDP-089"},3:{"MT3-PDP-009","MT3-PDP-025","MT3-PDP-043"}}[target_year]
    assert ids==expected and len(records)==len(expected)
    changes={r["lesson_id"]:r for r in records}
    def selected(rows,key):
        found=[r for r in rows if r.get("pdp_sequence_code")==key]
        assert len(found)==1, ("SOURCE_ROW_COUNT",key,len(found))
        return found[0]
    def check(row,record,corrected=False):
        assert row.get("sk_code")==record["sk"]
        assert row.get("pdp_title")==record["proposed_title" if corrected else "original_title"]
        assert row.get("sp_code")==record["proposed_sp" if corrected else "original_sp"]
        assert str(row.get("textbook_ref") or "").replace("–","-")==record["original_tb"]
    for record in records:
        check(selected(before,record["lesson_id"]),record)
    # Actual pinned runtime generates these IDs from its catalogue. Raw DB
    # rows did not match the proposed identities, so do not write SQL or
    # imply that a persistent correction has been made.
    original_reader=runtime._sm2542_rows
    def reader(year,subject,*args,**kwargs):
        original=original_reader(year,subject,*args,**kwargs)
        if (year,subject)!=(f"Tahun {target_year}","Matematik"):
            return original
        assert original==before, "NATIVE_CATALOGUE_DRIFT"
        result=[]
        for row in original:
            record=changes.get(row.get("pdp_sequence_code"))
            if record is None:
                result.append(row.copy())
                continue
            check(row,record)
            revised={**row,"pdp_title":record["proposed_title"],"sp_code":record["proposed_sp"],
                "sp_text":record.get("proposed_sp_description") or "; ".join(record["proposed_sp_descriptions"])}
            check(revised,record,True)
            assert {k for k in set(row)|set(revised) if row.get(k)!=revised.get(k)}<={"pdp_title","sp_code","sp_text"}
            result.append(revised)
        return result
    runtime._sm2542_rows=reader
    after,units_after=_source(runtime,target_year,"MATH")
    assert units_after==units_before and len(after)==len(before)
    assert [r.get("pdp_sequence_code") for r in before]==[r.get("pdp_sequence_code") for r in after]
    assert [r for r in before if r.get("pdp_sequence_code") not in ids]==[r for r in after if r.get("pdp_sequence_code") not in ids]
    for record in records:
        check(selected(after,record["lesson_id"]),record,True)
    assert original_reader(f"Tahun {target_year}","Matematik")==before
    assert db_digest()==original_db_hash, "SOURCE_DB_CHANGED"
    print("SOURCE_MAPPING_QA_READER_OVERLAY_VERIFIED",target_year,json.dumps(sorted(ids)),flush=True)
    print("PERSISTENT_SOURCE_MAPPING_UNRESOLVED",target_year,flush=True)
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
        else:
            original=revisions["MT3-PDP-025"]
            blocker=original["academic_blocker"]
            assert original["title"]=="Projek Ria" and original["sk"]=="2.2" and original["sp"]=="2.2.1"
            assert blocker["catalogue_sp"]=="2.2.1" and blocker["textbook_sp"]=="2.2.2" and blocker["textbook_page"]==50
            mass_records=[{"lesson_id":"MT3-PDP-025","sk":"2.2","original_title":"Projek Ria","original_sp":"2.2.1","original_tb":"50","proposed_title":"Projek Ria","proposed_sp":"2.2.2","proposed_sp_description":"Menolak dua nombor daripada satu nombor dalam lingkungan 10 000.","ready":False}]
            revisions["MT3-PDP-025"]={**original,"sp":"2.2.2","objective":blocker["proposed_objective"],"criteria":blocker["proposed_criteria"],"activities":blocker["proposed_activities"],"induction":"Guru tunjuk kad ayat tolak tiga nombor dan minta murid anggar baki.","closure":"Murid semak satu hasil dengan tambah semula kedua-dua nombor yang ditolak.","materials":"Kad ayat matematik, pen papan putih, kalkulator untuk semakan","mapping_rehearsal":True}
            # Printed textbook p14 and DSKP p36: comparison, not matching.
            original=revisions["MT3-PDP-009"]
            blocker=original["academic_blocker"]
            assert original["title"]=="Projek Ria" and original["sk"]=="1.1;1.4"
            assert original["sp"]==blocker["original_sp"]=="1.1.1(i);1.1.1(ii);1.1.1(iii);1.4.1"
            assert blocker["textbook_sp"]=="1.1.1(i);1.1.1(ii);1.1.2(iii);1.4.1"
            mass_records.append({"lesson_id":"MT3-PDP-009","sk":original["sk"],"original_title":original["title"],"original_sp":original["sp"],"original_tb":"14","proposed_title":original["title"],"proposed_sp":blocker["textbook_sp"],"proposed_sp_description":"1.1.1(i) Membaca nombor dalam perkataan; 1.1.1(ii) Menyebut nombor dalam angka; 1.1.2(iii) Membandingkan nilai dua nombor; 1.4.1 Menyatakan nilai tempat dan nilai digit.","ready":False})
            revisions["MT3-PDP-009"]={**original,"sp":blocker["textbook_sp"],"objective":blocker["proposed_objective"],"criteria":blocker["proposed_criteria"],"activities":blocker["proposed_activities"],"induction":"Guru papar dua kad nombor 4 052 dan 4 025; murid sebut dan bandingkan.","closure":"Murid bentang kad nombor serta terangkan nilai digit dan perbandingan.","materials":"Kad angka, carta nilai tempat, kertas warna, gam","mapping_rehearsal":True}
            # Printed p93–94 explicitly selects i, ii, iii and v. Page 95
            # retains the parent SP 3.1.6 in the following PdP, including iv.
            original=revisions["MT3-PDP-043"]
            blocker=original["academic_blocker"]
            assert original["title"]=="Tolak Pecahan" and original["sk"]=="3.1"
            assert original["sp"]==blocker["original_sp"]=="3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(iv)"
            assert blocker["textbook_sp_on_pages"]=="3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(v)"
            mass_records.append({"lesson_id":"MT3-PDP-043","sk":original["sk"],"original_title":original["title"],"original_sp":original["sp"],"original_tb":"93-94","proposed_title":original["title"],"proposed_sp":blocker["textbook_sp_on_pages"],"proposed_sp_description":"Menolak dua pecahan wajar: 3.1.6(i) penyebut sama; 3.1.6(ii) penyebut 2 dengan 4, 6, 8 dan 10; 3.1.6(iii) penyebut 3 dengan 6 dan 9; 3.1.6(v) penyebut 4 dengan 8.","ready":False})
            revisions["MT3-PDP-043"]={**original,"sp":blocker["textbook_sp_on_pages"],"objective":"Pada akhir PdP, murid dapat menolak dua pecahan wajar dengan penyebut sama atau berkaitan (2 dengan 4, 6, 8 atau 10; 3 dengan 6 atau 9; 4 dengan 8).","criteria":"Jawab sekurang-kurangnya tiga daripada empat soalan meliputi empat kumpulan penyebut, dalam bentuk termudah.","activities":["Guru modelkan 7/9−4/9=1/3 dan 7/8−1/2=3/8 melalui jalur pecahan.","Pasangan selesaikan 5/6−1/3 dan 3/4−1/8; murid jelaskan penyebut sepunya.","Murid jawab 7/10−3/10, 5/8−1/2, 7/9−1/3 dan 5/8−1/4. Kunci: 2/5, 1/8, 4/9, 3/8."],"mapping_rehearsal":True}
            assert len(revisions)==33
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
            if edit.get("mapping_rehearsal"):
                pass  # Exact original catalogue identity already verified by the reader overlay.
            elif edit["lesson_id"] in exact_original:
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
           "1.1.1(i);1.1.1(ii);1.1.2(iii);1.4.1",
           "3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(v)",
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
        mapping_rehearsed=rehearse_source_mapping(path,runtime,mass_records,a.year) if mass_records else []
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
                        mapping=next(m for m in mass_records if m["lesson_id"]==lesson)
                        stale_codes=parse_standard_codes(mapping["original_sp"])-parse_standard_codes(mapping["proposed_sp"])
                        for stale in sorted(stale_codes):
                            if re.search(r"(?<![\d.])"+re.escape(stale).replace(r"\(",r"\s*\(")+r"(?![\d.])",folded):
                                row["issues"].append(fmt+"_STALE_SP_"+stale)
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
    report={"mapping_rehearsed":mapping_rehearsed,"mapping_mode":"QA_READER_OVERLAY_ONLY" if mapping_rehearsed else None,"persistent_mapping_verified":False,"proposal_count":len(revisions),"applied_proposal_ids":sorted(applied),"source_commit":PIN,"status":"QA_HOLD","year":a.year,"curriculum":"KSSR SK legacy, non-DPK","count":len(rows),"technical_pass":sum(not r["issues"] for r in rows),"records":rows,"ready":False}
    (a.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("LEGACY SK MATH",a.year,report["technical_pass"],"/",len(rows),flush=True)
    for row in rows:
        if row["issues"]:
            print(row["lesson_id"],row["issues"],flush=True)
            fields=row.get("source_fields",{})
            print("SOURCE_REVIEW",row["lesson_id"],json.dumps({k:fields.get(k,"") for k in ("STANDARD KANDUNGAN","STANDARD PEMBELAJARAN","OBJEKTIF PEMBELAJARAN","KRITERIA KEJAYAAN")},ensure_ascii=False),flush=True)
    assert len(rows)==111 and set(revisions)==applied and all(not r["issues"] for r in rows),"Review defects; no production mutation"
if __name__=="__main__": main()
