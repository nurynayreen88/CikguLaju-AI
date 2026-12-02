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
    math_key=os.environ.get("MATH_WORD_MASTER_CONVERTER_TOKEN","")
    legacy_ok=len(key)>=48 and hmac.compare_digest(provided,"Bearer "+key)
    math_ok=len(math_key)>=48 and hmac.compare_digest(provided,"Bearer "+math_key)
    if not (legacy_ok or math_ok):return jsonify({"error":"unauthorized"}),401
    try:
        expected=int(request.headers.get("X-Expected-Pages","0"))
        if not 1<=expected<=250:raise ValueError("page count")
        # Independent RPH credential: one-page Word master only.
        if not legacy_ok and (expected!=1 or (request.content_length or 0)>2*1024*1024):
            raise ValueError("RPH scope")
        raw=request.get_data(cache=False)
        if not legacy_ok and len(raw)>2*1024*1024:raise ValueError("RPH size")
        pdf=convert(raw,expected)
        return Response(pdf,mimetype="application/pdf",headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,subprocess.SubprocessError,zipfile.BadZipFile):return jsonify({"error":"conversion failed"}),422
if __name__=="__main__":
    # Synthetic smoke test only; no teacher data.
    doc=Document();doc.add_paragraph("Word master converter self-test");b=BytesIO();doc.save(b)
    assert b"PDF" in convert(b.getvalue(),1)[:8]
    # Test access separation with synthetic credentials, never live secrets.
    from unittest.mock import patch
    with patch.dict(os.environ,{"WORD_MASTER_CONVERTER_TOKEN":"a"*48,"MATH_WORD_MASTER_CONVERTER_TOKEN":"b"*48}):
        with patch(__name__+".convert",return_value=b"%PDF-test") as writer:
            c=app.test_client()
            def check(key,pages):
                return c.post("/convert",data=b"synthetic",headers={"Authorization":"Bearer "+key,"X-Expected-Pages":str(pages)}).status_code
            assert check("a"*48,2)==200
            assert check("b"*48,1)==200
            assert check("b"*48,2)==422
            assert check("c"*48,1)==401
            assert writer.call_count==2
    print("WORD_MASTER_SMOKE_OK")
