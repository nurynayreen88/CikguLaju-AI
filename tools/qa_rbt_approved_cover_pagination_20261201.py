"""RBT Year 4 private pilot: approved centred school crest cover and measured page packing.
Do not publish binaries, update production manifests, or modify source curriculum.
"""
from pathlib import Path
from io import BytesIO
import json,re,tempfile,subprocess
from hashlib import sha256
from collections import Counter
import fitz
from docx import Document
from docx.oxml.ns import qn
from copy import deepcopy
from docx.text.paragraph import Paragraph
from docx.oxml import OxmlElement
from tools import build_kssr_rpt_merged_week_batch_20261126 as source
from tools.kssr_rpt_compact_measured_20261201 import compact,snapshot
from tools.rpt_kssr_physical_pages import verify_pages
from web.kp2027_year1_rpt_personalize import _identity_fields
from web.rpt_kssr_unified_cover_candidate import word_image_part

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

def approved_cover(year,identity=None):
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
        text(p,fitz.Rect(55,321,W-55,352),"REKA BENTUK DAN TEKNOLOGI",23)
        text(p,fitz.Rect(90,354,W-90,380),f"TAHUN {year}",13,color=MUTED)
        for y in (394.3,438.3,478.3,518.3):p.draw_line((W/2-192,y),(W/2+192,y),color=LINE,width=.7)
        for y,label in ((406,"Disediakan oleh:"),(446,"Disemak oleh:"),(486,"Disahkan oleh:")):
            text(p,fitz.Rect(205,y,345,y+26),label,11,"Regular",MUTED,0)
        text(p,fitz.Rect(348,406,607,433),teacher,12,align=0)
        raw=doc.tobytes(garbage=4,deflate=True)
        png=p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
    return raw,png

