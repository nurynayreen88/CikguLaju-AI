"""Private candidate print QA; never approves or publishes any RPH."""
import argparse, hashlib, importlib.util, json, re, subprocess
from pathlib import Path
from docx import Document
from io import BytesIO
from web.rph_5p_v5_layout import render_word, MATH_V5, PHASE_KEYS
from tools.audit_science_5p_native_pdf_20261128 import render_pdf
from unittest.mock import patch
from web import math_sk_5p_candidate_selection as selection

ROOT=Path(__file__).resolve().parents[1]
BANK=ROOT/"audits/rph_5p_math_sk_t4_batch01_20261130.json"
FIELD=re.compile(r"^\*\*(.+?):\*\* (.+)$",re.M)
SUPPORT={
"044":("Think-Pair-Share; ketelitian dalam pengiraan wang.","Gunakan pecahan 20 + 4 dengan jadual ringgit–sen.","Bandingkan kaedah pecahan faktor dengan bentuk lazim bagi pesanan 28 set."),
"046":("Semakan rakan; tanggungjawab dan ketelitian.","Agihkan jumlah kecil kepada kumpulan sama banyak dahulu.","Bina satu situasi harga seunit dan semak menggunakan darab songsang."),
"048":("Perbincangan pasangan; pengurusan kewangan.","Gunakan kad wang masuk dan keluar berwarna berbeza.","Bina rekod tiga urus niaga dan kira baki akhir."),
"050":("Semakan pasangan; ketelitian dalam urus niaga.","Cari nilai seunit menggunakan jadual satu set dahulu.","Bina soalan gabungan darab dan bahagi dengan dua hasil perantaraan."),
"055":("Padanan kad secara berpasangan; menghargai kepelbagaian negara.","Padankan tiga kad negara berpandukan gambar dan nama.","Tambah dua kad negara dan mata wang yang telah disahkan guru."),
"063":("Penerangan rakan; menepati masa.","Gunakan jam model dan lompatan ke jam penuh.","Bandingkan dua tempoh pada hari sama dan nyatakan beza."),
"071":("Semakan rakan; ketekunan.","Gunakan carta 1 minggu = 7 hari sebelum operasi.","Bina tempoh dalam minggu dan hari yang boleh dibahagi sama rata."),
"073":("Perbincangan pasangan; pengurusan masa.","Gunakan garis masa berlabel bagi satu perjalanan.","Bandingkan dua perjalanan harian dengan satu hentian rehat."),
}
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
    args=parser.parse_args()
    data=json.loads(BANK.read_text())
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
    require(len(data["records"])==8,"Unexpected count")
    for item in data["records"]:
        n=item["lesson_id"][-3:]
        require(item["ready"] is False and item["duration_minutes"]==30,"Release or duration drift")
        require(rows[n]==item["original_source_row"],"Original row changed: "+n)
        row=rows[n].split("|")
        unit="m"+"a"*24
        identity={"available":True,"year":4,"subject":"MATH","unit":"u"+unit[1:],"token":item["lesson_id"],"topic":item["title"],"unit_title":"Wang" if row[1].startswith("3.") else "Masa dan waktu","standards":[{"sk":sp.rsplit(".",1)[0],"sp":sp} for sp in item["sp_codes"]]}
        with patch.object(selection.native,"_read",return_value=identity),patch.object(selection.native,"verified_native_sequence_available",return_value=True):
            require(selection.select_candidate(4,"MATH",unit,item["lesson_id"])==item,"Selection regression")
        for bad in ({"topic":"Wrong topic"},{"unit":"u"+"b"*24},{"standards":[{"sk":"0.0","sp":"0.0.0"}]}):
            with patch.object(selection.native,"_read",return_value={**identity,**bad}),patch.object(selection.native,"verified_native_sequence_available",return_value=True):
                try: selection.select_candidate(4,"MATH",unit,item["lesson_id"])
                except ValueError: pass
                else: raise ValueError("Native identity gate did not reject drift")
        source_md=originals[int(n)-1]
        fields=dict(FIELD.findall(source_md))
        require("SK" in fields and "SP" in fields,"Missing original standards: "+n)
        codes=re.findall(r"\b\d+\.\d+\.\d+(?=\s+—)",fields["SP"])
        require(codes==item["sp_codes"],"Standard code mismatch: "+n)
        require(sum(item["phase_minutes"])+item["closure_minutes"]==item["duration_minutes"],"Duration mismatch: "+n)
        phases={k:f"({m} minit) "+item["phases"][k] for k,m in zip(PHASE_KEYS,item["phase_minutes"],strict=True)}
        require(set(phases)==set(PHASE_KEYS),"Phase keys mismatch")
        # These are specifically authored candidate additions, not asserted source fields.
        pak,remedial,enrichment=SUPPORT[n]
        source={
            "subject":"Matematik","year":4,"lesson_id":item["lesson_id"],"curriculum":"KSSR SK",
            "topic":"Wang / "+row[3] if row[1].startswith("3.") else "Masa dan waktu / "+row[3],
            "sk":fields["SK"],"sp":fields["SP"],
            "objective":"Murid dapat "+row[3]+" berdasarkan tugasan PBD.",
            "criteria":item["success_criteria"],
            "closure":f"({item['closure_minutes']} minit) Murid menjelaskan satu langkah pengiraan atau padanan dan membetulkan respons.",
            "aids_pak21_emk":row[4]+" / "+pak,
            "remedial_enrichment":"Pemulihan: "+remedial+" Pengayaan: "+enrichment,
            "reflection":"",
            "reference":"Rujukan: DSKP Matematik Tahun 4; Buku Teks hlm. "+row[2]+". DRAF QA DALAMAN — BELUM TERBIT.",
        }
        locked=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
        companion={k:source[k] for k in ("subject","year","lesson_id","curriculum")}
        companion.update(source_sha256=hashlib.sha256(locked).hexdigest(),phases=phases)
        (out/(n+"_source.json")).write_bytes(locked)
        for mode,profile in (("blank",{}),("manual",{"class":"4 Amanah","date":"1/2/2027","time":"8.00–8.30","students":"30"})):
            doc=render_word(source,companion,source_bytes=locked,palette=MATH_V5,subject_heading="MATEMATIK SK\nTAHUN 4",profile=profile)
            parsed=Document(BytesIO(doc))
            require(len(parsed.tables)==1 and len(parsed.tables[0].rows)==21,"Wrong V5 table")
            for i,k in enumerate(PHASE_KEYS):
                require(parsed.tables[0].cell(8+i*2,1).text==phases[k],"Phase content drift")
            (out/(n+"_"+mode+".docx")).write_bytes(doc)
            native_profile={k:profile.get(k,"") for k in ("class","date","time","students")}
            (out/(n+"_"+mode+"_native.pdf")).write_bytes(render_pdf(source,companion,locked,native_profile,MATH_V5,"MATEMATIK SK\nTAHUN 4"))
        report.append({"id":item["lesson_id"],"original_markdown_sha256":hashlib.sha256(source_md.encode()).hexdigest(),"source_record_sha256":companion["source_sha256"],"ready":False,"status":"QA_HOLD","proposed_support_fields":True,"native_identity_pending":True})
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
