"""Server-only, fixed-destination Word-to-PDF client.
Never expose the credential or forward arbitrary user-supplied destinations.
"""
import os
from urllib.request import Request,build_opener,HTTPRedirectHandler
from hashlib import sha256
from io import BytesIO
import fitz
URL="https://cikgulaju-word-master-converter.onrender.com/convert"
class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def configured():
    return len(os.environ.get("CIKGULAJU_WORD_MASTER_CONVERTER_TOKEN",""))>=48
def convert(raw,expected_pages):
    token=os.environ.get("CIKGULAJU_WORD_MASTER_CONVERTER_TOKEN","")
    if not configured():raise RuntimeError("Converter not configured")
    if not 8000<=len(raw)<=25*1024*1024 or not 1<=expected_pages<=250:raise ValueError("Input limits")
    req=Request(URL,data=raw,method="POST",headers={"Authorization":"Bearer "+token,"Content-Type":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","X-Expected-Pages":str(expected_pages),"Cache-Control":"no-store"})
    with build_opener(NoRedirects()).open(req,timeout=100) as r:
        if r.status!=200 or r.headers.get_content_type()!="application/pdf":raise RuntimeError("Converter response")
        pdf=r.read(25*1024*1024+1)
    if not 8000<=len(pdf)<=25*1024*1024 or not pdf.startswith(b"%PDF-"):raise ValueError("Invalid PDF")
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=expected_pages:raise ValueError("Pagination mismatch")
    return pdf