def render(word,folder,tag):
    d=folder/tag;d.mkdir()
    subprocess.run(["libreoffice","-env:UserInstallation="+(d/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(d),str(word.resolve())],check=True,timeout=180)
    return (d/(word.stem+".pdf")).read_bytes()
def used_heights(pdf):
    result=[]
    for p in list(pdf)[1:]:
        rects=[d["rect"] for d in p.get_drawings() if d["rect"].width>1 or d["rect"].height>1]
        assert rects
        result.append(round(max(r.y1 for r in rects)-min(r.y0 for r in rects),1))
    return result
def check(blob,raw,ids,links):
    with fitz.open(stream=raw,filetype="pdf") as p:
        if len(Document(BytesIO(blob)).tables)>1:
            verify_pages(blob,p)
        else:
            headers=source.HEADERS
            norm=lambda s:re.sub(r'\s+',' ',s).strip().casefold()
            for page in list(p)[1:]:
                assert all(norm(h) in norm(page.get_text()) for h in headers),('missing heading',page.number+1)
                assert all(d['rect'].y1<=page.rect.height-39 for d in page.get_drawings()),('bottom margin',page.number+1)
                assert re.search(r'(?m)^(?:PdP|Lesson) \d{3}\s*
        body="\n".join(x.get_text() for x in list(p)[1:])
        actual=[(m[1] or "",int(m[2])) for m in re.finditer(r"(?m)^(?:(PJ|PK) )?(?:PdP|Lesson) (\d{3})\s*$",body)]
        assert actual==ids
        assert Counter(l["uri"] for page in list(p)[1:] for l in page.get_links() if l["kind"]==fitz.LINK_URI)==Counter(links)
        return len(p),used_heights(p)
def repack_rows(blob,rows_per_page):
    """RBT pilot: repack whole weeks, preserve original lesson cell XML."""
    doc=Document(BytesIO(blob));original=doc.tables;before=snapshot(doc)
    weeks=[]
    for t in original:
        for row in t.rows[1:]:
            label=row.cells[0].text
            if not weeks or weeks[-1][0]!=label:weeks.append((label,[]))
            weeks[-1][1].append(deepcopy(row._tr))
    groups=[];current=[];n=0
    for label,rows in weeks:
        if current and n+len(rows)>rows_per_page:
            groups.append(current);current=[];n=0
        current.append((label,rows));n+=len(rows)
    if current:groups.append(current)
    assert all(sum(len(rows) for _,rows in g)<=rows_per_page for g in groups)
    first=original[0]._tbl;template=deepcopy(first)
    for tr in list(template.tr_lst)[1:]:template.remove(tr)
    from tools.rpt_physical_page_tables import next_page_section
    for t in original[1:]:
        between=t._tbl.getprevious()
        assert between.tag==qn("w:p") and between.xpath("./w:pPr/w:sectPr")
        between.getparent().remove(between);t._tbl.getparent().remove(t._tbl)
    for i,g in enumerate(groups):
        if i:next_page_section(doc,first)
        clone=deepcopy(template)
        for label,rows in g:
            label_tc=deepcopy(rows[0].tc_lst[0])
            for k,row in enumerate(rows):
                tr=deepcopy(row)
                if k==0:tr.replace(tr.tc_lst[0],deepcopy(label_tc))
                else:
                    tc=tr.tc_lst[0];prop=tc.get_or_add_tcPr()
                    m=prop.find(qn("w:vMerge"))
                    if m is None:m=OxmlElement("w:vMerge");prop.append(m)
                    m.set(qn("w:val"),"continue")
                    for p in list(tc.p_lst):tc.remove(p)
                    tc.append(OxmlElement("w:p"))
                if k==0 and len(rows)>1:
                    prop=tr.tc_lst[0].get_or_add_tcPr();m=prop.find(qn("w:vMerge"))
                    if m is None:m=OxmlElement("w:vMerge");prop.append(m)
                    m.set(qn("w:val"),"restart")
                clone.append(tr)
        for j,tr in enumerate(clone.tr_lst):
            for node in tr.xpath(".//w:p"):
                fmt=Paragraph(node,doc).paragraph_format
                fmt.keep_with_next=(j==0) if rows_per_page==1000 else j<len(clone.tr_lst)-1
                fmt.keep_together=True
                fmt.widow_control=False
        first.addprevious(clone)
    first.getparent().remove(first)
    out=BytesIO();doc.save(out);raw=out.getvalue()
    assert snapshot(Document(BytesIO(raw)))==before,"Row text changed"
    return raw

def main():
    year=4
    manifest=json.loads((source.ROOT/"manifest.json").read_text())
    lock=json.loads((source.ROOT/"original_cover_layout_verified.json").read_text())
    original,raw,_,ids,links,_=source.build_word("rbt",year,manifest,lock)
    assert sha256(raw).hexdigest()==manifest["files"]["rbt:4"]["sha256"]
    doc=Document(BytesIO(original));before=snapshot(doc)
    cover,png=approved_cover(year)
    word_image_part(doc)._blob=png
    stream=BytesIO();doc.save(stream);base=stream.getvalue()
    assert snapshot(Document(BytesIO(base)))==before
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp);word=folder/"RPT_RBT_4.docx";word.write_bytes(base)
        first=render(word,folder,"base")
        baseline=check(base,first,ids,links)
        options=[]
        for limit in (455,480,505,525,545):
            try:
                packed,_,_=compact(base,first,limit=limit)
                assert snapshot(Document(BytesIO(packed)))==before
                word.write_bytes(packed);pdf=render(word,folder,str(limit))
                count,heights=check(packed,pdf,ids,links)
                # Avoid unnecessary short nonfinal pages; no forced fixed weeks/page.
                score=(count,sum(max(0,450-h) for h in heights[:-1]),-min(heights[:-1] or heights))
                options.append((score,limit,packed,pdf,heights))
                print(json.dumps({"limit":limit,"pages":count,"table_heights_pt":heights,"status":"PASS"}),flush=True)
            except (AssertionError,ValueError,subprocess.SubprocessError) as e:
                print(json.dumps({"limit":limit,"status":"REJECTED","reason":str(e)}),flush=True)
        for target in (4,5,6,7,8,9,10,11,12,1000):
            try:
                packed=repack_rows(base,target)
                word.write_bytes(packed);pdf=render(word,folder,"rows"+str(target))
                count,heights=check(packed,pdf,ids,links)
                score=(count,sum(max(0,450-h) for h in heights[:-1]),-min(heights[:-1] or heights))
                options.append((score,"rows-"+str(target),packed,pdf,heights))
                print(json.dumps({"target_rows":target,"pages":count,"table_heights_pt":heights,"status":"PASS"}),flush=True)
            except (AssertionError,ValueError,subprocess.SubprocessError) as e:
                print(json.dumps({"target_rows":target,"status":"REJECTED","reason":str(e)}),flush=True)
        assert options,"No valid compact layout"
        score,limit,packed,pdf,heights=min(options,key=lambda x:x[0])
        assert score[0]<=manifest["files"]["rbt:4"]["pages"],"Selected layout still longer than source; do not release"
        with fitz.open(stream=cover,filetype="pdf") as front,fitz.open(stream=pdf,filetype="pdf") as body,fitz.open() as final:
            final.insert_pdf(front);final.insert_pdf(body,from_page=1)
            final_pdf=final.tobytes(garbage=4,deflate=True)
        check(packed,final_pdf,ids,links)
        # Test approved cover with a synthetic crest and actual profile-length variants.
        from PIL import Image
        logo=BytesIO();Image.new("RGB",(80,80),"#277773").save(logo,format="PNG")
        for profile in ({},{"school":"SEKOLAH KEBANGSAAN SERI MURNI","teacher":"NUR AINI BINTI ABDULLAH","logo":logo.getvalue()},{"school":"SEKOLAH KEBANGSAAN CONTOH "*4,"teacher":"NUR AINI BINTI ABDULLAH "*3},{"school":"École 中文","teacher":"نور عيني"}):
            raw_cover,_=approved_cover(year,profile)
            with fitz.open(stream=raw_cover,filetype="pdf") as check_cover:
                t=check_cover[0].get_text()
                assert len(check_cover)==1
                assert "Kumpulan" not in t and "NAMA GURU" not in t
                assert all(" ".join(t.split()).count(x)==1 for x in ("Disediakan oleh:","Disemak oleh:","Disahkan oleh:")), repr(t)
                teacher=profile.get("teacher","")
                if teacher and teacher.isascii():assert " ".join(teacher.split()) in " ".join(t.split())
                if profile.get("logo"):
                    assert any(abs((r.x0+r.x1)/2-W/2)<1 for img in check_cover[0].get_images() for r in check_cover[0].get_image_rects(img[0]))
        print("APPROVED_RBT_PILOT="+json.dumps({"status":"QA_ONLY","source_sha256":sha256(raw).hexdigest(),"lessons":len(ids),"source_pages":manifest["files"]["rbt:4"]["pages"],"base_pages":baseline[0],"selected_limit":limit,"selected_pages":score[0],"heights":heights,"cover_profile_checks":4,"word_sha256":sha256(packed).hexdigest(),"pdf_sha256":sha256(final_pdf).hexdigest()}),flush=True)
if __name__=="__main__":main()
,page.get_text()) or 'Cuti sekolah' in page.get_text(),('empty teaching page',page.number+1)
        body="\n".join(x.get_text() for x in list(p)[1:])
        actual=[(m[1] or "",int(m[2])) for m in re.finditer(r"(?m)^(?:(PJ|PK) )?(?:PdP|Lesson) (\d{3})\s*$",body)]
        assert actual==ids
        assert Counter(l["uri"] for page in list(p)[1:] for l in page.get_links() if l["kind"]==fitz.LINK_URI)==Counter(links)
        return len(p),used_heights(p)
