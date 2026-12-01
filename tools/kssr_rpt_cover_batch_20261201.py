"""HOLD only: use the verified KP2027 cover design and existing KSSR weekly adapter.
No production files, routing, identity, entitlement or original sources are modified.
"""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from collections import Counter
import argparse, json, re, subprocess, tempfile
import fitz
from docx import Document
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from web.kp2027_year1_rpt_revised_combined import document as cover_source
from tools import build_kssr_rpt_merged_week_batch_20261126 as existing
from tools.rpt_kssr_physical_pages import verify_pages

LABELS={"bahasa_melayu":"Bahasa Melayu SK","pendidikan_moral":"Pendidikan Moral",
        "pjpk":"Pendidikan Jasmani dan Pendidikan Kesihatan","psv":"Pendidikan Seni Visual",
        "muzik":"Pendidikan Muzik","rbt":"Reka Bentuk dan Teknologi","sejarah":"Sejarah",
        "sains":"Sains","matematik":"Matematik SK"}
def render_word(word,out):
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["libreoffice","-env:UserInstallation="+(Path(t)/"profile").as_uri(),
                        "--headless","--convert-to","pdf","--outdir",str(out),str(word.resolve())],
                       check=True,timeout=240)
    path=out/(word.stem+".pdf")
    if not path.is_file():raise ValueError("Missing Word render")
    return path

def snapshot(doc):
    return [t._tbl.xml for t in doc.tables]

def cover(subject,year,count,folder):
    blob,_,_=cover_source("pendidikan_moral","docx")
    doc=Document(BytesIO(blob))
    assert doc.paragraphs[0].text=="SEKOLAH RENDAH"
    assert doc.paragraphs[10].text=="Disediakan oleh:\nDisemak oleh:\nDisahkan oleh:"
    body=doc.element.body
    keep={p._p for p in doc.paragraphs[:14]}
    for el in list(body):
        if el not in keep and el.tag!=qn("w:sectPr"):body.remove(el)
    labels={3:"KURIKULUM STANDARD SEKOLAH RENDAH (KSSR)",
            5:"SUBJEK: "+LABELS[subject],6:f"TAHUN: {year}",
            9:"DRAF SEMAKAN",
            12:f"Jumlah PdP berjadual: {count} sesi",
            13:"Rujukan: RPT 2027 sumber asal mengikut subjek dan tahun"}
    for i,value in labels.items():
        assert len(doc.paragraphs[i].runs)==1
        doc.paragraphs[i].runs[0].text=value
    from docx.shared import RGBColor,Pt
    # Keep the same cover design; vary accents by subject, preserve legibility.
    for i in (2,5):
        doc.paragraphs[i].runs[0].font.color.rgb=RGBColor.from_string("20384F")
    if len(labels[5])>50:doc.paragraphs[5].runs[0].font.size=Pt(13)
    doc.core_properties.author=""
    doc.core_properties.last_modified_by=""
    for section in doc.sections:
        for header in (section.header,section.first_page_header,section.even_page_header,
                       section.footer,section.first_page_footer,section.even_page_footer):
            for p in header.paragraphs:p.clear()
    word=folder/"cover.docx";doc.save(word)
    pdf=render_word(word,folder)
    with fitz.open(pdf) as d:
        assert len(d)==1,"Cover overflow"
        p=d[0];txt=p.get_text()
        assert "KURIKULUM STANDARD SEKOLAH RENDAH" in txt
        assert "cikgulaju" not in txt.casefold()
        assert all(x in txt for x in ("Disediakan oleh:","Disemak oleh:","Disahkan oleh:"))
        return pdf.read_bytes(),p.get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")

