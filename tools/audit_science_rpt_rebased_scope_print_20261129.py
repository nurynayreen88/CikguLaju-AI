"""Verify 175 cross-version matches and print five unallocated scope proposals.
No timetable assignment, native registration, release or original document modification.
"""
import argparse, json, subprocess, tempfile
from pathlib import Path
from hashlib import sha256
from docx import Document
from web.rph_5p_v5_layout import FIELDS, PHASE_KEYS, Palette, render_word
from tools.audit_science_y2_y4_native_pdf_20261128 import render_pdf
from tools.audit_science_5p_layout_fixtures_20261128 import inspect_pdf
from tools.audit_science_rpt_native_crosswalk_20261129 import normalized
ROOT=Path(__file__).resolve().parents[1]
DRAFT="DRAF QA - BUKAN UNTUK PdP"

def load(p):return json.loads(p.read_text(encoding="utf-8"))
def main():
    p=argparse.ArgumentParser(); p.add_argument("--crosswalk",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    source=load(a.crosswalk)
    seq=load(ROOT/"audits/rpt_science_y2_y4_197_rebased_order_proposal_20261129.json")["records"]
    idx=load(ROOT/"audits/rph_5p_science_y2_y3_y4_consolidated_197_20261128.json")["records"]
    supp=load(ROOT/"audits/rpt_science_y2_y4_six_missing_sp_five_scope_proposals_20261129.json")
    native={r["lesson_id"]:r for r in idx}
    historic={(r["year"],r["historical_id"]):r for r in source["records"] if r.get("historical_id")}
    assert len(native)==197 and len(seq)==197 and len(historic)==175
    assert {r["native_id"] for r in seq}==set(native)
    seen=set(); totals=[]
    for year in (2,3,4):
        rows=[r for r in seq if r["year"]==year]
        assert [r["proposed_order"] for r in rows]==list(range(1,len(rows)+1))
        counts={"year":year,"exact_sp_title":0,"opening":0}
        old_ids=[]
        for r in rows:
            n=native[r["native_id"]]
            assert r["ready"] is False and n["year"]==year and n["sp_codes"]==r["sp_codes"] and n["title"]==r["native_title"]
            assert r["minutes"] is None and r["group_a_dates"] is None and r["group_b_dates"] is None
            if r["old_rpt_id"] is None:
                assert n["opening"] and r["kind"]=="OPENING_ADDITION"
                counts["opening"]+=1
                continue
            k=(year,r["old_rpt_id"]); h=historic[k]
            assert k not in seen; seen.add(k); old_ids.append(k[1])
            assert r["native_id"]!=r["old_rpt_id"]
            assert r["sp_codes"]==[h["historical_sp"]]
            assert normalized(r["native_title"])==normalized(h["historical_raw_title"])
            counts["exact_sp_title"]+=1
        assert old_ids==sorted(old_ids)
        assert counts["opening"]=={2:7,3:9,4:6}[year]
        assert counts["exact_sp_title"]=={2:51,3:45,4:79}[year]
        assert all(r["kind"]=="OPENING_ADDITION" for r in rows[:counts["opening"]])
        totals.append(counts)
    assert seen==set(historic)
    assert sum(r["kind"]=="DSKP_TEXT_HOLD" for r in seq)==1
    assert sum(r["kind"]=="CODE_PRESERVING_TITLE_REPAIR" for r in seq)==9
    scopes=supp["records"]; assert len(scopes)==5
    for y in (2,3,4):
        ledger=load(ROOT/f"audits/rph_5p_science_kssr_t{y}_dskp_candidates_20261128.json")
        dskp={d["code"]:d for r in ledger["records"] for d in r["dskp"]}
        dskp.update({r["code"]:r for r in ledger.get("hold",[]) if r.get("code")})
        existing={c for r in seq if r["year"]==y for c in r["sp_codes"]}
        missing=set(dskp)-existing
        proposed=[c for r in scopes if r["year"]==y for c in r["codes"]]
        assert len(proposed)==len(set(proposed)) and set(proposed)==missing
        for r in scopes:
            if r["year"]==y:
                assert r["dskp"]==[dskp[c] for c in r["codes"]]
    colors=[r for r in load(ROOT/"web/rph_login_canonical_layout_20261121.json")["subjects"] if r["subject_code"]=="SCIENCE"]
    assert len(colors)==1
    c=colors[0]; palette=Palette(c["strong"].lstrip("#"),c["tone"].lstrip("#"),c["tone"].lstrip("#"),"9AB2B7")
    words=out/"word";words.mkdir(); converted=out/"converted_pdf";converted.mkdir(); direct=out/"independent_pdf";direct.mkdir()
    issues=[];manifest=[]
    for i,r in enumerate(scopes,1):
        cid=f"QA-SCOPE-{i:02d}"
        try:
            assert r["native_id"] is None and r["minutes"] is None and r["rpt_dates"] is None and r["ready"] is False
            assert len(set(r["phases"].values()))==5
            assert [v["text"] for v in r["ordinary_rph_proposal"]["aktiviti_utama"]]==[r["phases"][k] for k in ("exploration","explanation","elaboration")]
            support=r["support"]
            s=dict(subject="SAINS SK",year=r["year"],lesson_id=cid,curriculum="KSSR",
                topic=r["title"],sk="\n".join(dict.fromkeys(d["sk"] for d in r["dskp"])),
                sp="\n".join(d["code"]+" "+d["sp"] for d in r["dskp"]),
                objective=r["objective"],criteria=r["criterion"],closure=r["closure"],
                aids_pak21_emk="BBM: "+support["bbm"]+"\nPAK21: "+support["pak21"]+"\nEMK: "+support["emk"],
                remedial_enrichment="Pemulihan: "+support["pemulihan"]+"\nPengayaan: "+support["pengayaan"],
                reflection="",reference="Draf QA. Belum diperuntukkan PdP, tempoh, rujukan BT atau tarikh RPT.")
            raw=json.dumps(s,sort_keys=True,ensure_ascii=False).encode()
            comp={k:s[k] for k in ("subject","year","lesson_id","curriculum")}
            comp.update(source_sha256=sha256(raw).hexdigest(),phases=r["phases"])
            heading=f"SAINS SK\nTAHUN {r['year']}\n{DRAFT}"
            path=words/(cid+".docx");path.write_bytes(render_word(s,comp,source_bytes=raw,palette=palette,subject_heading=heading))
            doc=Document(path); assert len(doc.tables)==1 and len(doc.tables[0].rows)==21
            t=doc.tables[0]
            assert t.cell(1,1).text==heading and "Kelas:" in t.cell(1,0).text
            for j,k in enumerate(FIELDS[:5],2):assert t.cell(j,1).text==s[k]
            for j,k in enumerate(PHASE_KEYS):assert t.cell(8+2*j,1).text==comp["phases"][k]
            for j,k in enumerate(FIELDS[5:-1],17):assert t.cell(j,1).text==s[k]
            assert t.cell(20,0).text=="Refleksi"
            expected=[DRAFT,*[s[k] for k in FIELDS],*comp["phases"].values(),s["reference"]]
            pdf=direct/(cid+".pdf");pdf.write_bytes(render_pdf(s,comp,raw,dict.fromkeys(("class","date","time","students"),""),palette,heading))
            inspect_pdf(pdf,expected)
            manifest.append({"id":cid,"expected":expected})
        except Exception as e:issues.append({"id":cid,"error":str(e),"stage":"word or native PDF"})
    with tempfile.TemporaryDirectory() as profile:
        paths=sorted(words.glob("*.docx"))
        if paths:subprocess.run(["libreoffice","-env:UserInstallation="+Path(profile).as_uri(),"--headless","--convert-to","pdf","--outdir",str(converted),*map(str,paths)],check=True,timeout=120)
    passed=0
    for r in manifest:
        try:inspect_pdf(converted/(r["id"]+".pdf"),r["expected"]);passed+=1
        except Exception as e:issues.append({"id":r["id"],"error":str(e),"stage":"converted PDF"})
    report={"status":"REBASED_SEQUENCE_AND_SCOPE_PRINT_QA_ONLY","years":totals,"exact_matches":len(seen),
        "opening":22,"scope_proposals":5,"scope_print_passed":passed,"scope_sp":6,"issues":issues,
        "calendar_assigned":False,"academic_approved":False,"release":False}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))
    return int(bool(issues) or passed!=5)
if __name__=="__main__":raise SystemExit(main())
