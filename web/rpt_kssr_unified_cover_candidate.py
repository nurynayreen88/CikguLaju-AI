"""Cover-only personalization for the staged unbranded KSSR layout.
Use only a hash-verified generic Word/PDF pair; authorization remains in caller.
Not connected to production routes by this change.
"""
from io import BytesIO
from hashlib import sha256
import html
import fitz
from docx import Document
from docx.oxml.ns import qn
from web.kp2027_year1_rpt_personalize import _identity_fields

def cover_pdf(original, identity):
    school,teacher,state,logo=_identity_fields(identity)
    if not (school or teacher or state or logo):return original
    with fitz.open(stream=original,filetype="pdf") as doc:
        p=doc[0]
        if abs(p.rect.width-841.89)>2 or abs(p.rect.height-595.3)>2:
            raise ValueError("Unexpected cover dimensions")
        spans=[s for b in p.get_text("dict")["blocks"] for line in b.get("lines",[]) for s in line["spans"]]
        labels=["NAMA SEKOLAH:","KUMPULAN: A DAN B     NEGERI:","NAMA GURU:","Disediakan oleh:","Disemak oleh:","Disahkan oleh:"]
        if "KURIKULUM STANDARD SEKOLAH RENDAH (KSSR)" not in p.get_text():raise ValueError("Wrong curriculum cover")
        positions={}
        for label in labels:
            matches=[s for s in spans if " ".join(s["text"].split())==" ".join(label.split())]
            if len(matches)!=1:raise ValueError("Missing cover field "+label)
            box=fitz.Rect(matches[0]["bbox"])
            if not (175<box.y0<420 and 42<box.x0<800 and box.x1<800):raise ValueError("Unexpected field position")
            positions[label]=box
        values=(school,state,teacher,teacher)
        pending=[]
        for label,value in zip(labels[:4],values,strict=True):
            if not value:continue
            box=positions[label]
            area=fitz.Rect(50,box.y0-2,792,box.y1+2)
            if any(area.intersects(fitz.Rect(s["bbox"])) for s in spans if " ".join(s["text"].split())!=" ".join(label.split())):
                raise ValueError("Cover field overlaps other text")
            p.add_redact_annot(box,fill=(1,1,1),cross_out=False)
            pending.append((area,label+" "+value))
        if pending:p.apply_redactions(images=0,graphics=0,text=0)
        for area,value in pending:
            spare,scale=p.insert_htmlbox(area,"<div>"+html.escape(value)+"</div>",
                 css="div {font-family:sans-serif;font-size:11pt;color:#20384f;text-align:center;line-height:1.0;margin:0;padding:0;}",scale_low=.55)
            if spare<0:raise ValueError("Identity overflow")
        if logo:
            safe=fitz.Rect(48,73,110,115)
            if any(safe.intersects(fitz.Rect(s["bbox"])) for s in spans):raise ValueError("Crest overlaps title")
            p.insert_image(safe,stream=logo,keep_proportion=True,overlay=True)
        return doc.tobytes(garbage=3,deflate=True)

def word_image_part(doc):
    anchors=doc.paragraphs[0]._p.xpath(".//wp:anchor")
    if len(anchors)!=1:raise ValueError("Missing verified cover anchor")
    blips=anchors[0].xpath(".//a:blip")
    if len(blips)!=1:raise ValueError("Missing cover image")
    return doc.part.related_parts[blips[0].get(qn("r:embed"))]

def cover_word(original, generic_pdf, identity, expected_cover_sha256):
    school,teacher,state,logo=_identity_fields(identity)
    if not (school or teacher or state or logo):return original
    doc=Document(BytesIO(original));part=word_image_part(doc)
    if sha256(part.blob).hexdigest()!=expected_cover_sha256:
        raise ValueError("Generic Word cover mismatch")
    with fitz.open(stream=cover_pdf(generic_pdf,identity),filetype="pdf") as pdf:
        part._blob=pdf[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    out=BytesIO();doc.save(out)
    return out.getvalue()

def qa_pair(word,pdf):
    from PIL import Image
    from collections import Counter
    doc=Document(BytesIO(word));before=[t._tbl.xml for t in doc.tables]
    digest=sha256(word_image_part(doc).blob).hexdigest()
    img=BytesIO();Image.new("RGB",(80,80),"#224466").save(img,format="PNG")
    profiles=[{},{"school":"SEKOLAH KEBANGSAAN CONTOH","teacher":"GURU CONTOH","state":"Johor","logo":img.getvalue()},
        {"school":"Sekolah Kebangsaan Contoh "*5,"teacher":"Nor Aini bt Abdullah "*4,"state":"Pulau Pinang"},
        {"school":"Sekolah Kebangsaan École 中文","teacher":"Nur Aini – نور عيني","state":"Johor"},
        {"teacher":"GURU CONTOH"},{"logo":img.getvalue()}]
    def norm(s):return " ".join(s.split())
    with fitz.open(stream=pdf,filetype="pdf") as d:
        body=[p.get_text() for p in list(d)[1:]]
        links=[[(l.get("uri"),l.get("from")) for l in p.get_links()] for p in list(d)[1:]]
    for profile in profiles:
        out=cover_pdf(pdf,profile);w=cover_word(word,pdf,profile,digest)
        if not profile:assert out==pdf and w==word
        updated=Document(BytesIO(w))
        assert [t._tbl.xml for t in updated.tables]==before
        with fitz.open(stream=out,filetype="pdf") as d:
            assert [p.get_text() for p in list(d)[1:]]==body
            assert [[(l.get("uri"),l.get("from")) for l in p.get_links()] for p in list(d)[1:]]==links
            txt=norm(d[0].get_text())
            for marker in ("Disediakan oleh:","Disemak oleh:","Disahkan oleh:","DRAF SEMAKAN"):
                assert marker in txt
            for field in ("school","teacher","state"):
                val=profile.get(field)
                if val and val.isascii():assert norm(val) in txt,(field,"Missing personalized identity")
            if profile.get("logo"):assert d[0].get_images()
    return digest