def make(subject,year,folder,manifest,lock):
    blob,raw,source,ids,links,ranges=existing.build_word(subject,year,manifest,lock)
    key=f"{subject}:{year}"
    assert sha256(raw).hexdigest()==manifest["files"][key]["sha256"]
    doc=Document(BytesIO(blob))
    # Exact audited references in PSV Y2/Y6 only; strip the house name, not pedagogy.
    changes=0
    if subject=="psv" and year in (2,6):
        expected={2:{"galeri PSV CikguLaju selepas Unit 5":"galeri PSV selepas Unit 5",
                     "galeri PSV CikguLaju selepas Unit 10":"galeri PSV selepas Unit 10"},
                  6:{"jadual CikguLaju selepas Unit 7":"jadual selepas Unit 7"}}[year]
        for node in doc.element.xpath(".//w:tbl//w:t"):
            original_text=node.text or ""
            if "cikgulaju" not in original_text.casefold():continue
            matches=[(a,b) for a,b in expected.items() if a in original_text]
            assert len(matches)==1,"Unexpected branding context"
            a,b=matches[0]
            assert original_text.count(a)==1
            node.text=original_text.replace(a,b)
            assert node.text==original_text.replace(" CikguLaju","")
            changes+=1
        assert changes=={2:4,6:3}[year],"Unexpected branded-reference count"
        assert not any("cikgulaju" in t.casefold() for t in doc.element.xpath(".//w:tbl//w:t/text()"))
    before=snapshot(doc)
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp)
        vector,png=cover(subject,year,len(ids),temp)
        anchors=doc.paragraphs[0]._p.xpath(".//wp:anchor")
        assert len(anchors)==1
        blips=anchors[0].xpath(".//a:blip")
        assert len(blips)==1
        part=doc.part.related_parts[blips[0].get(qn("r:embed"))]
        assert sha256(part.blob).digest()==sha256(existing.cover_png(raw,lock,key)).digest()
        part._blob=png
        doc.core_properties.author=""
        doc.core_properties.last_modified_by=""
        name=f"RPT_KSSR_SK_{subject}_TAHUN_{year}_2027"
        word=folder/(name+".docx");doc.save(word)
        assert snapshot(Document(word))==before,"Teaching tables changed"
        generated=render_word(word,temp)
        from tools.kssr_rpt_compact_measured_20261201 import compact
        packed,pages_before_pack,pages_expected=compact(word.read_bytes(),generated.read_bytes())
        word.write_bytes(packed)
        generated.unlink()
        generated=render_word(word,temp)
        with fitz.open(generated) as check:
            assert len(check)==pages_expected,"Compacted Word spilled across pages"
        target=folder/(name+".pdf")
        with fitz.open(generated) as d, fitz.open(stream=vector,filetype="pdf") as c,fitz.open() as final:
            assert len(d)>1
            final.insert_pdf(c)
            final.insert_pdf(d,from_page=1)
            final.save(target,garbage=4,deflate=True)
        with fitz.open(target) as pdf:
            verify_pages(word.read_bytes(),pdf)
            assert all(p.get_text().strip() for p in pdf)
            body="\n".join(p.get_text() for p in list(pdf)[1:])
            actual=[(m[1] or "",int(m[2])) for m in re.finditer(r"(?m)^(?:(PJ|PK) )?(?:PdP|Lesson) (\d{3})\s*$",body)]
            assert actual==ids,"Printed lesson sequence changed"
            assert Counter(l["uri"] for p in list(pdf)[1:] for l in p.get_links() if l["kind"]==fitz.LINK_URI)==Counter(links)
            assert not any("cikgulaju" in p.get_text().casefold() for p in pdf),"Visible body branding requires manual review"
            pdf[0].get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False).save(folder/(name+"_cover.png"))
            pdf[1].get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False).save(folder/(name+"_body.png"))
            result={"key":key,"lessons":len(ids),"pages":len(pdf),"pages_before_compaction":pages_before_pack,"source_sha256":sha256(raw).hexdigest(),
                    "word_sha256":sha256(word.read_bytes()).hexdigest(),"pdf_sha256":sha256(target.read_bytes()).hexdigest(),
                    "branding_references_removed":changes,"status":"HOLD_LAYOUT_QA_ONLY"}
    from web.rpt_kssr_unified_cover_candidate import qa_pair
    result["cover_image_sha256"]=qa_pair(word.read_bytes(),target.read_bytes())
    result["profile_qa"]="PASSED_GENERIC_FULL_LONG_UNICODE_PARTIAL"
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--subject",choices=existing.SCOPE,required=True)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((existing.ROOT/"manifest.json").read_text())
    lock=json.loads((existing.ROOT/"original_cover_layout_verified.json").read_text())
    passed=[];failed=[]
    for year in existing.SCOPE[a.subject]:
        try:
            result=make(a.subject,year,a.out,manifest,lock);passed.append(result);print(json.dumps(result),flush=True)
        except Exception as exc:
            failed.append({"key":f"{a.subject}:{year}","error":str(exc)})
            print(json.dumps(failed[-1]),flush=True)
    (a.out/"audit.json").write_text(json.dumps({"passed":passed,"failed":failed},ensure_ascii=False,indent=2))
    if failed:raise SystemExit(1)

if __name__=="__main__":main()
