"""Staging only: compact English SJK Year 1 using the private Bright Minds archive.

No new archive, no SK changes, no user route or release flag. The same compact
activities feed RPH and RPT. School timetable determines lesson duration.
"""
from copy import deepcopy
from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from web import kp2027_english_y1_v2_private as source
from web import kp2027_english_y1_v2_rpt as rpt_source

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / "audits/kp2027_english_sjk_y1_compact_activity_overlay_20261204.json"
LABEL = "Bahasa Inggeris SJK"
PREFIX = "CIKGULAJU_KP2027_ENGLISH_SJK_YEAR1"

@lru_cache(maxsize=1)
def activities():
    data = json.loads(OVERLAY.read_text(encoding="utf-8"))
    rows = data["records"]
    if (data["status"] != "QA_HOLD" or data["ready"] is not False
            or data["label"] != LABEL or data["duration_minutes"] is not None
            or data["source_archive_sha256"] != source.DIGEST
            or tuple(r["lesson"] for r in rows) != source.EXPECTED):
        raise ValueError("Unexpected SJK overlay")
    for row in rows:
        if set(row) != {"lesson","model","guided","application","criterion"}:
            raise ValueError("Invalid compact activity fields")
        for key in ("model","guided","application","criterion"):
            if not isinstance(row[key],str) or not 0 < len(row[key]) <= 180:
                raise ValueError("Invalid compact activity length")
    if len({r["model"] for r in rows}) != 150:
        raise ValueError("Duplicate lesson model")
    return {r["lesson"]:r for r in rows}

def replace(p,text):
    rpt_source.replace_paragraph(p,text)

def replace_cell(cell, texts, prototypes=None):
    """Copy existing paragraph styling, not the content of the SK activities."""
    from docx.text.paragraph import Paragraph
    old = list(cell.paragraphs)
    if not old or not all(p.runs for p in old):
        raise ValueError("Unexpected template paragraphs")
    prot = prototypes or [old[0]]*len(texts)
    if len(prot) != len(texts):
        raise ValueError("Paragraph prototype mismatch")
    for (value,bold),template in zip(texts,prot):
        xml = deepcopy(template._p)
        cell._tc.append(xml)
        p = Paragraph(xml,cell)
        replace(p,value)
        p.runs[0].bold = bold
    for p in old:
        p._p.getparent().remove(p._p)

def replace_labels(doc):
    """Only change known edition markers, preserving style and user identity."""
    changes = {
        "ENGLISH  •  YEAR 1":"ENGLISH SJK  •  YEAR 1",
        "KURIKULUM PERSEKOLAHAN 2027  |  V2 (Text Book Based)":"KURIKULUM PERSEKOLAHAN 2027",
        "English SK  •  Year 1  •  2027":"English SJK  •  Year 1  •  2027",
        "ANNUAL TEACHING PLAN — ENGLISH YEAR 1":"ANNUAL TEACHING PLAN — ENGLISH SJK YEAR 1",
        "ANNUAL TEACHING PLAN  •  ENGLISH YEAR 1  •  KP2027":"ANNUAL TEACHING PLAN  •  ENGLISH SJK YEAR 1  •  KP2027",
    }
    for p in doc.paragraphs:
        if p.text in changes:
            replace(p,changes[p.text])
    for sec in doc.sections:
        for part in (sec.header,sec.first_page_header,sec.even_page_header):
            for p in part.paragraphs:
                if p.text in changes:
                    replace(p,changes[p.text])

