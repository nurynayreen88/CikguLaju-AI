"""Re-layout a real, authenticated native English RPH without changing its content.

Only recognised Word table structure may be transformed. Changes never affect
standards, references, quota, Telegram source records or KP2027.
"""
from io import BytesIO
import os
import re
from zipfile import BadZipFile

from web.english_y5_reviewed_web_20261207 import render_word

FLAG="CIKGULAJU_KSSR_ENGLISH_NATIVE_RELAYOUT_ENABLED"
YEARS=(2,3,4,6)
_META={
    "Subject", "Year / Form", "Date", "Day", "Time", "Class", "Number of Pupils", "Topic",
    "Main Content Standard", "Main Learning Standard", "Complementary Content Standard",
    "Complementary Learning Standard", "Learning Objectives", "Success Criteria",
    "Prior Knowledge", "Teaching and Learning Materials", "Assessment",
}
_MAP={
    "Cross-Curricular Elements / Values":"CCE / Values",
    "HOTS / 21st Century Learning":"HOTS / 21st Century Skills",
}
_PHASES=("Set Induction","Main Activities","Closure")
_FOOTER=("Remedial / Enrichment","Reflection")

def applicable(selected):
    return (
        selected.get("subject")=="ENGLISH"
        and type(selected.get("year")) is int and selected["year"] in YEARS
        and selected.get("source")=="existing-standalone-rph"
        and str(selected.get("selection") or "").startswith(f"e-{selected['year']}-")
        and os.environ.get(FLAG,"1")=="1"
    )

def _pairs(rows):
    result={}
    for row in rows:
        if len(row.cells)!=2:
            raise ValueError("Unrecognised native metadata table")
        label=row.cells[0].text.strip()
        if label in result or not label:
            raise ValueError("Ambiguous native label")
        result[label]=row.cells[1].text
    return result

def _parse(native, year):
    try:
        from docx import Document
        from docx.opc.exceptions import PackageNotFoundError
        from docx.oxml.ns import qn
        from lxml.etree import XMLSyntaxError
    except ImportError as exc:
        raise ValueError("Native Word layout parser unavailable") from exc
    try:
        d=Document(BytesIO(native))
    except (BadZipFile, PackageNotFoundError, XMLSyntaxError) as exc:
        raise ValueError("Unsupported native Word package") from exc
    ignored=(qn("w:tbl"),qn("w:sectPr"),qn("w:p"))
    if len(d.tables)!=3 or any(x.tag not in ignored for x in d.element.body):
        raise ValueError("Unknown native RPH table structure")
    opaque={qn("w:"+name) for name in ("hyperlink","drawing","object","sdt","fldSimple")}
    if any(e.tag in opaque for e in d.element.body.iter()):
        raise ValueError("Native lesson has content that cannot be moved losslessly")
    free=[p.text.strip() for p in d.paragraphs if p.text.strip()]
    if free!=["DAILY LESSON PLAN"]:
        raise ValueError("Unexpected native content outside the tables")
    info,activities,footer=d.tables
    head=_pairs(info.rows)
    if not _META.issubset(head) or not (set(head)-_META).issubset(set(_MAP)|set(_MAP.values())):
        raise ValueError("Unknown English metadata labels")
    if not re.fullmatch(rf"(?i)(?:Year|Tahun)\s+{year}",head["Year / Form"].strip()):
        raise ValueError("Native RPH year mismatch")
    if head["Subject"].strip().casefold() not in ("english","english language","english language sk","bahasa inggeris"):
        raise ValueError("Native RPH subject mismatch")
    if len(activities.rows)!=4 or tuple(c.text.strip() for c in activities.rows[0].cells) not in (
            ("Phase","Teaching and Learning Activities","Notes"),
            ("Phase / Time","Teaching and Learning Activities","Notes")):
        raise ValueError("Unknown native teaching activities table")
    phases=[]
    for row,label in zip(activities.rows[1:],_PHASES):
        if len(row.cells)!=3 or not row.cells[0].text.startswith(label):
            raise ValueError("Unrecognised native phase label")
        phases.append({"label":row.cells[0].text,"activity":row.cells[1].text,"notes":row.cells[2].text})
    tail=_pairs(footer.rows)
    if tuple(tail)!=_FOOTER:
        raise ValueError("Unknown native reflection")
    header={}
    for key,value in head.items():
        key=_MAP.get(key,key)
        if key in header:
            raise ValueError("Conflicting native value")
        header[key]=value
    return {
        "header":[{"label":key,"value":value} for key,value in header.items()],
        "phases":phases,
        "footer":[{"label":k,"value":v} for k,v in tail.items()],
    }

def reformat(native, selected):
    if not applicable(selected):
        raise ValueError("Native English RPH design not enabled")
    layout=_parse(native,selected["year"])
    data={**selected,"telegram_layout":layout,"keep_native_labels":True}
    out=BytesIO()
    render_word(data,out)
    from web.rph_subject_palette import recolor_rph
    return BytesIO(recolor_rph(out.getvalue(), "ENGLISH", ("F2EAF6", "E7EFF7")))
