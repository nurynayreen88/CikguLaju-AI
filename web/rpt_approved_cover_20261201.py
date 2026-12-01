"""Personalize the approved centred-crest cover without touching body pages."""
from io import BytesIO
from hashlib import sha256
import html,re
import fitz
from docx import Document
from web.kp2027_year1_rpt_personalize import _identity_fields

def _norm(text):return " ".join(text.split())
def is_approved_cover(page):
    t=_norm(page.get_text())
    return abs(page.rect.width-841.89)<2 and abs(page.rect.height-595.28)<2 and all(t.count(x)==1 for x in ("RANCANGAN PENGAJARAN TAHUNAN","2027","Disediakan oleh:","Disemak oleh:","Disahkan oleh:")) and "NAMA GURU" not in t and "Kumpulan" not in t and any(label in t for label in ("REKA BENTUK DAN TEKNOLOGI","PENDIDIKAN MUZIK","PENDIDIKAN SENI VISUAL","SEJARAH"))

def _fill(page,rect,value,size,align):
    if not value:return
    css="div{font-family:sans-serif;font-weight:bold;color:#173B46;font-size:"+str(size)+"pt;text-align:"+align+";margin:0;padding:0;}"
    spare,_=page.insert_htmlbox(fitz.Rect(rect),"<div>"+html.escape(value)+"</div>",css=css,scale_low=.5)
    if spare<0:raise ValueError("Approved cover profile overflow")

def cover_pdf(raw,identity):
    school,teacher,_state,logo=_identity_fields(identity)
    if not(school or teacher or logo):return raw
    with fitz.open(stream=raw,filetype="pdf") as doc:
        p=doc[0]
        if not is_approved_cover(p):raise ValueError("Approved cover geometry mismatch")
        school_area=(65,149,p.rect.width-65,181)
        teacher_area=(348,406,607,433)
        crest_area=(p.rect.width/2-32,75,p.rect.width/2+32,143)
        spans=[s for b in p.get_text("dict")["blocks"] for l in b.get("lines",[]) for s in l["spans"] if s["text"].strip()]
        for rect in (school_area,teacher_area,crest_area):
            if any(fitz.Rect(rect).intersects(fitz.Rect(s["bbox"])) for s in spans):
                raise ValueError("Approved cover profile overlaps template")
        if logo:p.insert_image(fitz.Rect(crest_area),stream=logo,keep_proportion=True)
        _fill(p,school_area,school,20,"center")
        _fill(p,teacher_area,teacher,12,"left")
        return doc.tobytes(garbage=4,deflate=True)

def cover_word(raw,generic_pdf,identity,expected_cover_sha256):
    from web.rpt_kssr_unified_cover_candidate import word_image_part
    school,teacher,_state,logo=_identity_fields(identity)
    if not(school or teacher or logo):return raw
    doc=Document(BytesIO(raw));part=word_image_part(doc)
    if sha256(part.blob).hexdigest()!=expected_cover_sha256:raise ValueError("Approved Word cover mismatch")
    with fitz.open(stream=cover_pdf(generic_pdf,identity),filetype="pdf") as pdf:
        part._blob=pdf[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    out=BytesIO();doc.save(out);return out.getvalue()
