"""Private Bright Minds RPT V2 repair; independent of the live V1 RPT.

Use the immutable archive already used by English V2 RPH. Keep the original
Word/PDF untouched. Release only after actual Word-to-PDF visual QA.
"""
import csv
import hashlib
import io
import json
import re
from collections import Counter
from zipfile import ZipFile

from web import kp2027_english_y1_v2_private as source

FLAG = "CIKGULAJU_KP2027_ENGLISH_Y1_V2_RPT_ENABLED"
CODE = "english_v2"
LABEL = "Bahasa Inggeris SK — V2 (Text Book Based)"
FILENAME = "CIKGULAJU_RPT_KP2027_ENGLISH_SK_YEAR1_V2_TEXT_BOOK_BASED"
EXPECTED_PAGES = 16
UNIT_COUNTS = {1:15,2:15,3:14,4:16,5:14,6:16,7:15,8:15,9:14,10:16}

def norm(s):
    return " ".join(s.split())

def replace_paragraph(p, value):
    # Keep the first run's existing typeface and formatting, without
    # rebuilding the paragraph or adding another row.
    if not p.runs:
        raise ValueError("Missing existing formatted run")
    p.runs[0].text = value
    for r in p.runs[1:]:
        r.text = ""

def repair_word(archive, inventory, identity=None):
    from docx import Document
    from docx.shared import Inches, Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from web.kp2027_year1_rpt_personalize import _identity_fields
    if len(archive) != source.ARCHIVE_BYTES or hashlib.sha256(archive).hexdigest() != source.DIGEST:
        raise ValueError("Unpinned English V2 source")
    with ZipFile(io.BytesIO(archive)) as z:
        original=z.read("RPT_BI_KP2027_V2_QA.docx")
        mapping=list(csv.DictReader(io.StringIO(z.read("lesson_mapping_QA.csv").decode("utf-8-sig"))))
        summary=json.loads(z.read("qa_summary.json"))
    expected=list(source.EXPECTED)
    if (list(sorted(inventory))!=expected or
        [int(r["lesson"]) for r in mapping]!=expected or
        summary["lesson_count"]!=150 or summary["active_standards"]!=24 or
        summary["printed_page_coverage"]!=111 or
        Counter(int(r["unit"]) for r in mapping)!=UNIT_COUNTS):
        raise ValueError("RPT and RPH inventory mismatch")
    doc=Document(io.BytesIO(original))
    if len(doc.tables)!=14 or len(doc.tables[0].rows)!=1:
        raise ValueError("Unexpected source RPT layout")
    seen=[]
    for table in doc.tables[1:]:
        if len(table.columns)!=6 or table.rows[0].cells[0].text!="Week":
            raise ValueError("Unexpected RPT table")
        for row in table.rows[1:]:
            cells=row.cells
            n=int(cells[1].text.strip())
            seen.append(n)
            m=mapping[n-1]
            item=inventory[n]
            if (int(m["unit"])!=item["unit"] or m["unit_name"]!=item["unit_name"]
                or m["cs"]!=item["content_standard"] or m["ls"]!=item["learning_standard"]
                or m["title"]!=item["title"]):
                raise ValueError("RPH manifest and mapping disagree")
            prefix=f"Unit {m['unit']}: {m['unit_name']} — "
            old=prefix+m["source_focus"]+f" ({m['skill']})"
            new=prefix+item["title"]+f" ({m['skill']})"
            if norm(cells[2].text) not in (norm(old),norm(new)):
                raise ValueError("Original RPT topic mismatch")
            csls=norm(cells[3].text)
            if not csls.startswith(m["cs"]+" ") or not re.search(r"(?<![0-9.])"+re.escape(m["ls"])+r" ",csls):
                raise ValueError("Original RPT standard mismatch")
            expected_book="p. "+m["book"]
            if not norm(cells[5].text).startswith(norm(expected_book)):
                raise ValueError("Original textbook page mismatch")
            if len(cells[2].paragraphs)!=1:
                raise ValueError("Unexpected topic format")
            replace_paragraph(cells[2].paragraphs[0],new)
    if seen!=expected:
        raise ValueError("RPT lesson sequence changed")
    # Original cover already has a centered crest slot, a school field and
    # one teacher field. Do not use the old left-logo/classic RPT helper.
    school,teacher,state,logo=_identity_fields(identity or {})
    for label,value in (("SCHOOL NAME",school),("TEACHER NAME",teacher)):
        positions=[i for i,p in enumerate(doc.paragraphs) if p.text==label]
        if len(positions)!=1:
            raise ValueError("Unexpected cover field")
        p=doc.paragraphs[positions[0]+1]
        if not p.text or set(p.text.strip())!={"_"}:
            raise ValueError("Missing cover placeholder")
        if value:
            replace_paragraph(p,value)
            if len(value)>90:
                p.runs[0].font.size=Pt(10)
    if logo:
        cell=doc.tables[0].cell(0,0)
        if "CREST" not in cell.text.upper():
            raise ValueError("Missing crest placeholder")
        p=cell.paragraphs[0]
        for other in cell.paragraphs:
            for run in other.runs:
                run.text=""
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(io.BytesIO(logo),height=Inches(.72))
    out=io.BytesIO()
    doc.save(out)
    return out.getvalue()

