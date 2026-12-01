"""Create review-only copies of the three historical KP2027 RPTs.
Keep every existing timetable/reference table byte-identical at XML level.
No release reader or production route is changed.
"""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json, re, subprocess, sys
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from zipfile import ZipFile
from web import kp2027_year1_rpt_combined as old
from web import kp2027_year1_rpt_revised_combined as new

BRAND = re.compile(r"CIKGULAJU(?:\s+AI)?", re.I)
LABELS = {"bahasa_melayu": "Bahasa Melayu SK", "matematik": "Matematik",
          "alam_dan_manusia": "Alam dan Manusia"}
def paragraph_text(p):
    return "".join(p.xpath(".//w:t/text()"))

def scrub_brand(part):
    for p in part.xpath(".//w:p"):
        txt = paragraph_text(p)
        if BRAND.search(txt):
            ts = p.xpath(".//w:t")
            cleaned = BRAND.sub("", txt).strip(" •|–-")
            if len(ts) == 1:
                ts[0].text = cleaned
            else:
                # Do not silently flatten a mixed-style or field-bearing paragraph.
                raise ValueError("Brand in multi-run paragraph needs manual review")
    if BRAND.search(" ".join(part.xpath(".//w:t/text()"))):
        raise ValueError("Remaining brand")

def build(outdir):
    assert sha256(old.BUNDLE.read_bytes()).hexdigest() == old.BUNDLE_SHA
    template_bytes, _, _ = new.document("pendidikan_moral", "docx")
    template = Document(BytesIO(template_bytes))
    assert template.paragraphs[0].text == "SEKOLAH RENDAH"
    assert template.paragraphs[10].text == "Disediakan oleh:\nDisemak oleh:\nDisahkan oleh:"
    outdir.mkdir(parents=True, exist_ok=False)
    result = {}
    for key, label in LABELS.items():
        source, _, digest = old.document(key, "docx")
        doc = Document(BytesIO(source))
        before = [t._tbl.xml for t in doc.tables]
        paragraphs = doc.paragraphs
        assert paragraphs[0].text.strip() == "CIKGULAJU AI"
        count_idx = next(i for i,p in enumerate(paragraphs) if p.text.startswith("KP2027 Tahun 1") and "PdP" in p.text)
        cover = paragraphs[:count_idx+1]
        assert all(not p._p.xpath("./w:pPr/w:sectPr") for p in cover), "Cover section needs separate review"
        assert not any(p._p.xpath(".//w:br[@w:type='page']") for p in cover), "Embedded page break needs manual review"
        # Exact same cover visual paragraphs as the new four RPTs.
        replacements = {5:"SUBJEK: "+label, 6:"TAHUN: 1     KELAS: ",
                        11:"Tarikh semakan: ",
                        12:f"Kumpulan A • {old.COUNTS[key][0]} PdP   |   Kumpulan B • {old.COUNTS[key][1]} PdP",
                        13:"Rujukan: Lihat catatan dan rujukan di belakang"}
        first = cover[0]._p
        # Preserve a subject's original title colour when explicitly present.
        subject_p = next(p for p in cover if p.text.startswith("SUBJEK:"))
        accent = next((r.font.color.rgb for r in subject_p.runs if r.font.color.rgb is not None), None)
        from docx.text.paragraph import Paragraph
        for i,p in enumerate(template.paragraphs[:14]):
            el = deepcopy(p._p)
            first.addprevious(el)
            q = Paragraph(el, doc._body)
            if i in replacements:
                assert len(q.runs)==1
                q.runs[0].text = replacements[i]
            if accent and i in (0,2,5):
                for run in q.runs: run.font.color.rgb = accent
        for p in cover:
            p._p.getparent().remove(p._p)
        assert [t._tbl.xml for t in doc.tables] == before, "Teaching table changed"
        assert not BRAND.search(" ".join(doc.element.xpath(".//w:t/text()"))), "Body brand needs review"
        # Remove text branding in headers and footers, preserve existing page numbering.
        for part in doc.part.package.parts:
            if part.partname.startswith(("/word/header", "/word/footer")) and hasattr(part,"element"):
                scrub_brand(part.element)
                assert not part.element.xpath(".//w:drawing"), "Header/footer image needs manual review"
        for attr in ("author","last_modified_by","company","keywords","comments","title","subject"):
            if hasattr(doc.core_properties,attr):
                val=getattr(doc.core_properties,attr)
                if isinstance(val,str) and BRAND.search(val):
                    setattr(doc.core_properties,attr,BRAND.sub("",val).strip())
        path=outdir/f"RPT_KP2027_T1_{key}_AB_FORMAT_SEMAKAN.docx"
        doc.save(path)
        reread=Document(path)
        assert [t._tbl.xml for t in reread.tables] == before, "Persisted teaching table changed"
        assert reread.paragraphs[10].text == template.paragraphs[10].text
        result[key]={"source_sha256":digest,"docx_sha256":sha256(path.read_bytes()).hexdigest(),
                     "counts":old.COUNTS[key],"tables_unchanged":True,"status":"HOLD_LAYOUT_QA"}
    (outdir/"audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    build(Path(sys.argv[1]))
