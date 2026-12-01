"""Server-only, fixed-destination Word-to-PDF client.
Never expose the credential or forward arbitrary user-supplied destinations.
"""
import os
from urllib.request import Request,build_opener,HTTPRedirectHandler
from io import BytesIO
URL="https://cikgulaju-word-master-converter.onrender.com/convert"
HEALTH_URL="https://cikgulaju-word-master-converter.onrender.com/healthz"
class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def configured():
    return len(os.environ.get("CIKGULAJU_WORD_MASTER_CONVERTER_TOKEN",""))>=48
def convert(raw,expected_pages,*,timeout=22):
    token=os.environ.get("CIKGULAJU_WORD_MASTER_CONVERTER_TOKEN","")
    if not configured():raise RuntimeError("Converter not configured")
    if not 8000<=len(raw)<=25*1024*1024 or not 1<=expected_pages<=250:raise ValueError("Input limits")
    req=Request(URL,data=raw,method="POST",headers={"Authorization":"Bearer "+token,"Content-Type":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","X-Expected-Pages":str(expected_pages),"Cache-Control":"no-store"})
    with build_opener(NoRedirects()).open(req,timeout=timeout) as r:
        if r.status!=200 or r.headers.get_content_type()!="application/pdf":raise RuntimeError("Converter response")
        pdf=r.read(25*1024*1024+1)
    if not 8000<=len(pdf)<=25*1024*1024 or not pdf.startswith(b"%PDF-"):raise ValueError("Invalid PDF")
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=expected_pages:raise ValueError("Pagination mismatch")
    return pdf

def warmup(*,timeout=90):
    """Wake the fixed converter service without credentials or teacher data."""
    req=Request(HEALTH_URL,method="GET",headers={"Cache-Control":"no-store"})
    with build_opener(NoRedirects()).open(req,timeout=timeout) as r:
        if r.status!=200:raise RuntimeError("Converter health response")

def smoke():
    """Synthetic probe only; no customer data or credentials in logs."""
    from docx import Document
    warmup()
    d=Document()
    d.add_heading("CikguLaju Word master conversion check",0)
    d.add_paragraph("The quick brown fox jumps over the lazy dog. 0123456789.")
    t=d.add_table(rows=2,cols=2)
    t.cell(0,0).text="Tajuk";t.cell(0,1).text="Standard Pembelajaran"
    t.cell(1,0).text="PdP 001";t.cell(1,1).text="Synthetic sample only"
    b=BytesIO();d.save(b)
    pdf=convert(b.getvalue(),1,timeout=22)
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as p:
        if "PdP 001" not in p[0].get_text():raise ValueError("Synthetic text missing")
    return True
