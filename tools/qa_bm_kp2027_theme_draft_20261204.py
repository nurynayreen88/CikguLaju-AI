"""Private draft-only BM thematic print QA, never changes the runtime source."""
from pathlib import Path
from io import BytesIO
import json, re, subprocess, tempfile, sys
from hashlib import sha1
from unicodedata import normalize
import fitz
from docx import Document
from web import kp2027_bm_rpt_aligned as bm

ROOT = Path(__file__).resolve().parents[1]
SPECS = [(1,1,33),(2,34,67),(3,68,100),(4,101,129),(5,130,152),(6,153,178)]
FIELDS = {"Kelas:":"1 Bestari","Tarikh:":"02/03/2027","Masa:":"08:00 - 09:00","Bil. Murid:":"30"}
REPLACE = {"title","objective","induction","activities","criteria","pbd","material","remedial","extension","closure"}

def norm(t):
    # PDF extraction can insert a newline immediately after a printed
    # lexical hyphen. Rejoin only that boundary, never remove any word.
    t = normalize("NFKC", t)
    t = re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", "-", t)
    return re.sub(r"\s+", " ", t).strip()

def verify_text(t, rec):
    for required in [rec["title"], rec["unit"],rec["sk"],rec["sp"],rec["criteria"],rec["closure"],*rec["activities"],"Refleksi","Pemulihan","Pengayaan"]:
        if norm(required) not in norm(t):
            # Show nearby actual text for diagnosis; exact content remains required.
            key = norm(required).split()[:4]
            start = norm(t).find(" ".join(key))
            excerpt = norm(t)[max(0,start):max(0,start)+len(norm(required))+100]
            raise AssertionError(f"Missing {required!r}; extracted {excerpt!r}")

def verify_pdf(path, rec):
    with fitz.open(path) as pdf:
        assert len(pdf)==1, f"Expected one page, got {len(pdf)}"
        page=pdf[0]
        assert abs(page.rect.width-595.28)<2 and abs(page.rect.height-841.89)<2, "Not A4"
        verify_text(page.get_text(), rec)
        for block in page.get_text("blocks"):
            assert block[0]>=0 and block[1]>=0 and block[2]<=page.rect.width+1 and block[3]<=page.rect.height+1,"Text outside page"

def main():
    num=int(sys.argv[1])
    _,first,last=SPECS[num-1]
    raw=bm.SOURCE.read_bytes()
    blob=sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    candidate_path=ROOT/"audits"/f"kp2027_bm_theme0{num}_context_a{first:03d}_{last:03d}_20261204.json"
    candidate_bytes=candidate_path.read_bytes()
    candidate_blob=sha1(b"blob "+str(len(candidate_bytes)).encode()+b"\0"+candidate_bytes).hexdigest()
    draft=json.loads(candidate_bytes)
    closure_data=json.loads((ROOT/"audits/kp2027_bm_contextual_closure_candidates_178_20261204.json").read_text("utf-8"))
    assert closure_data["status"]=="DRAFT_NOT_FOR_PUBLICATION"
    assert [x["pdp"] for x in closure_data["records"]]==list(range(1,179))
    assert len({x["closure"] for x in closure_data["records"]})==178
    assert all(x["review_status"]=="DRAFT_CONTEXT_REVIEW" for x in closure_data["records"])
    rpt=json.loads((ROOT/"audits/kp2027_bm_rpt_theme_aligned_common178_20261204.json").read_text("utf-8"))
    assert draft["status"]=="DRAFT_NOT_FOR_PUBLICATION"
    assert draft["source_blob"]==rpt["source_blob"]==blob
    assert [x["pdp"] for x in rpt["records"]]==list(range(1,179))
    assert [x["pdp"] for x in draft["records"]]==list(range(first,last+1))
    assert {x["skill"] for x in draft["records"]}=={"Mendengar","Bertutur","Membaca","Menulis"}
    out=Path("qa-output")/f"theme-{num}"
    out.mkdir(parents=True,exist_ok=True)
    errors=[]
    requested = {int(n) for n in sys.argv[2:]}
    assert requested <= set(range(first,last+1)), "Invalid selected PdP"
    selected = [r for r in draft["records"] if not requested or r["pdp"] in requested]
    for row in selected:
        n=row["pdp"]
        stage="source"
        try:
            original=bm.approved_source()["A"][str(n)]
            for k in ("sk_code","sk","sp_code","sp","week","stage"):
                assert row[k]==original[k], f"Source mismatch {k}"
            assert row["skill"]==original["unit"] and set(row["replacement"])==REPLACE
            r={**bm.lesson("A",n),**row["replacement"],"unit":f'Tema {num}: {row["theme"]} — {row["skill"]}'}
            closure=closure_data["records"][n-1]
            assert closure["pdp"]==n and closure["theme_no"]==num and closure["source_candidate_blob"]==candidate_blob
            assert all(closure[k]==row[k] for k in ("skill","sp_code"))
            assert closure["title"]==r["title"] and closure["criteria"]==r["criteria"]
            assert closure["closure"] and closure["closure"]!=r["closure"]
            r["closure"]=closure["closure"]
            assert len(r["activities"])==3
            aligned=rpt["records"][n-1]
            assert aligned["title"]==r["title"] and aligned["activity_summary"]==r["activities"] and aligned["assessment"]==r["pbd"]
            assert all(aligned[k]==r[k] for k in ("sk_code","sk","sp_code","sp")), "RPT/RPH standard mismatch"
            stage="Word"
            doc=out/f"PdP{n:03d}.docx"
            doc.write_bytes(bm._docx(r,FIELDS))
            d=Document(BytesIO(doc.read_bytes()))
            verify_text(" ".join([p.text for p in d.paragraphs]+[c.text for t in d.tables for rr in t.rows for c in rr.cells]),r)
            stage="native PDF"
            direct=out/f"PdP{n:03d}_native.pdf"
            direct.write_bytes(bm._pdf(r,FIELDS))
            verify_pdf(direct,r)
            stage="Word-to-PDF"
            with tempfile.TemporaryDirectory() as temp:
                subprocess.run(["libreoffice","-env:UserInstallation="+Path(temp).resolve().as_uri(),"--headless","--convert-to","pdf","--outdir",str(out.resolve()),str(doc.resolve())],check=True,timeout=120,capture_output=True)
            verify_pdf(out/f"PdP{n:03d}.pdf",r)
            print(f"PASS PdP {n:03d}",flush=True)
        except Exception as exc:
            errors.append({"pdp":n,"stage":stage,"error":repr(exc)})
            print(f"FAIL PdP {n:03d} [{stage}]: {exc}",flush=True)
    (out/"report.json").write_text(json.dumps({"theme":num,"total":len(selected),"failures":errors},ensure_ascii=False,indent=2))
    if errors: raise SystemExit(1)

if __name__=="__main__":
    main()
