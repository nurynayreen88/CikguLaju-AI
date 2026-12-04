"""Offline ordinary native renderer QA: 27 reviewed retained identities.
No changes to production modules, DB, accounts, credits or source content.
The temporary row adapter is confined to a single test process and restored.
"""
import argparse,copy,hashlib,json,os,re,socket,subprocess,sys,tempfile,unicodedata
from pathlib import Path
from shutil import copy2
import fitz
from docx import Document
ROOT=Path(__file__).resolve().parents[1]
PIN="495d0b24d5ded8026f5e85cf4b39d45cbe2debb7"
BLOB="a7180e112ec0ca3f36dad444c13332729f59e3ea"
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def norm(s):return re.sub(r"\s+"," ",unicodedata.normalize("NFKC",s)).strip().casefold()
def deny(*args,**kw):raise RuntimeError("Network forbidden in QA")
def inspect_pdf(path,expected):
    with fitz.open(path) as d:
        assert len(d)==1,"not one page"
        p=d[0];assert abs(p.rect.width-595.28)<2 and abs(p.rect.height-841.89)<2
        text=norm(re.sub(r"(?<=\w)-[ \t]*\n[ \t]*(?=\w)","-",p.get_text()))
        for label,value in expected.items():
            assert norm(value) in text,"Missing "+label
        for b in p.get_text("blocks"):
            assert b[0]>=-1 and b[1]>=-1 and b[2]<=p.rect.width+1 and b[3]<=p.rect.height+1