def compact_word(original,row,fields=None):
    from docx import Document
    from docx.shared import Pt
    # Personalize with the established private SK template before adaptation.
    word,_ = source.personalize(original,row,fields or {})
    d = Document(BytesIO(word))
    if tuple(len(t.rows) for t in d.tables)!=(1,9,4,2):
        raise ValueError("Unexpected RPH template")
    a = activities()[row["lesson"]]
    subject = d.tables[0].cell(0,0).paragraphs[0]
    if source.normalized(subject.text)!="Subject English":
        raise ValueError("Unexpected source subject")
    # Preserve the label and tab structure; do not create a second subject field.
    replace(subject,"Subject\tEnglish SJK")
    standard=d.tables[1]
    cs,ls=standard.cell(0,1).text,standard.cell(1,1).text
    for n,label in ((2,"Learning Objectives"),(3,"Success Criteria"),(8,"Assessment")):
        if standard.cell(n,0).text!=label:
            raise ValueError("Unexpected RPH assessment fields")
    # Preserve original curriculum objective; focus the evidence and assessment.
    replace_cell(standard.cell(3,1),[(a["criterion"],False)])
    replace_cell(standard.cell(8,1),[("Observe individual evidence: "+a["criterion"],False)])
    phase=d.tables[2]
    if [phase.cell(n,0).text for n in (1,2,3)]!=["Set Induction","Main Activities","Closure"]:
        raise ValueError("Unexpected teaching phases")
    replace_cell(phase.cell(1,1),[("1. Introduce the Student Book topic and learning target.",False)])
    main=phase.cell(2,1)
    headings=[p for p in main.paragraphs if p.text.startswith("Activity ")]
    steps=[p for p in main.paragraphs if p.text.startswith("1. ")]
    if len(headings)!=3 or len(steps)<3:
        raise ValueError("Unexpected activity styles")
    lines=[]
    for n,(title,key) in enumerate((("Model and notice","model"),("Guided practice","guided"),("Apply and check","application")),1):
        lines.extend([(f"Activity {n} — {title}",True),("1. "+a[key],False)])
    replace_cell(main,lines,[p for pair in zip(headings,steps) for p in pair])
    replace_cell(phase.cell(3,1),[("1. Review one response and identify pupils needing support.",False)])
    # Keep the existing remedial/enrichment content and manual/auto reflection.
    ref=d.tables[-1].cell(1,1).paragraphs[0]
    if ref.runs:
        ref.runs[0].font.size=Pt(9)
    for p in d.paragraphs:
        if p.text.strip()=="V2 (Text Book Based)":
            replace(p,"English SJK")
        elif "V2 (Text Book Based)" in p.text:
            replace(p,p.text.replace("V2 (Text Book Based)","SJK"))
    d.core_properties.title=f"English SJK Year 1 — {row['title']}"
    d.core_properties.subject="KP2027 English SJK"
    if standard.cell(0,1).text!=cs or standard.cell(1,1).text!=ls:
        raise ValueError("Standards changed")
    expected=[cs,ls,standard.cell(2,1).text,standard.cell(5,1).text,
              row["title"],"English SJK",a["criterion"],
              *(a[k] for k in ("model","guided","application")),ref.text]
    for p in d.tables[0].cell(0,1).paragraphs:
        if "\t" in p.text:
            expected.append(p.text.split("\t",1)[1])
    out=BytesIO()
    d.save(out)
    return out.getvalue(),expected

def verify_rph(pdf,expected):
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as doc:
        if len(doc)!=1 or abs(doc[0].rect.width-595.28)>2 or abs(doc[0].rect.height-841.89)>2:
            raise ValueError("SJK RPH page geometry")
        p=doc[0]
        text=source.normalized(p.get_text())
        for i,value in enumerate(expected):
            if value and source.normalized(value) not in text:
                raise ValueError(f"SJK RPH missing expected field {i}")
        for block in p.get_text("blocks"):
            if block[0]<5 or block[1]<5 or block[2]>p.rect.width-5 or block[3]>p.rect.height-5:
                raise ValueError("SJK RPH outside safe bounds")
    return pdf

def rph_word(archive,rows,number,fields=None):
    if type(number) is not int or number not in source.EXPECTED:
        raise ValueError("Unknown SJK lesson")
    row=rows[number]
    with ZipFile(BytesIO(archive)) as z:
        raw=source.verify_member(z,row,"word")
    return compact_word(raw,row,fields)

