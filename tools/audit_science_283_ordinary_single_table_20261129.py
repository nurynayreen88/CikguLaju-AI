"""Build and verify all 283 ordinary single-table RPH draft documents.
Native fields are read only from pinned runtime, not live data. No routes or quota mutations.
"""
import argparse,hashlib,json,os,re,socket,subprocess,sys,tempfile,traceback
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from web.rph_5p_v5_layout import Palette
from tools.science_ordinary_single_table_qa import FIELDS,LABELS,TITLE,DRAFT,PROFILE,header,activity_lines,render_word,render_pdf
from tools.audit_science_5p_layout_fixtures_20261128 import inspect_pdf
ROOT=Path(__file__).resolve().parents[1];A=ROOT/"audits"
PIN="495d0b24d5ded8026f5e85cf4b39d45cbe2debb7"
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def deny(*args,**kwargs):raise RuntimeError("Network prohibited in offline QA")
def main():
    p=argparse.ArgumentParser();p.add_argument("--index",type=Path,required=True);p.add_argument("--native-root",type=Path,required=True);p.add_argument("--year",type=int,choices=(2,3,4),required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);native=a.native_root.resolve()
    assert subprocess.check_output(["git","-C",str(native),"rev-parse","HEAD"],text=True).strip()==PIN
    data=read(a.index);assert data["report"]["source_commit"]=="3787985ab714bfc3ef30aa9eb87d810f7e72173a"
    master=[r for r in data["records"] if r["year"]==a.year];assert len(master)=={2:92,3:103,4:88}[a.year]
    ordinary={r["lesson_id"]:r for r in read(A/"rph_science_y2_y4_167_ordinary_5p_sync_proposals_20261128.json")["records"]}
    overlays={r["lesson_id"]:r for r in read(A/"rph_science_y2_y4_167_objective_closure_overlay_20261129.json")["records"]}
    for cid,r in ordinary.items():
        o=overlays[cid];r.update(objective=o["objective"],criterion=o["criterion"],closure=o["closure"],title=r["proposed_title"])
        if r["kind"]=="RESTORE_PINNED_OPENING_PLAN":
            r.setdefault("support",{}).update(bbm=r["source_materials"],pemulihan_pengayaan=r["source_follow_up"])
    retained=read(A/"rph_science_27_retained_ordinary_review_proposals_20261129.json")["records"]
    for r in retained:r["title"]=r["native_title"];ordinary[r["lesson_id"]]=r
    assert len(ordinary)==194
    extras={}
    for name in ("rph_science_y2_27_owner_practice_proposals_20261129.json","rph_science_y3_43_owner_practice_proposals_20261129.json","rph_science_23_owner_grouped_scope_proposals_20261129.json","rph_science_6_owner_missing_sp_proposals_20261129.json","rph_science_y2_sp1016_two_source_resolution_proposals_20261129.json"):
        for r in read(A/name)["records"]:
            k=(r["year"],r["master_slot"]);assert k not in extras;extras[k]=r
    assert len(extras)==101
    support={(r["year"],r["master_slot"]):r for r in read(A/"rph_science_70_owner_practice_support_20261129.json")["records"]}
    idx={r["lesson_id"]:r for r in read(A/"rph_5p_science_y2_y3_y4_consolidated_197_20261128.json")["records"]}
    color=next(r for r in read(ROOT/"web/rph_login_canonical_layout_20261121.json")["subjects"] if r["subject_code"]=="SCIENCE")
    palette=Palette(color["strong"].lstrip("#"),color["tone"].lstrip("#"),color["tone"].lstrip("#"),"9AB2B7")
    os.chdir(native);sys.path.insert(0,str(native))
    for k in list(os.environ):
        if any(t in k.upper() for t in ("TOKEN","SECRET","API_KEY","DATABASE_URL","DB_PATH","WEBHOOK","SUPABASE")):os.environ.pop(k,None)
    import requests
    requests.sessions.Session.request=deny;socket.create_connection=deny;socket.socket.connect=deny;socket.socket.connect_ex=deny
    import app as runtime
    from web.telegram_verified_sequence_rph_bridge import _build_state,_source_text,_resolve
    assert runtime.CIKGULAJU_DB_V2600_ACTIVE
    teacher=dict.fromkeys((*PROFILE,"reflection"),"");profile=dict.fromkeys(PROFILE,"")
    dirs={k:out/k for k in ("word","native_pdf","converted_pdf")}
    for d in dirs.values():d.mkdir()
    issues=[];manifest=[];sources=[]
    for m in master:
        key=(m["year"],m["master_slot"]);cid=f"QA-ORD-Y{key[0]}-{key[1]}"
        try:
            assert m["ready"] is False
            nid=m["candidate_native_id"];before={}
            if nid:
                n=idx[nid];r=ordinary[nid]
                assert r["sp_codes"]==n["sp_codes"]==m["sp_codes"]
                _,_,mapped=_resolve(runtime,a.year,"SCIENCE",n["unit"],nid)
                assert sorted({str(x["sp_code"]) for x in mapped})==sorted(m["sp_codes"])
                st=_build_state(runtime,a.year,"SCIENCE",n["unit"],nid,teacher)
                before=runtime._rph_rows(st,_source_text(runtime,st))
                assert isinstance(before,dict)
            else:
                r=extras[key];assert r["sp_codes"]==m["sp_codes"]
            prop=r["ordinary_rph_proposal"];b={**r.get("support",{})}
            if key in support:b.update(pak21=support[key]["pak21"],emk=support[key]["emk"])
            act="\n".join(x["title"]+"\n"+x["text"] for x in prop["aktiviti_utama"])
            remediation=b.get("pemulihan_pengayaan") or ("Pemulihan: "+b["pemulihan"]+"\nPengayaan: "+b["pengayaan"] if b.get("pemulihan") and b.get("pengayaan") else before.get("PEMULIHAN / PENGAYAAN",""))
            s=dict(subject="SAINS SK",year=a.year,lesson_id=cid,ready=False,source_kind=m["kind"],source_sk=m["source_sk"],source_sp=m["source_sp"],topic=r["title"],sk=m["source_sk"],sp=m["source_sp"],objective=r["objective"],criteria=r["criterion"],induction=prop["set_induksi"],activities=act,assessment=prop["penilaian"],closure=r["closure"],bbm=b.get("bbm") or before.get("BAHAN BANTU MENGAJAR",""),pak21=b.get("pak21") or before.get("KBAT / PAK21",""),emk=b.get("emk") or before.get("EMK / NILAI",""),remedial_enrichment=remediation,reflection="")
            field_map={"SET INDUKSI":"induction","AKTIVITI UTAMA":"activities","PENTAKSIRAN":"assessment","PENUTUP":"closure"}
            for label in r.get("preserve_original_fields",[]):
                assert before.get(label) and label in field_map
                val=before[label]
                if label=="AKTIVITI UTAMA":val=re.sub(r"(?m)^(Aktiviti\s+\d+[^\n]*?)\s*\(\d+\s+minit\)\s*$",r"\1",val)
                s[field_map[label]]=val
            if m["kind"]=="SOURCE_TEXT_PROPOSAL_HELD":
                s["sp"]=m["proposed_sp_display"]+"\n(Cadangan DPK; semakan sumber belum diluluskan.)"
            raw=json.dumps(s,ensure_ascii=False,sort_keys=True).encode()
            sources.append({"source":s,"sha256":hashlib.sha256(raw).hexdigest(),"native_id":nid,"content_refs":m["content_refs"]})
            word=dirs["word"]/(cid+".docx");word.write_bytes(render_word(s,raw=raw,palette=palette,profile=profile))
            doc=Document(word);assert len(doc.tables)==1;table=doc.tables[0]
            assert len(table.rows)==2+len(FIELDS) and table.cell(0,0).text==TITLE
            assert table.cell(0,0).paragraphs[0].alignment==WD_ALIGN_PARAGRAPH.CENTER
            assert table.cell(1,0).text=="Kelas:\nTarikh:\nMasa:\nBil. Murid:" and table.cell(1,1).text==header(s)
            for i,(k,label) in enumerate(zip(FIELDS,LABELS),2):
                assert table.cell(i,0).text==label and table.cell(i,1).text==(s[k] if k!="reflection" else s[k] or "\n\n")
                if k=="activities":
                    for para,(_,strong) in zip(table.cell(i,1).paragraphs,activity_lines(s[k])):
                        assert all(run.bold==strong for run in para.runs if run.text), ("Activity heading formatting",cid,para.text)
                if k=="reflection":assert all(run.font.size is not None and run.font.size.pt==9 for para in table.cell(i,1).paragraphs for run in para.runs), ("Reflection size",cid)
            expected=[TITLE,header(s),*LABELS,*[v for k in FIELDS for v in s[k].splitlines() if v]]
            pdf=dirs["native_pdf"]/(cid+".pdf");pdf.write_bytes(render_pdf(s,raw=raw,palette=palette,profile=profile))
            inspect_pdf(pdf,expected);manifest.append({"id":cid,"expected":expected})
        except Exception as e:issues.append({"id":cid,"stage":"source or Word/native PDF","error":repr(e)[:300],"traceback":traceback.format_exc(limit=3)})
    with tempfile.TemporaryDirectory() as tmp:
        paths=sorted(dirs["word"].glob("*.docx"))
        for i in range(0,len(paths),40):
            subprocess.run(["libreoffice","-env:UserInstallation="+(Path(tmp)/"lo").as_uri(),"--headless","--convert-to","pdf","--outdir",str(dirs["converted_pdf"]),*map(str,paths[i:i+40])],check=True,timeout=240)
    passed=[]
    for r in manifest:
        try:inspect_pdf(dirs["converted_pdf"]/(r["id"]+".pdf"),r["expected"]);passed.append(r["id"])
        except Exception as e:issues.append({"id":r["id"],"stage":"Word converted PDF","error":str(e)[:220]})
    report={"year":a.year,"expected":len(master),"source_records":len(sources),"word_native_pdf_passed":len(manifest),"all_three_passed":len(passed),"issues":issues,"visual_review_pending":True,"academic_approved":False,"production_wrapper_verified":False,"release":False}
    (out/"source_records.json").write_text(json.dumps(sources,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(report,ensure_ascii=False))
    return int(bool(issues) or len(passed)!=len(master))
if __name__=="__main__":raise SystemExit(main())
