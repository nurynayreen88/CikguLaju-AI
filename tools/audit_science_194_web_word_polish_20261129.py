"""Offline ordinary renderer and Web Word cosmetic pipeline QA: 194 reviewed identities.
No changes to production modules, DB, accounts, credits or source content.
The temporary row adapter is confined to a single test process and restored.
"""
import argparse,copy,hashlib,json,os,re,socket,subprocess,sys,tempfile,unicodedata
from io import BytesIO
from zipfile import ZipFile
from lxml import etree
from docx.oxml.ns import qn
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
    base=read(aud/"rph_science_y2_y4_167_ordinary_5p_sync_proposals_20261128.json")["records"]
    original_overlays={r["lesson_id"]:r for r in read(aud/"rph_science_y2_y4_167_objective_closure_overlay_20261129.json")["records"]}
    for r in base:
        o=original_overlays[r["lesson_id"]]
        r.update(objective=o["objective"],criterion=o["criterion"],closure=o["closure"],native_title=r["proposed_title"])
        if r["kind"]=="RESTORE_PINNED_OPENING_PLAN":
            r.setdefault("support",{}).update(bbm=r["source_materials"],pemulihan_pengayaan=r["source_follow_up"])
    proposals+=base
    assert len(proposals)==len({r["lesson_id"] for r in proposals})==194
    overlays={r["lesson_id"]:r for r in proposals}
    index={r["lesson_id"]:r for r in read(aud/"rph_5p_science_y2_y3_y4_consolidated_197_20261128.json")["records"]}
    rows=[r for r in proposals if r["year"]==a.year];assert len(rows)=={2:57,3:54,4:83}[a.year]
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
    issues=[];rendered=[];expect={};geometry=[]
    # Load exact Web delivery modules from the QA checkout, not historical runtime.
    import importlib.util
    def delivery(name,blob):
        path=ROOT/"web"/(name+".py");raw=path.read_bytes()
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==blob
        spec=importlib.util.spec_from_file_location("qa_delivery_"+name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
    headings=delivery("rph_activity_heading_delivery","ba747fd4f3dc1e37770d57356cf32e9ceb28e619")
    polish=delivery("rph_kp2027_word_polish","2e89f74c3e1295a64f2b4b8ccbcfd33bf4907992")
    teacher=dict.fromkeys(("class","date","time","students","reflection"),"")
    for r in rows:
        cid=r["lesson_id"];o=overlays[cid]
        try:
            assert not r["ready"] and not o["ready"] and o["sp_codes"]==r["sp_codes"]
            n=index[cid];assert n["sp_codes"]==r["sp_codes"] and n["year"]==a.year
            if r.get("kind") not in ("CODE_PRESERVING_TITLE_REPAIR","SAME_SP_SOURCE_REVIEW") and r.get("source_opening_plan_preserved") is not None:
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
            word=worddir/(cid+".docx");raw=word.read_bytes()
            styled=headings.style_word_activity_titles(BytesIO(raw));styled=polish.polish_kssr_word(styled,"SCIENCE").getvalue()
            def signature(data):
                with ZipFile(BytesIO(data)) as z:
                    root=etree.fromstring(z.read("word/document.xml"))
                return tuple(n.text for n in root.iter(qn("w:t"))),tuple(len(list(root.iter(qn("w:"+k)))) for k in ("br","cr","tab"))
            assert signature(raw)==signature(styled),"Web cosmetic pass changed source text"
            word.write_bytes(styled);doc=Document(word)
            label_rows=[(row.cells[0].text, row.cells[0]._tc.xpath("./w:tcPr/w:shd/@w:fill")) for table in doc.tables for row in table.rows if len(row.cells)>1]
            headings_found=[]
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        for para in cell.paragraphs:
                            for run in para.runs:
                                if re.match(r"^\s*Aktiviti\s+\d+",run.text,re.I):headings_found.append(bool(run.bold))
            geometry.append({"id":cid,"tables":len(doc.tables),"word_title_centered":any("RANCANGAN PENGAJARAN HARIAN" in p.text.upper() and p.alignment==1 for p in doc.paragraphs),"shaded_label_rows":sum(bool(fill) for _,fill in label_rows),"activity_heading_runs":len(headings_found),"bold_activity_heading_runs":sum(headings_found),"delivery_bytes_changed":raw!=styled})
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
    report={"year":a.year,"expected":len(rows),"native_word_pdf_passed":len(rendered),"all_three_passed":len(passed),"issues":issues,"source_commit":PIN,"production_wrapper_verified":False,"web_word_cosmetic_modules_verified":True,"premium_layout_verified":False,"geometry":geometry,"academic_approved":False,"release":False}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(report,ensure_ascii=False))
    return int(len(passed)!=len(rows))
if __name__=="__main__":raise SystemExit(main())
