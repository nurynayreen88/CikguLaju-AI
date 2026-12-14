"""Verify all 71 owner practice slots; render 70 draft 5P plans, leave one held.
No native registration, timetable assignment, academic approval or release.
"""
import json,sys,subprocess,tempfile
from pathlib import Path
from hashlib import sha256
from docx import Document
from web.rph_5p_v5_layout import FIELDS,PHASE_KEYS,Palette,render_word
from tools.audit_science_y2_y4_native_pdf_20261128 import render_pdf
from tools.audit_science_5p_layout_fixtures_20261128 import inspect_pdf
ROOT=Path(__file__).resolve().parents[1]
DRAFT="DRAF QA - BUKAN UNTUK PdP"
def load(path):return json.loads(path.read_text(encoding="utf-8"))
def main():
    source=load(Path(sys.argv[1]));out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
    assert source["report"]["source_commit"]=="3787985ab714bfc3ef30aa9eb87d810f7e72173a"
    master={(r["year"],r["master_slot"]):r for r in source["records"] if r["practice"]}
    assert len(master)==71
    a=ROOT/"audits"
    y2=load(a/"rph_science_y2_27_owner_practice_proposals_20261129.json")
    y3=load(a/"rph_science_y3_43_owner_practice_proposals_20261129.json")
    support={(r["year"],r["master_slot"]):r for r in load(a/"rph_science_70_owner_practice_support_20261129.json")["records"]}
    rows=y2["records"]+y3["records"]; keys={(r["year"],r["master_slot"]) for r in rows}
    held=y2["hold"];assert len(held)==1 and held[0]["sp_codes"]==["10.1.6"]
    h=(held[0]["year"],held[0]["master_slot"]);assert master[h]["sp_codes"]==held[0]["sp_codes"] and held[0]["ready"] is False
    assert len(rows)==len(keys)==len(support)==70 and keys==set(support) and set(master)-keys=={h}
    c=next(r for r in load(ROOT/"web/rph_login_canonical_layout_20261121.json")["subjects"] if r["subject_code"]=="SCIENCE")
    palette=Palette(c["strong"].lstrip("#"),c["tone"].lstrip("#"),c["tone"].lstrip("#"),"9AB2B7")
    words=out/"word";words.mkdir();converted=out/"converted_pdf";converted.mkdir();direct=out/"independent_pdf";direct.mkdir()
    issues=[];manifest=[];identity=0
    for r in rows:
        key=(r["year"],r["master_slot"]);m=master[key];s=support[key];cid=f"QA-PRACTICE-Y{key[0]}-{key[1]}"
        try:
            assert r["sp_codes"]==m["sp_codes"]==s["sp_codes"] and not r["ready"] and not s["ready"]
            assert r["native_id"] is None and r["minutes"] is None
            assert r["objective"]!=r["criterion"] and len(set(r["phases"].values()))==5
            assert [x["text"] for x in r["ordinary_rph_proposal"]["aktiviti_utama"]]==[r["phases"][k] for k in ("exploration","explanation","elaboration")]
            assert r["ordinary_rph_proposal"]["penilaian"]==r["phases"]["evaluation"]
            assert r["ordinary_rph_proposal"]["penutup"]==r["closure"]
            identity+=1
            b={**r["support"],"emk":s["emk"],"pak21":s["pak21"]}
            assert all(b[k].strip() for k in ("bbm","emk","pak21","pemulihan","pengayaan"))
            payload=dict(subject="SAINS SK",year=r["year"],lesson_id=cid,curriculum="KSSR",topic=r["title"],sk=m["sk"],sp=m["sp"],objective=r["objective"],criteria=r["criterion"],closure=r["closure"],aids_pak21_emk="BBM: "+b["bbm"]+"\nPAK21: "+b["pak21"]+"\nEMK: "+b["emk"],remedial_enrichment="Pemulihan: "+b["pemulihan"]+"\nPengayaan: "+b["pengayaan"],reflection="",reference="Draf QA pengukuhan/PBD. Tempoh, tarikh dan padanan penjana belum disahkan.")
            raw=json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()
            comp={k:payload[k] for k in ("subject","year","lesson_id","curriculum")};comp.update(source_sha256=sha256(raw).hexdigest(),phases=r["phases"])
            heading=f"SAINS SK\nTAHUN {r['year']}\n{DRAFT}"
            path=words/(cid+".docx");path.write_bytes(render_word(payload,comp,source_bytes=raw,palette=palette,subject_heading=heading))
            doc=Document(path);assert len(doc.tables)==1 and len(doc.tables[0].rows)==21
            t=doc.tables[0]
            assert t.cell(1,1).text==heading and "Kelas:" in t.cell(1,0).text
            for j,k in enumerate(FIELDS[:5],2):assert t.cell(j,1).text==payload[k]
            for j,k in enumerate(PHASE_KEYS):assert t.cell(8+2*j,1).text==comp["phases"][k]
            for j,k in enumerate(FIELDS[5:-1],17):assert t.cell(j,1).text==payload[k]
            assert t.cell(20,0).text=="Refleksi"
            expected=[DRAFT,*[payload[k] for k in FIELDS],*comp["phases"].values(),payload["reference"]]
            pdf=direct/(cid+".pdf");pdf.write_bytes(render_pdf(payload,comp,raw,dict.fromkeys(("class","date","time","students"),""),palette,heading));inspect_pdf(pdf,expected)
            manifest.append({"id":cid,"expected":expected})
        except Exception as e:issues.append({"id":cid,"error":str(e),"stage":"identity or word/native PDF"})
    with tempfile.TemporaryDirectory() as profile:
        paths=sorted(words.glob("*.docx"))
        if paths:subprocess.run(["libreoffice","-env:UserInstallation="+Path(profile).as_uri(),"--headless","--convert-to","pdf","--outdir",str(converted),*map(str,paths)],check=True,timeout=600)
    passed=0
    for r in manifest:
        try:inspect_pdf(converted/(r["id"]+".pdf"),r["expected"]);passed+=1
        except Exception as e:issues.append({"id":r["id"],"error":str(e),"stage":"converted PDF"})
    report={"master_practice":71,"held":1,"drafts":70,"exact_identity_verified":identity,"three_format_5p_passed":passed,"ordinary_print_verified":False,"issues":issues,"academic_approved":False,"release":False}
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(report,ensure_ascii=False))
    return int(bool(issues) or identity!=70 or passed!=70)
if __name__=="__main__":raise SystemExit(main())
