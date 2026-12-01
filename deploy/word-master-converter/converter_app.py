"""Private authenticated document conversion. No storage, profile logs or public upload UI."""
import os,hmac,shutil,subprocess,tempfile,zipfile
from pathlib import Path
from io import BytesIO
from flask import Flask,request,Response,jsonify
import fitz
from docx import Document
app=Flask(__name__)
app.config["MAX_CONTENT_LENGTH"]=25*1024*1024
def convert(raw,expected):
    if not 1000<=len(raw)<=25*1024*1024:raise ValueError("size")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        if len(z.infolist())>3000 or sum(i.file_size for i in z.infolist())>120*1024*1024:raise ValueError("archive limit")
        if "word/document.xml" not in z.namelist():raise ValueError("not DOCX")
        if any("vbaProject" in i.filename or i.filename.startswith("word/embeddings/") for i in z.infolist()):raise ValueError("active content")
    with tempfile.TemporaryDirectory(prefix="word-master-") as t:
        p=Path(t);(p/"input.docx").write_bytes(raw)
        subprocess.run(["libreoffice","-env:UserInstallation="+(p/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(p),str(p/"input.docx")],check=True,timeout=80,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        pdf=(p/"input.pdf").read_bytes()
    if not 1000<=len(pdf)<=25*1024*1024:raise ValueError("pdf size")
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=expected:raise ValueError("page count")
    return pdf
@app.get("/healthz")
def health():
    return jsonify({"service":"word-master","converter":bool(shutil.which("libreoffice"))})
@app.post("/convert")
def convert_route():
    key=os.environ.get("WORD_MASTER_CONVERTER_TOKEN","")
    provided=request.headers.get("Authorization","")
    if len(key)<48 or not hmac.compare_digest(provided,"Bearer "+key):return jsonify({"error":"unauthorized"}),401
    try:
        expected=int(request.headers.get("X-Expected-Pages","0"))
        if not 1<=expected<=250:raise ValueError("page count")
        pdf=convert(request.get_data(cache=False),expected)
        return Response(pdf,mimetype="application/pdf",headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,subprocess.SubprocessError,zipfile.BadZipFile):return jsonify({"error":"conversion failed"}),422
if __name__=="__main__":
    # Synthetic smoke test only; no teacher data.
    doc=Document();doc.add_paragraph("Word master converter self-test");b=BytesIO();doc.save(b)
    assert b"PDF" in convert(b.getvalue(),1)[:8]
    print("WORD_MASTER_SMOKE_OK")
