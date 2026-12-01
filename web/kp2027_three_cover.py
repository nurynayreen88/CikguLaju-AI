"""Cover-only personalization for the three historical KP2027 layout candidates."""
import html
import fitz
from web.kp2027_year1_rpt_personalize import _identity_fields

def personalize_pdf(original, identity):
    school,teacher,state,logo=_identity_fields(identity)
    if not (school or teacher or state or logo):return original
    with fitz.open(stream=original,filetype="pdf") as doc:
        page=doc[0]
        if abs(page.rect.width-841.89)>2 or abs(page.rect.height-595.3)>2:
            raise ValueError("Unexpected cover dimensions")
        if "SEKOLAH RENDAH" not in page.get_text() or "VERSI SEMAKAN PELAKSANAAN" not in page.get_text():
            raise ValueError("Unexpected layout")
        fields=[("NAMA SEKOLAH:",school,190,211),("KUMPULAN: A DAN B     NEGERI:",state,269,290),
                ("NAMA GURU:",teacher,290,311),("Disediakan oleh:",teacher,333,352)]
        replacements=[]
        spans=[s for b in page.get_text("dict")["blocks"] if "lines" in b for l in b["lines"] for s in l["spans"]]
        for marker in ("Disemak oleh:","Disahkan oleh:"):
            if len([s for s in spans if s["text"].strip()==marker])!=1:raise ValueError("Approval field missing")
        for label,value,y0,y1 in fields:
            matches=[s for s in spans if s["text"].strip()==label]
            if len(matches)!=1:raise ValueError("Missing cover marker: "+label)
            box=fitz.Rect(matches[0]["bbox"])
            if not fitz.Rect(40,y0,802,y1).contains(box):raise ValueError("Unexpected cover position: "+label)
            if value:
                page.add_redact_annot(box,fill=(1,1,1),cross_out=False)
                replacements.append((label+" "+value,fitz.Rect(45,y0,797,y1)))
        if replacements:page.apply_redactions(images=0,graphics=0,text=0)
        css="div {font-family:sans-serif;font-weight:bold;font-size:11pt;color:#20384f;text-align:center;margin:0;padding:0;line-height:1.0;}"
        for text,area in replacements:
            spare,scale=page.insert_htmlbox(area,"<div>"+html.escape(text)+"</div>",css=css,scale_low=.55)
            if spare<0:raise ValueError("Identity does not fit")
        if logo:page.insert_image(fitz.Rect(35,65,105,135),stream=logo,keep_proportion=True,overlay=True)
        return doc.tobytes(garbage=3,deflate=True)
