"""HOLD only: unify the remaining KSSR covers on locally audited pairs.
No publication, no change to source lesson content or production entitlement.
Preserve existing approved status for upper Math and Science in the cover.
"""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import argparse, json, re, subprocess, tempfile, html
from web.kp2027_year1_rpt_personalize import _identity_fields
import fitz
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from web.kp2027_year1_rpt_revised_combined import document as source_cover

LABELS={"english":"English SK", "pendidikan_islam":"Pendidikan Islam",
        "bahasa_arab":"Bahasa Arab", "matematik":"Matematik SK", "sains":"Sains SK"}
APPROVED={"matematik","sains"}
def digest(raw):return sha256(raw).hexdigest()

def render(word,folder):
    subprocess.run(["libreoffice","-env:UserInstallation="+(folder/"lo").as_uri(),
                    "--headless","--convert-to","pdf","--outdir",str(folder),str(word.resolve())],
                   check=True,timeout=180)
    return (folder/(word.stem+".pdf")).read_bytes()

def cover(family,year,folder):
    template,_,_=source_cover("pendidikan_moral","docx")
    doc=Document(BytesIO(template))
    assert doc.paragraphs[0].text=="SEKOLAH RENDAH"
    assert doc.paragraphs[10].text=="Disediakan oleh:\nDisemak oleh:\nDisahkan oleh:"
    keep={p._p for p in doc.paragraphs[:14]}
    for el in list(doc.element.body):
        if el not in keep and el.tag!=qn("w:sectPr"):doc.element.body.remove(el)
    values={3:"KURIKULUM STANDARD SEKOLAH RENDAH (KSSR)",
            5:"SUBJEK: "+LABELS[family],6:("YEAR: " if family=="english" else "TAHUN: ")+str(year),
            9:"RANCANGAN PENGAJARAN TAHUNAN" if family in APPROVED else "SEMAKAN GURU",
            12:"Kumpulan A dan B dalam satu dokumen",
            13:"Rujukan: RPT 2027 sumber asal mengikut subjek dan tahun"}
    for i,value in values.items():
        assert len(doc.paragraphs[i].runs)==1
        doc.paragraphs[i].runs[0].text=value
    for i in (2,5):
        doc.paragraphs[i].runs[0].font.color.rgb=RGBColor.from_string("20384F")
    for section in doc.sections:
        for part in (section.header,section.first_page_header,section.even_page_header,
                     section.footer,section.first_page_footer,section.even_page_footer):
            for p in part.paragraphs:p.clear()
    doc.core_properties.author=doc.core_properties.last_modified_by=""
    path=folder/"cover.docx";doc.save(path)
    raw=render(path,folder)
    with fitz.open(stream=raw,filetype="pdf") as pdf:
        assert len(pdf)==1
        txt=pdf[0].get_text()
        assert all(x in txt for x in ("KURIKULUM STANDARD SEKOLAH RENDAH",LABELS[family],"Disediakan oleh:","Disemak oleh:","Disahkan oleh:"))
        assert "cikgulaju" not in txt.casefold()
        return raw,pdf[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")

def signatures(pdf):
    return [(p.get_text(),digest(p.get_pixmap(matrix=fitz.Matrix(1,1),alpha=False).samples),
             [(l.get("uri"),str(l.get("from")),l.get("kind")) for l in p.get_links()]) for p in list(pdf)[1:]]
def pair(family,year,word,pdf,out):
    old_word=word.read_bytes();old_pdf=pdf.read_bytes()
    doc=Document(BytesIO(old_word))
    before=[t._tbl.xml for t in doc.tables]
    anchors=doc.paragraphs[0]._p.xpath(".//wp:anchor")
    assert len(anchors)==1
    blips=anchors[0].xpath(".//a:blip")
    assert len(blips)==1
    part=doc.part.related_parts[blips[0].get(qn("r:embed"))]
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        vector,png=cover(family,year,folder)
        part._blob=png
        doc.core_properties.author=doc.core_properties.last_modified_by=""
        new_word=out/word.name;doc.save(new_word)
        assert [t._tbl.xml for t in Document(new_word).tables]==before
        with fitz.open(stream=old_pdf,filetype="pdf") as original,fitz.open(stream=vector,filetype="pdf") as front,fitz.open() as final:
            final.insert_pdf(front)
            final.insert_pdf(original,from_page=1,links=True)
            target=out/pdf.name;final.save(target,garbage=4,deflate=True)
            with fitz.open(target) as check:
                assert len(check)==len(original)
                assert signatures(check)==signatures(original),"Original body changed"
            # Actual Word render must retain all body pages, text and pixels.
            old_render=folder/"baseline.docx";old_render.write_bytes(old_word)
            updated_render=folder/"updated.docx";updated_render.write_bytes(new_word.read_bytes())
            with fitz.open(stream=render(old_render,folder),filetype="pdf") as a,fitz.open(stream=render(updated_render,folder),filetype="pdf") as b:
                assert len(a)==len(b)==len(original)
                assert signatures(a)==signatures(b),"Word body reflow after cover replacement"
                assert all(p.get_text().strip() for p in list(b)[1:])
    cover_hash=qa_special_profiles(new_word.read_bytes(),target.read_bytes(),family)
    return {"subject":family,"year":year,"profile_qa":"PASSED","cover_image_sha256":cover_hash,"word_sha256":digest(new_word.read_bytes()),
            "pdf_sha256":digest(target.read_bytes()),"baseline_word_sha256":digest(old_word),
            "baseline_pdf_sha256":digest(old_pdf),"body_unchanged":True,"status":"HOLD_COVER_LAYOUT_ONLY"}


# Shared cover-only algorithm from the 36-RPT staging candidate. No live route.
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


def qa_special_profiles(word,pdf,family):
    from PIL import Image
    doc=Document(BytesIO(word)); before=[t._tbl.xml for t in doc.tables]
    cover_hash=digest(word_image_part(doc).blob)
    logo=BytesIO();Image.new("RGB",(80,80),"#224466").save(logo,format="PNG")
    profiles=[{},{"school":"SEKOLAH KEBANGSAAN CONTOH","teacher":"GURU CONTOH","state":"Johor","logo":logo.getvalue()},
        {"school":"Sekolah Kebangsaan Contoh "*5,"teacher":"Nor Aini bt Abdullah "*4,"state":"Pulau Pinang"},
        {"school":"Sekolah Kebangsaan École 中文","teacher":"Nur Aini – نور عيني","state":"Johor"},
        {"teacher":"GURU CONTOH"},{"logo":logo.getvalue()}]
    with fitz.open(stream=pdf,filetype="pdf") as d:
        baseline=signatures(d)
    for profile in profiles:
        out=cover_pdf(pdf,profile)
        w=cover_word(word,pdf,profile,cover_hash)
        if not profile:assert out==pdf and w==word
        updated=Document(BytesIO(w))
        assert [t._tbl.xml for t in updated.tables]==before
        with fitz.open(stream=out,filetype="pdf") as d:
            assert signatures(d)==baseline,"Profile altered teaching pages"
            txt=" ".join(d[0].get_text().split())
            for marker in ("Disediakan oleh:","Disemak oleh:","Disahkan oleh:",LABELS[family]):
                assert marker in txt
            if family not in APPROVED:assert "SEMAKAN GURU" in txt
            for value in _identity_fields(profile)[:3]:
                if value and value.isascii():assert " ".join(value.split()) in txt
            if profile.get("logo"):assert d[0].get_images()
            if profile:
                assert word_image_part(updated).blob==d[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png"),"Word/PDF cover mismatch"
    return cover_hash

def main():
    p=argparse.ArgumentParser();p.add_argument("--family",required=True,choices=LABELS)
    p.add_argument("--years",required=True,nargs="+",type=int)
    p.add_argument("--baseline",required=True,type=Path);p.add_argument("--out",required=True,type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for y in a.years:
        # Dedicated source adapters use distinct, stable filename conventions.
        stem={
            "english":f"RPT_English_SK_2027_Year_{y}_A_B",
            "pendidikan_islam":f"RPT_pendidikan_islam_{y}_2027",
            "bahasa_arab":f"RPT_bahasa_arab_{y}_2027",
            "matematik":f"RPT_MATEMATIK_SK_TAHUN_{y}_2027",
            "sains":f"RPT_SAINS_SK_TAHUN_{y}_2027",
        }[a.family]
        word=a.baseline/(stem+".docx");pdf=a.baseline/(stem+".pdf")
        assert word.is_file() and pdf.is_file(),(a.family,y,stem)
        result=pair(a.family,y,word,pdf,a.out);rows.append(result);print(json.dumps(result),flush=True)
    assert len(rows)==len(a.years)
    (a.out/"audit.json").write_text(json.dumps(rows,indent=2)+"\n")
if __name__=="__main__":main()