def main():
    p=argparse.ArgumentParser();p.add_argument("--native-root",type=Path,required=True);p.add_argument("--year",type=int,choices=(2,3,4),required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    native=a.native_root.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    assert subprocess.check_output(["git","-C",str(native),"rev-parse","HEAD"],text=True).strip()==PIN
    blob=(native/"app.py").read_bytes()
    assert hashlib.sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest()==BLOB
    aud=ROOT/"audits"; proposals=read(aud/"rph_science_27_retained_ordinary_review_proposals_20261129.json")["records"]
    overlays={r["lesson_id"]:r for r in proposals}
    index={r["lesson_id"]:r for r in read(aud/"rph_5p_science_y2_y3_y4_consolidated_197_20261128.json")["records"]}
    rows=[r for r in proposals if r["year"]==a.year];assert len(rows)=={2:7,3:12,4:8}[a.year]
    os.chdir(native);sys.path.insert(0,str(native))
    for k in list(os.environ):
        if any(t in k.upper() for t in ("TOKEN","SECRET","API_KEY","DATABASE_URL","DB_PATH","WEBHOOK","SUPABASE")):os.environ.pop(k,None)
    import requests
    requests.sessions.Session.request=deny;socket.create_connection=deny;socket.socket.connect=deny;socket.socket.connect_ex=deny
    import app as runtime
    from web.telegram_verified_sequence_rph_bridge import _build_state,_source_text,_resolve
    assert runtime.CIKGULAJU_DB_V2600_ACTIVE
    original=runtime._rph_rows
    worddir=out/"word";worddir.mkdir();pdfdir=out/"native_pdf";pdfdir.mkdir();converted=out/"converted_pdf";converted.mkdir()
    issues=[];rendered=[];expect={}
    teacher=dict.fromkeys(("class","date","time","students","reflection"),"")
    for r in rows:
        cid=r["lesson_id"];o=overlays[cid]
        try:
            assert not r["ready"] and not o["ready"] and o["sp_codes"]==r["sp_codes"]
            n=index[cid];assert n["sp_codes"]==r["sp_codes"] and n["year"]==a.year
            assert n["draft_blob"]==r["source_draft_blob"]
            _,_,mapped=_resolve(runtime,a.year,"SCIENCE",n["unit"],cid)
            assert sorted({str(x["sp_code"]) for x in mapped})==sorted(r["sp_codes"])
            st=_build_state(runtime,a.year,"SCIENCE",n["unit"],cid,teacher);source=_source_text(runtime,st)
            before=original(st,source)
            assert isinstance(before,dict)
            proposal=r["ordinary_rph_proposal"];support=r.get("support",{})
            patch={"TAJUK":r["native_title"],"OBJEKTIF PEMBELAJARAN":o["objective"],"KRITERIA KEJAYAAN":o["criterion"],
                "SET INDUKSI":proposal["set_induksi"],"AKTIVITI UTAMA":"\n".join(x["title"]+"\n"+x["text"] for x in proposal["aktiviti_utama"]),
                "PENUTUP":o["closure"],"PENTAKSIRAN":proposal["penilaian"]}
            # No generic support replacements when a source-restoration row lacks
            # individual support keys: preserve actual fields and flag for review.
            for label,key in (("BAHAN BANTU MENGAJAR","bbm"),("EMK / NILAI","emk"),("KBAT / PAK21","pak21")):
                if support.get(key):patch[label]=support[key]
            if support.get("pemulihan") and support.get("pengayaan"):
                patch["PEMULIHAN / PENGAYAAN"]="Pemulihan: "+support["pemulihan"]+"\nPengayaan: "+support["pengayaan"]
            if support.get("pemulihan_pengayaan"):patch["PEMULIHAN / PENGAYAAN"]=support["pemulihan_pengayaan"]
            preserved=r.get("preserve_original_fields",[])
            for label in preserved:
                assert label in before and before[label]
                patch[label]=before[label]
            expected={k:patch[k] for k in ("OBJEKTIF PEMBELAJARAN","KRITERIA KEJAYAAN","PENUTUP")}
            if "AKTIVITI UTAMA" in preserved:
                expected["AKTIVITI UTAMA"]=before["AKTIVITI UTAMA"]
            else:
                for i,v in enumerate(proposal["aktiviti_utama"]):expected["Aktiviti "+str(i+1)]=v["text"]
            for label in preserved:
                # Native renderer intentionally strips fixed minutes from activity headings.
                # Preserve every other character and all activity body sentences.
                expected[label]=re.sub(r"(?m)^(Aktiviti\s+\d+[^\n]*?)\s*\(\d+\s+minit\)\s*$",r"\1",before[label]) if label=="AKTIVITI UTAMA" else before[label]
            calls=[0]
            def qa_rows(state,text,*args,**kwargs):
                assert state.get("pdp_sequence_code")==cid and text==source
                values=original(state,text,*args,**kwargs);calls[0]+=1
                return {**values,**patch}
            runtime._rph_rows=qa_rows
            try:
                for fmt,fn,dest in (("docx",runtime.create_word_file,worddir),("pdf",runtime.create_pdf_file,pdfdir)):
                    output=Path(fn(copy.deepcopy(st),source,"qaordinary_"+cid+"_"+fmt))
                    try:copy2(output,dest/(cid+"."+fmt))
                    finally:output.unlink(missing_ok=True)
            finally:runtime._rph_rows=original
            assert calls[0]>=2,"renderer bypassed test adapter"
            doc=Document(worddir/(cid+".docx"))
            text=norm("\n".join(p.text for p in doc.paragraphs)+"\n"+"\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells))
            for label,value in expected.items():assert norm(value) in text,"Word missing "+label
            inspect_pdf(pdfdir/(cid+".pdf"),expected)
            expect[cid]=expected;rendered.append(cid)
        except Exception as exc:issues.append({"id":cid,"stage":"native word/pdf","error":str(exc)[:200]})
        finally:runtime._rph_rows=original
    # Keep failures visible; never replace failed documents with fixtures.
    with tempfile.TemporaryDirectory() as profile:
        paths=sorted(worddir.glob("*.docx"))
        if paths:subprocess.run(["libreoffice","-env:UserInstallation="+Path(profile).as_uri(),"--headless","--convert-to","pdf","--outdir",str(converted),*map(str,paths)],check=True,timeout=600)
    passed=[]
    for cid in rendered:
        try:inspect_pdf(converted/(cid+".pdf"),expect[cid]);passed.append(cid)
        except Exception as exc:issues.append({"id":cid,"stage":"converted PDF","error":str(exc)[:200]})
    report={"year":a.year,"expected":len(rows),"native_word_pdf_passed":len(rendered),"all_three_passed":len(passed),"issues":issues,"source_commit":PIN,"production_wrapper_verified":False,"premium_layout_verified":False,"academic_approved":False,"release":False}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(report,ensure_ascii=False))
    return int(len(passed)!=len(rows))
if __name__=="__main__":raise SystemExit(main())
