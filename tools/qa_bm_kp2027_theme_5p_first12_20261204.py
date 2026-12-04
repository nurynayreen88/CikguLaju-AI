"""Draft-only thematic 5P print QA; never changes production approvals."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import subprocess
from unicodedata import normalize
import fitz
from docx import Document
from web import kp2027_bm_theme_candidate_20261204 as candidate
from web import kp2027_bm_5p as five
from web import kp2027_bm_rpt_aligned as bm
from web.rph_5p_v5_layout import PHASE_KEYS, render_word, validate

PATH = "audits/kp2027_bm_theme_5p_first12_candidates_20261204.json"
PIN = "9568d3ad63346ac8c66be991d9b3d790f2ad22aa"
PROFILE = {"class":"1 Bestari","date":"02/03/2027","time":"08:00 - 09:00","students":"30"}
FIELDS = {"Kelas:":"1 Bestari","Tarikh:":"02/03/2027","Masa:":"08:00 - 09:00","Bil. Murid:":"30"}

def norm(s):
    s = normalize("NFKC",s)
    s = re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", "-", s)
    return re.sub(r"\s+"," ",s).strip()

def check_text(text, source, phases):
    for value in (source["topic"],source["sk"],source["sp"],source["objective"],
                  source["criteria"],source["closure"],*phases.values(),
                  "Penglibatan","Penerokaan","Penerangan","Pengembangan","Penilaian",
                  "Pemulihan","Pengayaan","Refleksi"):
        assert norm(value) in norm(text), f"Missing {value}"

def check_pdf(path,source,phases):
    with fitz.open(path) as pdf:
        assert len(pdf)==1, f"Expected 1 A4 page, got {len(pdf)}"
        p=pdf[0]
        assert abs(p.rect.width-595.28)<2 and abs(p.rect.height-841.89)<2
        check_text(p.get_text(),source,phases)
        for x in p.get_text("blocks"):
            assert x[0]>=0 and x[1]>=0 and x[2]<=p.rect.width+1 and x[3]<=p.rect.height+1

def main():
    data=candidate.read_pinned(PATH,PIN)
    assert data["status"]=="DRAFT_NOT_FOR_PUBLICATION"
    assert data["source_candidate_blob"]==candidate.SPECS[0][3]
    assert data["closure_blob"]==candidate.CLOSURE_BLOB
    legacy=candidate.read_pinned("audits/rph_5p_bm_kp2027_batch01_content_release_review_20261128.json",data["legacy_review_blob"])
    approved=[r["lesson"] for r in legacy["records"] if r["group"]=="A" and r.get("ready") is True and r.get("status")=="APPROVED_FOR_RELEASE"]
    assert sorted(approved)==list(range(1,13))
    assert [r["pdp"] for r in data["records"]]==list(range(1,13))
    out=Path("qa-output/theme-5p")
    out.mkdir(parents=True,exist_ok=True)
    errors=[]
    for row in data["records"]:
        n=row["pdp"]
        try:
            r=candidate.candidate_lesson(n)
            assert row["group"]=="A" and row["ready"] is False and row["status"]=="DRAFT_CONTEXT_REVIEW"
            assert all(row[k]==r[k] for k in ("title","sp_code","objective","criteria","material","closure","theme_no"))
            assert set(row["phases"])==set(PHASE_KEYS)
            original,_,_,_=five.prepare("A",n,{},reviewed=True)
            source={**original,"topic":r["unit"]+" / "+r["title"],
                    "objective":r["objective"],"criteria":r["criteria"],"closure":r["closure"],
                    "aids_pak21_emk":r["material"]+"\nPAK21 / KBAT: Komunikasi, kolaborasi dan pemikiran kritis.\nEMK / Nilai: Bahasa; kerjasama; hormat-menghormati.",
                    "remedial_enrichment":"Pemulihan: "+r["remedial"]+"\nPengayaan: "+r["extension"],
                    "reflection":bm._reflection(r,FIELDS)}
            raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
            companion={**{k:source[k] for k in ("subject","year","lesson_id","curriculum")},
                       "source_sha256":sha256(raw).hexdigest(),"phases":row["phases"]}
            validate(source,companion,source_bytes=raw)
            word=out/f"PdP{n:03d}.docx"
            word.write_bytes(render_word(source,companion,source_bytes=raw,palette=five.PALETTE,
                             subject_heading="BAHASA MELAYU SK\nTAHUN 1",profile=PROFILE))
            doc=Document(BytesIO(word.read_bytes()))
            check_text(" ".join([p.text for p in doc.paragraphs]+[c.text for t in doc.tables for rr in t.rows for c in rr.cells]),source,row["phases"])
            pdf=out/f"PdP{n:03d}_native.pdf"
            pdf.write_bytes(five.render_pdf(source,companion,PROFILE))
            check_pdf(pdf,source,row["phases"])
            with TemporaryDirectory() as tmp:
                subprocess.run(["libreoffice","-env:UserInstallation="+Path(tmp).resolve().as_uri(),
                                "--headless","--convert-to","pdf","--outdir",str(out.resolve()),
                                str(word.resolve())],check=True,timeout=120,capture_output=True)
            check_pdf(out/f"PdP{n:03d}.pdf",source,row["phases"])
            print(f"PASS PdP {n:03d}",flush=True)
        except Exception as exc:
            errors.append({"pdp":n,"error":repr(exc)})
            print(f"FAIL PdP {n:03d}: {exc}",flush=True)
    (out/"report.json").write_text(json.dumps({"total":12,"failures":errors},ensure_ascii=False,indent=2))
    if errors: raise SystemExit(1)

if __name__=="__main__":
    main()