def repack_rows(blob,rows_per_page):
    """RBT pilot: repack whole weeks, preserve original lesson cell XML."""
    doc=Document(BytesIO(blob));original=doc.tables;before=snapshot(doc)
    weeks=[]
    for t in original:
        for row in t.rows[1:]:
            label=row.cells[0].text
            if not weeks or weeks[-1][0]!=label:weeks.append((label,[]))
            weeks[-1][1].append(deepcopy(row._tr))
    groups=[];current=[];n=0
    for label,rows in weeks:
        if current and n+len(rows)>rows_per_page:
            groups.append(current);current=[];n=0
        current.append((label,rows));n+=len(rows)
    if current:groups.append(current)
    assert all(sum(len(rows) for _,rows in g)<=rows_per_page for g in groups)
    first=original[0]._tbl;template=deepcopy(first)
    for tr in list(template.tr_lst)[1:]:template.remove(tr)
    from tools.rpt_physical_page_tables import next_page_section
    for t in original[1:]:
        between=t._tbl.getprevious()
        assert between.tag==qn("w:p") and between.xpath("./w:pPr/w:sectPr")
        between.getparent().remove(between);t._tbl.getparent().remove(t._tbl)
    for i,g in enumerate(groups):
        if i:next_page_section(doc,first)
        clone=deepcopy(template)
        for label,rows in g:
            label_tc=deepcopy(rows[0].tc_lst[0])
            for k,row in enumerate(rows):
                tr=deepcopy(row)
                if k==0:tr.replace(tr.tc_lst[0],deepcopy(label_tc))
                else:
                    tc=tr.tc_lst[0];prop=tc.get_or_add_tcPr()
                    m=prop.find(qn("w:vMerge"))
                    if m is None:m=OxmlElement("w:vMerge");prop.append(m)
                    m.set(qn("w:val"),"continue")
                    for p in list(tc.p_lst):tc.remove(p)
                    tc.append(OxmlElement("w:p"))
                if k==0 and len(rows)>1:
                    prop=tr.tc_lst[0].get_or_add_tcPr();m=prop.find(qn("w:vMerge"))
                    if m is None:m=OxmlElement("w:vMerge");prop.append(m)
                    m.set(qn("w:val"),"restart")
                clone.append(tr)
        for j,tr in enumerate(clone.tr_lst):
            for node in tr.xpath(".//w:p"):
                fmt=Paragraph(node,doc).paragraph_format
                fmt.keep_with_next=j<len(clone.tr_lst)-1
                fmt.keep_together=True
        first.addprevious(clone)
    first.getparent().remove(first)
    out=BytesIO();doc.save(out);raw=out.getvalue()
    assert snapshot(Document(BytesIO(raw)))==before,"Row text changed"
    return raw

