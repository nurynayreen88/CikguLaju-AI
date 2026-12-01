"""Generate new covers for the first audited cover-only batch.
Never rebuild or reflow PDF teaching pages. Word replaces only existing cover
image; reject all changes to document body XML. Review-only, no production writes.
"""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import json
import fitz
from docx import Document
from web.kp2027_year1_rpt_personalize import _identity_fields
from web.rpt_kssr_unified_cover_candidate import word_image_part
from tools import build_kssr_rpt_merged_week_batch_20261126 as source
SUBJECTS={
    "bahasa_melayu":("BAHASA MELAYU",(0.20,0.40,0.64)),
    "matematik":("MATEMATIK",(0.20,0.48,0.60)),
    "pendidikan_moral":("PENDIDIKAN MORAL",(0.48,0.32,0.59)),
    "pjpk":("PENDIDIKAN JASMANI DAN PENDIDIKAN KESIHATAN",(0.21,0.47,0.31)),
    "sains":("SAINS",(0.24,0.50,0.35)),
    "muzik":("PENDIDIKAN MUZIK",(0.43,0.27,0.66)),
    "psv":("PENDIDIKAN SENI VISUAL",(0.76,0.35,0.24)),
    "sejarah":("SEJARAH",(0.48,0.34,0.20)),
}
W,H=841.8898,595.2756
DARK=(23/255,59/255,70/255)
ACCENT=(39/255,119/255,115/255)
LINE=(184/255,205/255,205/255)
MUTED=(82/255,103/255,109/255)
FONT_DIR=Path("/usr/share/fonts/truetype/lato")
def text(page,rect,value,size,weight="Bold",color=DARK,align=1):
    if not value:return
    font=FONT_DIR/("Lato-"+weight+".ttf")
    assert font.is_file(),font
    face=fitz.Font(fontfile=str(font))
    if all(face.has_glyph(ord(c)) for c in value):
        name="Lato"+weight
        for pt in range(size,7,-1):
            if page.insert_textbox(rect,value,fontname=name,fontfile=str(font),fontsize=pt,color=color,align=align)>=0:return
        raise ValueError("Cover field overflow")
    import html
    box=fitz.Rect(rect)
    r,scale=page.insert_htmlbox(box,"<div>"+html.escape(value)+"</div>",css="div{font-family:sans-serif;font-size:"+str(size)+"pt;color:#173b46;font-weight:bold;text-align:"+("center" if align else "left")+";margin:0;padding:0;}",scale_low=.55)
    assert r>=0,"Unicode cover overflow"

def approved_cover(subject,year,identity=None):
    label,accent=SUBJECTS[subject]
    school,teacher,_state,logo=_identity_fields(identity or {})
    with fitz.open() as doc:
        p=doc.new_page(width=W,height=H)
        p.draw_rect(fitz.Rect(25,25,W-25,H-25),color=accent,width=1.3)
        p.draw_rect(fitz.Rect(31,31,W-31,H-31),color=LINE,width=.55)
        if logo:p.insert_image(fitz.Rect(W/2-32,75,W/2+32,143),stream=logo,keep_proportion=True)
        text(p,fitz.Rect(65,149,W-65,181),school,20)
        p.draw_line((W/2-210,187.3),(W/2+210,187.3),color=LINE,width=.8)
        text(p,fitz.Rect(70,197,W-70,218),"KURIKULUM STANDARD SEKOLAH RENDAH (KSSR)",11,color=MUTED)
        text(p,fitz.Rect(65,223,W-65,265),"RANCANGAN PENGAJARAN TAHUNAN",30,"Heavy")
        text(p,fitz.Rect(70,266,W-70,318),"2027",42,"Heavy",accent)
        text(p,fitz.Rect(55,321,W-55,352),label,23)
        text(p,fitz.Rect(90,354,W-90,380),f"TAHUN {year}",13,color=MUTED)
        for y in (394.3,438.3,478.3,518.3):p.draw_line((W/2-192,y),(W/2+192,y),color=LINE,width=.7)
        for y,approval_label in ((406,"Disediakan oleh:"),(446,"Disemak oleh:"),(486,"Disahkan oleh:")):
            text(p,fitz.Rect(205,y,345,y+26),approval_label,11,"Regular",MUTED,0)
        text(p,fitz.Rect(348,406,607,433),teacher,12,align=0)
        raw=doc.tobytes(garbage=4,deflate=True)
        png=p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    return raw,png


def make(subject,year,out):
    manifest=json.loads((source.ROOT/"manifest.json").read_text())
    lock=json.loads((source.ROOT/"original_cover_layout_verified.json").read_text())
    word,raw,*_=source.build_word(subject,year,manifest,lock)
    assert sha256(raw).hexdigest()==manifest["files"][f"{subject}:{year}"]["sha256"]
    front,png=approved_cover(subject,year)
    with fitz.open(stream=front,filetype="pdf") as cover,fitz.open(stream=raw,filetype="pdf") as original,fitz.open() as merged:
        merged.insert_pdf(cover);merged.insert_pdf(original,from_page=1)
        pdf=merged.tobytes(garbage=4,deflate=True)
        with fitz.open(stream=pdf,filetype="pdf") as checked:
            assert len(checked)==len(original)
            for a,b in zip(list(original)[1:],list(checked)[1:]):
                assert a.get_text()==b.get_text()
                assert a.get_pixmap().samples==b.get_pixmap().samples
                assert [(l.get("uri"),l.get("from")) for l in a.get_links()]==[(l.get("uri"),l.get("from")) for l in b.get_links()]
            assert SUBJECTS[subject][0] in " ".join(checked[0].get_text().split()),repr(checked[0].get_text())
    doc=Document(BytesIO(word));body=doc.element.body.xml
    word_image_part(doc)._blob=png
    buffer=BytesIO();doc.save(buffer);new=buffer.getvalue()
    assert Document(BytesIO(new)).element.body.xml==body
    return word,raw,new,pdf,png

def save_pair(subject,year,out):
    word,raw,new,pdf,png=make(subject,year,out)
    out.mkdir(parents=True,exist_ok=True)
    (out/f"{subject}_{year}.pdf").write_bytes(pdf)
    (out/f"{subject}_{year}.docx").write_bytes(new)
    print("COVER_ONLY_QA="+json.dumps({"subject":subject,"year":year,"source_sha256":sha256(raw).hexdigest(),"pdf_sha256":sha256(pdf).hexdigest(),"word_sha256":sha256(new).hexdigest(),"pdf_body_pixel_identical":True,"word_body_xml_identical":True,"pdf_pages":len(fitz.open(stream=raw,filetype="pdf")),"status":"QA_ONLY"}),flush=True)
def main():
    import argparse,tempfile
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SUBJECTS,required=True);a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for y in (range(4,7) if a.subject=="sejarah" else range(2,7)):save_pair(a.subject,y,Path(tmp))
if __name__=="__main__":main()