def rpt_word(archive,rows,identity=None):
    from docx import Document
    d=Document(BytesIO(rpt_source.repair_word(archive,rows,identity)))
    replace_labels(d)
    notes=[
        ("One common lesson sequence for SK.", "One common sequence of 150 lessons for SJKC and SJKT. Teaching blocks follow the shared textbook sequence; the school adapts lesson duration and grouping to its verified timetable and annual allocation. Reserve assessment time and state-specific holidays."),
        ("Term breaks (2027 V1 reference;", "Term breaks: refer to the official 2027 school calendar and relevant state holidays. No new dates are prescribed in this planning draft."),
        ("Dates and actual lesson allocation", "Confirm actual dates and allocation with the school before use. Compact core tasks are matched to all 150 Bright Minds lessons; use remedial and enrichment work as needed."),
        ("Ministry of Education Malaysia. Dokumen Kurikulum Bahasa Inggeris SK", "Ministry of Education Malaysia. Dokumen Kurikulum Bahasa Inggeris Sekolah Jenis Kebangsaan Tahun 1, Kurikulum Persekolahan 2027, ISBN 978-967-420-800-4."),
        ("CikguLaju English SK Year 1 RPT V1", "CikguLaju English SJK Year 1: shared Bright Minds sequence with compact SJK activities."),
        ("The SJK curriculum and allocation must be confirmed independently.", "All 24 active Learning Standards match the SK curriculum. Confirm final SJK time allocation and actual Activity Book/audio references before release."),
    ]
    for prefix,new in notes:
        matches=[p for p in d.paragraphs if p.text.startswith(prefix)]
        if len(matches)!=1:
            raise ValueError("Unexpected RPT note")
        replace(matches[0],new)
    seen=[]
    compact=activities()
    for t in d.tables[1:]:
        for row in t.rows[1:]:
            cells=row.cells
            n=int(cells[1].text)
            seen.append(n)
            a=compact[n]
            # Two concise lines, retaining the original cell's paragraph styling.
            ps=cells[4].paragraphs
            if len(ps)!=2:
                raise ValueError("Unexpected RPT activity layout")
            replace(ps[0],a["guided"]+" "+a["application"])
            replace(ps[1],"Evidence: "+a["criterion"])
    if tuple(seen)!=source.EXPECTED:
        raise ValueError("SJK RPT sequence changed")
    d.core_properties.title="Annual Teaching Plan — English SJK Year 1"
    d.core_properties.subject="KP2027 English SJK"
    out=BytesIO()
    d.save(out)
    return out.getvalue()

def verify_rpt(pdf,word):
    import fitz
    rpt_source.verify_pdf(pdf,word)
    with fitz.open(stream=pdf,filetype="pdf") as d:
        pages=[source.normalized(p.get_text()) for p in d]
        text=source.normalized(" ".join(pages))
        if "ENGLISH SJK" not in text or "978-967-420-800-4" not in text:
            raise ValueError("Missing SJK edition reference")
        import re
        lesson_pages={}
        for page in d:
            for match in re.findall(r"(?m)^\s*(\d{3})\s*$",page.get_text()):
                lesson_pages[int(match)]=source.normalized(page.get_text())
        for n,a in activities().items():
            for key in ("guided","application","criterion"):
                if source.normalized(a[key]) not in lesson_pages.get(n,""):
                    raise ValueError(f"SJK RPT missing activity {n} {key}")
    return pdf


def check_real_documents(config, converter, numbers=(1,15,40,81,103,150)):
    """Read-only real archive validation; all Word masters and bounded PDF samples.

    Explicitly report partial PDF coverage. No route, account lookup, quota debit,
    DB writes, archive copies, user data, or production enablement.
    """
    import logging
    from hashlib import sha256
    log=logging.getLogger("gunicorn.error")
    if not isinstance(numbers,tuple) or len(set(numbers))!=len(numbers):
        raise ValueError("Invalid sample selection")
    raw,rows=source.load_private(config["supabase_url"],config["supabase_key"])
    all_words=0
    pdf_count=0
    for n in source.EXPECTED:
        try:
            word,expected=rph_word(raw,rows,n)
            all_words+=1
            if n in numbers:
                pdf=converter(word,1,timeout=28)
                verify_rph(pdf,expected)
                pdf_count+=1
                log.info("KP2027_ENGLISH_SJK_RPH_SAMPLE_PASS lesson=%03d",n)
        except Exception as exc:
            raise ValueError(f"SJK RPH QA failed lesson={n:03d} type={type(exc).__name__}: {str(exc) if type(exc) is ValueError and str(exc).startswith('SJK RPH') else 'controlled failure'}") from None
    rpt=rpt_word(raw,rows)
    pdf=converter(rpt,rpt_source.EXPECTED_PAGES,timeout=45)
    verify_rpt(pdf,rpt)
    result={"word_count":all_words,"pdf_sample_count":pdf_count,
            "rpt_pages":rpt_source.EXPECTED_PAGES,
            "rpt_word_sha":sha256(rpt).hexdigest(),"rpt_pdf_sha":sha256(pdf).hexdigest()}
    log.info("KP2027_ENGLISH_SJK_REAL_QA words=%d pdf_samples=%d rpt_pages=%d",
             all_words,pdf_count,result["rpt_pages"])
    return result
