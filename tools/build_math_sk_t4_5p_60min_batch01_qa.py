"""Private candidate print QA; never approves or publishes any RPH."""
import argparse, hashlib, importlib.util, json, re, subprocess
from pathlib import Path
from docx import Document
from io import BytesIO
from web.rph_5p_v5_layout import render_word, MATH_V5, PHASE_KEYS
from tools.audit_science_5p_native_pdf_20261128 import render_pdf

ROOT=Path(__file__).resolve().parents[1]
BANK=ROOT/"audits/rph_5p_math_sk_t4_60min_batch01_20261130.json"
FIELD=re.compile(r"^\*\*(.+?):\*\* (.+)$",re.M)
def require(condition,message):
    if not condition:
        raise ValueError(message)
def extract(source_dir):
    p=source_dir/"rph_standalone/matematik/v60_source_loader.py"
    spec=importlib.util.spec_from_file_location("pinned_math_source",p)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.load_year(4)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--batch", choices=("01", "02"), default="01")
    args=parser.parse_args()
    bank = BANK if args.batch == "01" else BANK.with_name(BANK.name.replace("batch01", "batch02"))
    data=json.loads(bank.read_text())
    require(data["status"]=="QA_HOLD","Unexpected approval")
    commit=subprocess.check_output(["git","-C",str(args.source),"rev-parse","HEAD"],text=True).strip()
    require(commit==data["source"]["commit"],"Wrong pinned source")
    raw=(args.source/data["source"]["path"]).read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(blob==data["source"]["blob_sha"],"Source TSV blob drift")
    rows={line.split("|")[0]:line for line in raw.decode().splitlines()}
    originals=extract(args.source)
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    report=[]
    require(len(data["records"])==12,"Unexpected count")
    for item in data["records"]:
        n=item["lesson_id"][-3:]
        require(item["ready"] is False and item["duration_minutes"]==60,"Release or duration drift")
        require(rows[n]==item["original_source_row"],"Original row changed: "+n)
        row=rows[n].split("|")
        source_md=originals[int(n)-1]
        fields=dict(FIELD.findall(source_md))
        require("SK" in fields and "SP" in fields,"Missing original standards: "+n)
        if args.batch == "02":
            require(item["source_markdown_sha256"] == hashlib.sha256(source_md.encode()).hexdigest(), "Original RPH changed: "+n)
            require((item["sk"], item["sp"]) == (fields["SK"].strip(), fields["SP"].strip()), "Standards changed: "+n)
        codes=re.findall(r"\b\d+\.\d+\.\d+(?=\s+—)",fields["SP"])
        require(bool(codes) and all(code.rsplit(".",1)[0]==fields["SK"].strip().split()[0] for code in codes),"Original standard code mismatch: "+n)
        require(item["title"]==row[2] and item["textbook_pages"]==row[1] and item["source_pbd_task"]==row[3] and item["source_pbd_evidence"]==row[4],"Source title or assessment drift: "+n)
        require(sum(item["phase_minutes"])+item["closure_minutes"]==item["duration_minutes"],"Duration mismatch: "+n)
        phases={k:f"({m} minit) "+item["phases"][k] for k,m in zip(PHASE_KEYS,item["phase_minutes"],strict=True)}
        require(set(phases)==set(PHASE_KEYS),"Phase keys mismatch")
        # These are specifically authored candidate additions, not asserted source fields.
        support=item["support"]
        pak=support["pak21"]+" / "+support["emk"]
        remedial,enrichment=support["remedial"],support["enrichment"]
        source={
            "subject":"Matematik","year":4,"lesson_id":item["lesson_id"],"curriculum":"KSSR SK",
            "topic":("Nombor dan operasi" if codes[0].startswith("1.") else "Pecahan, perpuluhan dan peratus")+" / "+row[2],
            "sk":fields["SK"],"sp":fields["SP"],
            "objective":item["objective"] if args.batch == "02" else re.split(r" dan (?:memberikan|menjawab) sekurang-kurangnya",fields["Objektif"],maxsplit=1)[0].rstrip(". "),
            "criteria":item["success_criteria"],
            "closure":f"({item['closure_minutes']} minit) {item.get('closure', 'Murid menjelaskan satu langkah pengiraan atau padanan dan membetulkan respons.')}",
            "aids_pak21_emk":item["proposed_materials"]+" / "+pak,
            "remedial_enrichment":"Pemulihan: "+remedial+" Pengayaan: "+enrichment,
            "reflection":"",
            "reference":"Rujukan: DSKP Matematik Tahun 4; Buku Teks hlm. "+row[1]+". DRAF QA DALAMAN — BELUM TERBIT.",
        }
        locked=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
        companion={k:source[k] for k in ("subject","year","lesson_id","curriculum")}
        companion.update(source_sha256=hashlib.sha256(locked).hexdigest(),phases=phases)
        (out/(n+"_source.json")).write_bytes(locked)
        for mode,profile in (("blank",{}),("manual",{"class":"4 Amanah","date":"1/2/2027","time":"8.00–9.00","students":"30"})):
            doc=render_word(source,companion,source_bytes=locked,palette=MATH_V5,subject_heading="MATEMATIK SK\nTAHUN 4",profile=profile)
            parsed=Document(BytesIO(doc))
            require(len(parsed.tables)==1 and len(parsed.tables[0].rows)==21,"Wrong V5 table")
            for i,k in enumerate(PHASE_KEYS):
                require(parsed.tables[0].cell(8+i*2,1).text==phases[k],"Phase content drift")
            (out/(n+"_"+mode+".docx")).write_bytes(doc)
            native_profile={k:profile.get(k,"") for k in ("class","date","time","students")}
            (out/(n+"_"+mode+"_native.pdf")).write_bytes(render_pdf(source,companion,locked,native_profile,MATH_V5,"MATEMATIK SK\nTAHUN 4"))
        report.append({"id":item["lesson_id"],"sp_codes":codes,"duration_minutes":60,"original_markdown_sha256":hashlib.sha256(source_md.encode()).hexdigest(),"source_record_sha256":companion["source_sha256"],"ready":False,"status":"QA_HOLD","proposed_support_fields":True,"native_identity_pending":True})
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