def main():
    year=4
    manifest=json.loads((source.ROOT/"manifest.json").read_text())
    lock=json.loads((source.ROOT/"original_cover_layout_verified.json").read_text())
    original,raw,_,ids,links,_=source.build_word("rbt",year,manifest,lock)
    assert sha256(raw).hexdigest()==manifest["files"]["rbt:4"]["sha256"]
    doc=Document(BytesIO(original));before=snapshot(doc)
    cover,png=approved_cover(year)
    word_image_part(doc)._blob=png
    stream=BytesIO();doc.save(stream);base=stream.getvalue()
    assert snapshot(Document(BytesIO(base)))==before
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp);word=folder/"RPT_RBT_4.docx";word.write_bytes(base)
        first=render(word,folder,"base")
        baseline=check(base,first,ids,links)
        options=[]
        for limit in (455,480,505,525,545):
            try:
                packed,_,_=compact(base,first,limit=limit)
                assert snapshot(Document(BytesIO(packed)))==before
                word.write_bytes(packed);pdf=render(word,folder,str(limit))
                count,heights=check(packed,pdf,ids,links)
                # Avoid unnecessary short nonfinal pages; no forced fixed weeks/page.
                score=(count,sum(max(0,450-h) for h in heights[:-1]),-min(heights[:-1] or heights))
                options.append((score,limit,packed,pdf,heights))
                print(json.dumps({"limit":limit,"pages":count,"table_heights_pt":heights,"status":"PASS"}),flush=True)
            except (AssertionError,ValueError,subprocess.SubprocessError) as e:
                print(json.dumps({"limit":limit,"status":"REJECTED","reason":str(e)}),flush=True)
        for target in (6,7,8,9,10,11,12):
            try:
                packed=repack_rows(base,target)
                word.write_bytes(packed);pdf=render(word,folder,"rows"+str(target))
                count,heights=check(packed,pdf,ids,links)
                score=(count,sum(max(0,450-h) for h in heights[:-1]),-min(heights[:-1] or heights))
                options.append((score,"rows-"+str(target),packed,pdf,heights))
                print(json.dumps({"target_rows":target,"pages":count,"table_heights_pt":heights,"status":"PASS"}),flush=True)
            except (AssertionError,ValueError,subprocess.SubprocessError) as e:
                print(json.dumps({"target_rows":target,"status":"REJECTED","reason":str(e)}),flush=True)
        assert options,"No valid compact layout"
        score,limit,packed,pdf,heights=min(options,key=lambda x:x[0])
        assert score[0]<=baseline[0]
        with fitz.open(stream=cover,filetype="pdf") as front,fitz.open(stream=pdf,filetype="pdf") as body,fitz.open() as final:
            final.insert_pdf(front);final.insert_pdf(body,from_page=1)
            final_pdf=final.tobytes(garbage=4,deflate=True)
        check(packed,final_pdf,ids,links)
        # Test approved cover with a synthetic crest and actual profile-length variants.
        from PIL import Image
        logo=BytesIO();Image.new("RGB",(80,80),"#277773").save(logo,format="PNG")
        for profile in ({},{"school":"SEKOLAH KEBANGSAAN SERI MURNI","teacher":"NUR AINI BINTI ABDULLAH","logo":logo.getvalue()},{"school":"SEKOLAH KEBANGSAAN CONTOH "*4,"teacher":"NUR AINI BINTI ABDULLAH "*3},{"school":"École 中文","teacher":"نور عيني"}):
            raw_cover,_=approved_cover(year,profile)
            with fitz.open(stream=raw_cover,filetype="pdf") as check_cover:
                t=check_cover[0].get_text()
                assert len(check_cover)==1
                assert "Kumpulan" not in t and "NAMA GURU" not in t
                assert all(" ".join(t.split()).count(x)==1 for x in ("Disediakan oleh:","Disemak oleh:","Disahkan oleh:")), repr(t)
                teacher=profile.get("teacher","")
                if teacher and teacher.isascii():assert " ".join(teacher.split()) in " ".join(t.split())
                if profile.get("logo"):
                    assert any(abs((r.x0+r.x1)/2-W/2)<1 for img in check_cover[0].get_images() for r in check_cover[0].get_image_rects(img[0]))
        print("APPROVED_RBT_PILOT="+json.dumps({"status":"QA_ONLY","source_sha256":sha256(raw).hexdigest(),"lessons":len(ids),"source_pages":manifest["files"]["rbt:4"]["pages"],"base_pages":baseline[0],"selected_limit":limit,"selected_pages":score[0],"heights":heights,"cover_profile_checks":4,"word_sha256":sha256(packed).hexdigest(),"pdf_sha256":sha256(final_pdf).hexdigest()}),flush=True)
if __name__=="__main__":main()
