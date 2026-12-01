"""Private QA only: approved Math/Science Word-first direct rendering. No upload."""
from io import BytesIO
from pathlib import Path
from hashlib import sha256
import argparse, json, re, tempfile, subprocess
import fitz
from docx import Document
from web.kp2027_year1_rpt_personalize import _identity_fields
from web.rpt_kssr_unified_cover_candidate import word_image_part
from tools.rpt_kssr_physical_pages import verify_pages
from web.rpt_word_master_candidate_20261201 import personalize_word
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
    school,teacher,_state,logo=_identity_fields(identity or {})
    with fitz.open() as doc:
        p=doc.new_page(width=W,height=H)
        p.draw_rect(fitz.Rect(25,25,W-25,H-25),color=ACCENT,width=1.3)
        p.draw_rect(fitz.Rect(31,31,W-31,H-31),color=LINE,width=.55)
        if logo:p.insert_image(fitz.Rect(W/2-32,75,W/2+32,143),stream=logo,keep_proportion=True)
        text(p,fitz.Rect(65,149,W-65,181),school,20)
        p.draw_line((W/2-210,187.3),(W/2+210,187.3),color=LINE,width=.8)
        text(p,fitz.Rect(70,197,W-70,218),"KURIKULUM STANDARD SEKOLAH RENDAH (KSSR)",11,color=MUTED)
        text(p,fitz.Rect(65,223,W-65,265),"RANCANGAN PENGAJARAN TAHUNAN",30,"Heavy")
        text(p,fitz.Rect(70,266,W-70,318),"2027",42,"Heavy",ACCENT)
        text(p,fitz.Rect(55,321,W-55,352),{"matematik":"MATEMATIK SK","sains":"SAINS SK"}[subject],23)
        text(p,fitz.Rect(90,354,W-90,380),f"TAHUN {year}",13,color=MUTED)
        for y in (394.3,438.3,478.3,518.3):p.draw_line((W/2-192,y),(W/2+192,y),color=LINE,width=.7)
        for y,label in ((406,"Disediakan oleh:"),(446,"Disemak oleh:"),(486,"Disahkan oleh:")):
            text(p,fitz.Rect(205,y,345,y+26),label,11,"Regular",MUTED,0)
        text(p,fitz.Rect(348,406,607,433),teacher,12,align=0)
        raw=doc.tobytes(garbage=4,deflate=True)
        png=p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    return raw,png


PINS={"matematik":{4:"57f3e88155422c3f34327145beaae8067b114fb01cf65f2b231d17f378b05de3",5:"c740fb70bfa711b8ebdd54dbaf6b13aeb9c66018bf9dda1b7b3d1153ddaf4909",6:"1eda26ae8a13fda98535ce95e62e0f94ebfe7924106127df3581c21a55720847"},"sains":{5:"281d25b8b37cfda50caa22ebcc9ee235767e1bfb4a8a4cfad171a5bf324a1e8b",6:"0f168595c8c6259c455f143aeeb98489152a85cc599e5c1d60db88d19503d477"}}
def render(raw,folder,tag):
    d=folder/tag;d.mkdir()
    p=d/"master.docx";p.write_bytes(raw)
    subprocess.run(["libreoffice","-env:UserInstallation="+(d/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(d),str(p)],check=True,timeout=180)
    return (d/"master.pdf").read_bytes()
def sig(pdf):
    return [(p.get_text(),sha256(p.get_pixmap().samples).hexdigest(),[(l.get("uri"),str(l.get("from"))) for l in p.get_links()]) for p in list(pdf)[1:]]
def main(subject,year):
    if subject=="matematik":
        from tools.build_rpt_math_upper_native_word_20261126 import build_word
        word,source,expected=build_word(year)
    else:
        from tools.build_rpt_science_approved_word_20261126 import build_word
        word,source,expected,headers=build_word(year)
    assert sha256(source).hexdigest()==PINS[subject][year]
    doc=Document(BytesIO(word));tables=[t._tbl.xml for t in doc.tables]
    _,png=approved_cover(subject,year);word_image_part(doc)._blob=png
    stream=BytesIO();doc.save(stream);master=stream.getvalue()
    assert [t._tbl.xml for t in Document(BytesIO(master)).tables]==tables
    cover_sha=sha256(png).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);original=render(word,root,"original");pdf=render(master,root,"direct")
        profile=personalize_word(master,{"school":"SEKOLAH KEBANGSAAN CONTOH","teacher":"GURU CONTOH"},cover_sha)
        prof_pdf=render(profile,root,"profile")
        with fitz.open(stream=original,filetype="pdf") as a,fitz.open(stream=pdf,filetype="pdf") as b,fitz.open(stream=prof_pdf,filetype="pdf") as c:
            verify_pages(master,b)
            assert len(a)==len(b)==len(c)
            assert sig(a)==sig(b)==sig(c)
            assert b[0].get_images() and c[0].get_images()
            body="\n".join(p.get_text() for p in list(b)[1:])
            if subject=="matematik":
                found=[(int(n),int(m)) for n,m in re.findall(r"(?m)^(\d{3})\s*\n(30|60) min\s*$",body)]
                assert found==[(n,m) for _,n,m in expected]
            else:
                from scripts.build_web_rpt_weekly_suggestions import SCIENCE_PDP
                assert [int(n) for n in SCIENCE_PDP.findall(body)]==[n for _,n in expected]
            print("APPROVED_WORD_MASTER_QA="+json.dumps({"subject":subject,"year":year,"academic_status":"TERSEDIA","pages":len(b),"lessons":len(expected),"source_sha256":PINS[subject][year],"word_sha256":sha256(master).hexdigest(),"pdf_sha256":sha256(pdf).hexdigest(),"profile_body_identical":True,"status":"QA_ONLY"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=PINS,required=True);p.add_argument("--year",type=int,required=True);a=p.parse_args();main(a.subject,a.year)
