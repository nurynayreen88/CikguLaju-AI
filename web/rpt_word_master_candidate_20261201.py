"""Word-first personalization and direct PDF conversion, isolated QA candidate.
No route registration. PDF renderer must be installed explicitly.
"""
from io import BytesIO
from hashlib import sha256
from pathlib import Path
import shutil,subprocess,tempfile
import fitz
from docx import Document
from web.kp2027_year1_rpt_personalize import _identity_fields
from web.rpt_kssr_unified_cover_candidate import word_image_part
from web.rpt_approved_cover_20261201 import _fill

def personalize_word(raw,identity,expected_cover_sha256):
    school,teacher,_state,logo=_identity_fields(identity)
    if not (school or teacher or logo):return raw
    doc=Document(BytesIO(raw));part=word_image_part(doc)
    if sha256(part.blob).hexdigest()!=expected_cover_sha256:raise ValueError("Word cover checksum mismatch")
    # Only the embedded Word cover graphic is edited. This is not a final PDF.
    with fitz.open() as canvas:
        p=canvas.new_page(width=841.8898,height=595.2756)
        p.insert_image(p.rect,stream=part.blob,keep_proportion=False)
        if logo:p.insert_image(fitz.Rect(p.rect.width/2-32,75,p.rect.width/2+32,143),stream=logo,keep_proportion=True)
        _fill(p,(65,149,p.rect.width-65,181),school,20,"center")
        _fill(p,(348,406,607,433),teacher,12,"left")
        part._blob=p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    b=BytesIO();doc.save(b);return b.getvalue()

def convert_word_to_pdf(raw,expected_pages):
    executable=shutil.which("libreoffice") or shutil.which("soffice")
    if not executable:raise RuntimeError("Word-to-PDF renderer unavailable")
    if not 8000<=len(raw)<=25*1024*1024:raise ValueError("DOCX size")
    with tempfile.TemporaryDirectory(prefix="rpt-word-master-") as tmp:
        root=Path(tmp);src=root/"master.docx";src.write_bytes(raw)
        subprocess.run([executable,"-env:UserInstallation="+(root/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(root),str(src)],check=True,timeout=90,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        target=root/"master.pdf"
        if not target.is_file() or not 8000<=target.stat().st_size<=25*1024*1024:raise RuntimeError("PDF conversion unavailable")
        pdf=target.read_bytes()
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=expected_pages:raise ValueError("Word/PDF pagination mismatch")
    return pdf