class PdfQAError(ValueError):
    """Controlled diagnostics: only QA codes and numeric positions, never document contents."""


def verify_pdf(pdf, word=None):
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=EXPECTED_PAGES:
            raise PdfQAError(f"page_count={len(d)} expected={EXPECTED_PAGES}")
        seen=[]
        page_text=[]
        for page_number,page in enumerate(d,1):
            text=page.get_text()
            page_text.append(norm(text))
            if not text.strip() or abs(page.rect.width-841.89)>2 or abs(page.rect.height-595.28)>2:
                raise PdfQAError(f"page_geometry page={page_number} width={page.rect.width:.1f} height={page.rect.height:.1f} blank={int(not text.strip())}")
            seen.extend(int(n) for n in re.findall(r"(?m)^\\s*(\\d{3})\\s*$",text))
            for block in page.get_text("blocks"):
                if block[0]<3 or block[1]<3 or block[2]>page.rect.width-3 or block[3]>page.rect.height-3:
                    raise PdfQAError(f"block_bounds page={page_number} x0={block[0]:.1f} y0={block[1]:.1f} x1={block[2]:.1f} y1={block[3]:.1f}")
        if seen!=list(source.EXPECTED):
            first=next((i for i,(a,b) in enumerate(zip(seen,source.EXPECTED),1) if a!=b),0)
            raise PdfQAError(f"lesson_sequence count={len(seen)} first_mismatch={first}")
        if word is not None:
            from docx import Document
            doc=Document(io.BytesIO(word))
            rows=[row.cells for table in doc.tables[1:] for row in table.rows[1:]]
            if len(rows)!=150:
                raise PdfQAError(f"word_rows count={len(rows)}")
            for cells in rows:
                topic=norm(cells[2].text)
                if not any(topic in t for t in page_text):
                    raise PdfQAError(f"title_missing lesson={int(cells[1].text.strip())}")
    return pdf

def render(config,identity=None,converter=None):
    from web import rpt_word_master_remote
    archive,inventory=source.load_private(config["supabase_url"],config["supabase_key"])
    word=repair_word(archive,inventory,identity)
    pdf=(converter or rpt_word_master_remote.convert)(word,EXPECTED_PAGES,timeout=28)
    return word,verify_pdf(pdf,word)

def check_production():
    """Operator-only read-only real archive conversion. No profile, quota or storage mutation."""
    import logging
    import fitz
    from web_v1_telegram_auth_routes import _config
    log=logging.getLogger("gunicorn.error")
    stage="config"
    try:
        config=_config()
        if not config or config.get("account_backend")!="supabase":
            raise ValueError("Private config unavailable")
        stage="real_archive_and_word"
        archive,inventory=source.load_private(config["supabase_url"],config["supabase_key"])
        word=repair_word(archive,inventory)
        stage="word_master_converter"
        from web import rpt_word_master_remote
        pdf=rpt_word_master_remote.convert(word,EXPECTED_PAGES,timeout=28)
        stage="pdf_geometry_and_titles"
        verify_pdf(pdf,word)
        with fitz.open(stream=pdf,filetype="pdf") as document:
            page_count=len(document)
        log.info("KP2027_ENGLISH_V2_RPT_REAL_QA_OK lessons=%d pages=%d word_sha=%s pdf_sha=%s",
                 len(inventory),page_count,hashlib.sha256(word).hexdigest(),hashlib.sha256(pdf).hexdigest())
    except PdfQAError as exc:
        log.warning("KP2027_ENGLISH_V2_RPT_REAL_QA_FAILED stage=%s detail=%s",stage,str(exc))
    except Exception as exc:
        log.warning("KP2027_ENGLISH_V2_RPT_REAL_QA_FAILED stage=%s type=%s",stage,type(exc).__name__)
