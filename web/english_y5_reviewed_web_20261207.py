"""Web-only English Year 5 delivery from already teacher-reviewed source files.

Keep existing Telegram final-release gate (including its delivery evidence) and
teacher-choice proposals unchanged. Use the existing three-table English layout.
"""
from io import BytesIO
import os
import re
from pathlib import Path
from functools import lru_cache
from web.english_y5_standalone_runtime import (
    _passes_qa, _CONTENT_QA_GATES, CHOICE_LESSONS, LESSON_ROOT,
)
from web.english_y5_fixed_draft_preview_runtime import preview_rows

SOURCE = "english-y5-teacher-reviewed-web"
FLAG = "CIKGULAJU_ENGLISH_Y5_REVIEWED_WEB_ENABLED"
_APPROVAL = ("teacher_approved", *_CONTENT_QA_GATES)
SUBJECTS = {"ENGLISH": "Bahasa Inggeris"}

def enabled():
    return os.environ.get(FLAG,"1") == "1"

def reviewed_fields(number, root=LESSON_ROOT):
    if not enabled() or type(number) is not int or number in CHOICE_LESSONS:
        return None
    return _fields(number,Path(root).resolve())

@lru_cache(maxsize=160)
def _fields(number,root):
    source=root/f"lesson_{number:03d}.md"
    if not source.is_file() or source.is_symlink() or not _passes_qa(number,root,_APPROVAL):
        return None
    rows=preview_rows({"year":5,"subject":"ENGLISH","lesson_no":number}, {}, root=root)
    if not rows:
        return None
    topic = rows.get("TAJUK","")
    draft = "CADANGAN CIKGULAJU (DRAF) — "
    if not topic.startswith(draft) or not topic[len(draft):].strip():
        return None
    rows["TAJUK"] = topic[len(draft):]
    return tuple((key,value) for key,value in rows.items())

def descriptor(number, unit, teacher, root=LESSON_ROOT):
    fields=reviewed_fields(number,root)
    if fields is None:
        return None
    from web.telegram_rph_parity import build_layout
    data={"year":5,"subject":"ENGLISH","unit":unit,"lesson":number,"teacher":teacher,
          "fields":[{"label":key,"value":value} for key,value in fields],
          "source":SOURCE,"status":"READY","formats":["word","pdf"]}
    data["title"]=dict(fields)["TAJUK"]
    layout=build_layout(data,SUBJECTS)
    data["telegram_layout"]=layout
    layout["phases"][1]["activity"]=layout["phases"][1]["activity"].removeprefix("AKTIVITI UTAMA:\n")
    timing=re.findall(
        r"(?im)^\s*(?:\d+\.\s*)?(?:\*\*)?"
        r"(?:Set induction|Activity [123]|Closure)\s*\((\d+) min(?:utes)?\)",
        (Path(root)/f"lesson_{number:03d}.md").read_text(encoding="utf-8"),
    )
    if len(timing)==5 and sum(map(int,timing))==60:
        for phase, amount in zip(layout["phases"],(int(timing[0]),sum(map(int,timing[1:4])),int(timing[4]))):
            if not phase["notes"]:
                phase["notes"]=f"{amount} min"
    # Reuse the existing English layout and formatting. Set a concrete, editable
    # reflection only when the teacher has not supplied their own.
    if not teacher.get("reflection"):
        criteria=str(dict(fields).get("KRITERIA KEJAYAAN") or "").strip().rstrip(".")
        if criteria:
            footer=data["telegram_layout"]["footer"][-1]
            footer["value"]=(
                "____ / ____ pupils met the success criteria: "+criteria+".\n"
                "____ pupils require further support. Follow-up: ____________________"
            )
    return data

def document(data, fmt):
    from web.rph_table_layout import build_rph_table_docx
    if not enabled() or data.get("subject")!="ENGLISH" or data.get("year")!=5 or data.get("source")!=SOURCE:
        raise ValueError("Unsupported reviewed RPH selection")
    doc = build_rph_table_docx(data,SUBJECTS)
    if fmt=="word":
        return doc
    if fmt=="pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(doc.getvalue(),1,timeout=90))
    raise ValueError("Unsupported reviewed RPH format")
