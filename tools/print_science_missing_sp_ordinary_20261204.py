"""Print five source-checked ordinary QA drafts, no production or teacher data."""
from pathlib import Path
from io import BytesIO
import json
import re
import subprocess
import tempfile
import fitz
from docx import Document
from tools.science_ordinary_single_table_qa import Palette, FIELDS, LABELS, render_word, render_pdf

ROOT=Path(__file__).resolve().parents[1]
out=ROOT/"qa_science_missing"
out.mkdir(exist_ok=False)
for sub in ("word","pdf","converted"):
    (out/sub).mkdir()
draft=json.loads((ROOT/"staging/sains/ordinary_missing_sp_y2_y3_20261204.json").read_text(encoding="utf8"))
palette=Palette("E4F1E5","E4F1E5","E4F1E5","9AB2B7")
profile=dict.fromkeys(("class","date","time","students"),"")
def norm(s):
    return re.sub(r"\s+","",s)
def check_pdf(path, data):
    with fitz.open(path) as doc:
        assert len(doc)==1, str(path)
        page=doc[0]
        assert abs(page.rect.width-595.28)<2 and abs(page.rect.height-841.89)<2
        text=norm(page.get_text())
        for key in FIELDS:
            for line in data[key].splitlines():
                assert norm(line) in text, (path.name,key,line)
        assert "DRAFQA" in text
        for block in page.get_text("blocks"):
            assert 0<=block[0]<block[2]<=page.rect.width+1 and 0<=block[1]<block[3]<=page.rect.height+1
samples=[]
for i,r in enumerate(draft["records"],1):
    cid=f"QA-ORD-Y{r['year']}-{i:03d}"
    data=dict(subject="SAINS SK",year=r["year"],lesson_id=cid,ready=False,
        topic=r["title"],sk=r["sk"]["code"]+" "+r["sk"]["text"],
        sp="\n".join(x["code"]+" "+x["text"] for x in r["sp"]),
        objective=r["objective"],criteria=r["criterion"],induction=r["set_induksi"],
        activities="\n".join(a["title"]+"\n"+"\n".join(f"{k}. {v}" for k,v in enumerate(a["steps"],1)) for a in r["aktiviti_utama"]),
        assessment=r["penilaian"],closure=r["penutup"],bbm=r["bbm"],pak21=r["pak21"],emk=r["emk"],
        remedial_enrichment="Pemulihan: "+r["pemulihan"]+"\nPengayaan: "+r["pengayaan"],reflection="")
    raw=json.dumps(data,ensure_ascii=False).encode()
    word=render_word(data,raw=raw,palette=palette,profile=profile)
    doc=Document(BytesIO(word))
    assert len(doc.tables)==1
    for n,k in enumerate(FIELDS,2):
        if k!="reflection":assert doc.tables[0].cell(n,1).text==data[k]
    (out/"word"/(cid+".docx")).write_bytes(word)
    pdf=out/"pdf"/(cid+".pdf")
    pdf.write_bytes(render_pdf(data,raw=raw,palette=palette,profile=profile))
    check_pdf(pdf,data)
    samples.append((cid,data))
with tempfile.TemporaryDirectory() as profile_dir:
    subprocess.run(["libreoffice","-env:UserInstallation="+Path(profile_dir).as_uri(),"--headless","--convert-to","pdf","--outdir",str(out/"converted"),*map(str,(out/"word").glob("*.docx"))],check=True,timeout=180)
for cid,data in samples:check_pdf(out/"converted"/(cid+".pdf"),data)
print("PASS: five draft Word, five independent PDF and five Word-derived PDF, complete A4")
