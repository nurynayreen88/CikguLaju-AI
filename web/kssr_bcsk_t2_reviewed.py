"""Checksum-pinned KSSR Bahasa Cina SK Tahun 2. Keep private storage and existing entitlements."""
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import monotonic
import json
import re

from web.native_telegram_rph_client import NativeRPHUnavailable
from web.rph_teacher_reflection import clean_reflection, valid_teacher_fields

SUBJECT = "BCSK"
LABEL = "Bahasa Cina SK"
SOURCE = "kssr-bcsk-t2-reviewed"
YEARS = (2,)
EDITION = "bcsk-t2-kssr-2027-v1"
FORMATS = {"word": "docx", "pdf": "pdf"}
RAW = Path(__file__).with_name("kssr_bcsk_t2_index.json").read_bytes()
INDEX = json.loads(RAW)
ROWS = {row["no"]: row for row in INDEX["lessons"]}
PINS = INDEX["rpt"]
MARKER = {"edition": EDITION, "manifest_sha256": sha256(RAW).hexdigest()}
if INDEX["edition"] != EDITION or list(ROWS) != [f"{i:03}" for i in range(1,97)]:
    raise RuntimeError("Invalid BCSK year 2 edition")

def _get(name, limit):
    # Reuse the server-side private storage client. No bucket or credential reaches the browser.
    from web.transisi_sk_133 import _read
    return _read(EDITION + "/" + name, limit)

@lru_cache(maxsize=2)
def _ready(slot):
    try:
        return json.loads(_get("live.json", 300)) == MARKER
    except (OSError, ValueError, RuntimeError):
        return False
    except Exception:
        return False

def ready(year):
    return type(year) is int and year in YEARS and _ready(int(monotonic() // 30))

def choices(unit=None):
    if unit is None:
        return [{"value": k, "label": v, "status": "READY"}
                for k, v in dict((r["unit"], r["unit_label"]) for r in ROWS.values()).items()]
    return [{"value": n, "label": f"PdP {n}: {r['title']}", "status": "READY",
             "formats": list(FORMATS)} for n, r in ROWS.items() if r["unit"] == unit]

def selection(unit, lesson):
    row = ROWS.get(lesson)
    if row is None or row["unit"] != unit:
        raise NativeRPHUnavailable("Pilihan Bahasa Cina SK tidak sah")
    return row

def _file(name, pin, suffix):
    magic = b"PK\x03\x04" if suffix == "docx" else b"%PDF-"
    size = pin["bytes"]
    if type(size) is not int or not 1024 <= size <= 4_000_000:
        raise ValueError("Invalid file size")
    raw = _get(name, size)
    if len(raw) != size or not raw.startswith(magic) or sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("Invalid BCSK file")
    return raw

def rpt_document(fmt):
    suffix = FORMATS[fmt]
    return BytesIO(_file(f"rpt.{suffix}", PINS[suffix], suffix))

def _personalize(raw, teacher):
    from docx import Document
    d = Document(BytesIO(raw))
    panel = d.tables[0].cell(0, 2).paragraphs
    when = teacher["date"] or ""
    day = ("星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日")[
        date.fromisoformat(when).weekday()] if when else ""
    values = [teacher["class"], when, day, teacher["time"], teacher["students"]]
    labels = ["班级", "日期", "星期", "时间", "人数"]
    if len(panel) != len(labels):
        raise ValueError("Unexpected class box")
    # Preserve the tab alignment and cell styling in every master.
    for par, label, value in zip(panel, labels, values, strict=True):
        if par.text != label + "\t:" or len(par.runs) != 1:
            raise ValueError("Unexpected BCSK class field")
        if value:
            par.runs[0].text += " " + str(value)
    reflection = clean_reflection(teacher.get("reflection") or "")
    if reflection:
        box = d.tables[-1].rows[-1].cells[-1]
        if len(box.paragraphs) != 2 or len(box.paragraphs[0].runs) != 1:
            raise ValueError("Unexpected reflection layout")
        box.paragraphs[0].runs[0].text = reflection
        other = box.paragraphs[1]
        box._tc.remove(other._p)
    out = BytesIO()
    d.save(out)
    return out.getvalue()

def document(selected, fmt):
    try:
        if (selected["year"], selected["subject"], selected["source"]) != (2, SUBJECT, SOURCE):
            raise ValueError("Invalid BCSK request")
        row = selection(selected["unit"], selected["lesson"])
        if not ready(selected["year"]) or not valid_teacher_fields(selected["teacher"]):
            raise ValueError("Unavailable BCSK bank")
        teacher = selected["teacher"]
        suffix = FORMATS[fmt]
        if not any(teacher.values()):
            return BytesIO(_file(f"{row['no']}.{suffix}", row["assets"][suffix], suffix))
        word = _file(f"{row['no']}.docx", row["assets"]["docx"], "docx")
        word = _personalize(word, teacher)
        if fmt == "word":
            return BytesIO(word)
        from web.kssr_rbt_t4_reviewed import _office_pdf
        return BytesIO(_office_pdf(word))
    except Exception as exc:
        raise NativeRPHUnavailable("Fail Bahasa Cina SK belum dapat disahkan") from exc
