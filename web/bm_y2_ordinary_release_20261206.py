"""Textbook-reviewed ordinary BM Year 2 teacher release; preserve all native rows."""
import os
import re
import json
from io import BytesIO
from pathlib import Path
from functools import lru_cache

SOURCE = "bm-y2-ordinary-reviewed"
FLAG = "CIKGULAJU_BM_Y2_ORDINARY_RELEASE_ENABLED"
PREFIX = "bm2rph-"
THEME = "Kebersihan dan Kesihatan"
UNIT = "Kebersihan Bermula dari Rumah"
ROOT = Path(__file__).resolve().parents[1]
_data = json.loads((ROOT / "audits/bm_y2_ordinary_release_allowlist_20261206.json").read_text(encoding="utf-8"))
if _data["status"] != "EDITORIAL_CONTENT_PASS_ORDINARY":
    raise ValueError("Ordinary release approval missing")
APPROVED = {r["pdp"]: r for r in _data["records"]}
# Independent guard: never open any of the 17 PKJR slots.
HELD = {5,10,17,46,54,70,74,79,88,93,107,112,116,121,127,139,144}
if len(APPROVED) != len(_data["records"]) or set(APPROVED) != set(range(1,165))-HELD or any("PKJR" in r["title"] for r in APPROVED.values()):
    raise ValueError("Unreleased record in ordinary catalogue")

def enabled():
    return os.environ.get(FLAG, "1") == "1"

def normalized(value):
    return " ".join(re.sub(r"^(?:tema|unit)\s+\d+\s*[:.\-–]?\s*", "", str(value).strip(), flags=re.I).casefold().split())

def matches(row, title):
    return any(normalized(row.get(key, "")) == normalized(title) for key in ("value", "label"))

def missing(rows, title):
    return not any(matches(row, title) for row in rows)

def distinct(values):
    return list(dict.fromkeys(values))

def candidates(theme=None, unit=None):
    return [r for r in APPROVED.values()
            if (theme is None or normalized(r["theme"]) == normalized(theme))
            and (unit is None or normalized(r["unit"]) == normalized(unit))]

def add_themes(source, year):
    old = source.list_bm_themes(year)
    if not enabled() or year != 2:
        return old
    return list(old) + [{"value":t,"label":t} for t in distinct(r["theme"] for r in APPROVED.values()) if missing(old,t)]

def _theme(source, theme):
    """A synthetic theme is valid solely when no authoritative equivalent exists."""
    matching = [r for r in source.list_bm_themes(2) if matches(r,theme)]
    if len(matching) > 1:
        raise ValueError("Ambiguous native theme")
    if matching:
        if matching[0]["value"] != theme:
            raise ValueError("Native theme key mismatch")
        return theme
    if theme not in distinct(r["theme"] for r in APPROVED.values()):
        raise ValueError("Unknown review theme")
    return None

def add_units(source, year, theme):
    if not enabled() or year != 2 or not candidates(theme):
        return source.list_bm_units(year,theme)
    native_theme = _theme(source,theme)
    old = source.list_bm_units(year,native_theme) if native_theme is not None else []
    return list(old) + [{"value":u,"label":u} for u in distinct(r["unit"] for r in candidates(theme)) if missing(old,u)]

def _native_topics(source, theme, unit):
    native_theme = _theme(source,theme)
    units = source.list_bm_units(2,native_theme) if native_theme is not None else []
    matching = [r for r in units if matches(r,unit)]
    if len(matching) > 1:
        raise ValueError("Ambiguous native unit")
    if matching:
        if matching[0]["value"] != unit:
            raise ValueError("Native unit key mismatch")
        return source.list_bm_topics(2,native_theme,unit), True
    if unit not in distinct(r["unit"] for r in candidates(theme)):
        raise ValueError("Unknown review unit")
    return [], False

TOPIC_PREFIX = "bm2premium-topic:"

def add_topics(year, theme, unit, rows):
    if not enabled() or year != 2:
        return rows
    extra = []
    for title in distinct(r["title"] for r in candidates(theme,unit)):
        if missing(rows,title):
            extra.append({"value":title,"label":title})
        else:
            # Keep the existing native topic exactly as-is; distinguish reviewed
            # premium selection so no legacy PdP or file is overwritten.
            extra.append({"value":TOPIC_PREFIX+title,"label":title+" — RPH Premium"})
    return list(rows) + extra

def topics(source, year, theme, unit):
    if not enabled() or year != 2 or not candidates(theme,unit):
        return source.list_bm_topics(year,theme,unit)
    old, _ = _native_topics(source,theme,unit)
    return add_topics(year,theme,unit,old)

def new_pdps(source, year, theme, unit, topic):
    if not enabled() or year != 2 or not candidates(theme,unit):
        return None
    old, native = _native_topics(source,theme,unit)
    premium = topic.startswith(TOPIC_PREFIX)
    selected = topic[len(TOPIC_PREFIX):] if premium else topic
    matched = [r for r in candidates(theme,unit) if r["title"] == selected]
    if matched and (missing(old,selected) if not premium else not missing(old,selected)):
        return [{"value":f"{PREFIX}{r['pdp']:03d}", "label":f"PdP {r['pdp']:03d} — {r['title']} • {r['skill']}",
                 "pdp_no":r["pdp"],"skill":r["skill"],"textbook_ref":f"BT{1 if r['pdp']<95 else 2} m/s {r['page']}" if r["page"] is not None else "",
                 "activitybook_ref":r.get("activitybook_ref","")} for r in matched]
    return None if native else []

def resolve(year, unit, token, source=None):
    if not enabled() or year != 2 or not isinstance(token,str) or not re.fullmatch(r"bm2rph-\d{3}",token):
        raise ValueError("Invalid release selection")
    n = int(token[len(PREFIX):])
    if n not in APPROVED or normalized(unit) != normalized(APPROVED[n]["unit"]):
        raise ValueError("Unreleased PdP")
    if source is None:
        from web.authoritative_http_source import AuthoritativeHttpCurriculumSource
        source = AuthoritativeHttpCurriculumSource(os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL","").strip(),
                                                   os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN",""))
    item = APPROVED[n]
    themes = [r["value"] for r in source.list_bm_themes(2) if matches(r,item["theme"])]
    if len(themes)>1:
        raise ValueError("Ambiguous source theme")
    theme = themes[0] if themes else item["theme"]
    old,_ = _native_topics(source,theme,unit)
    # Premium token is an isolated namespace; native choices are not replaced.
    return n

def word(n, teacher):
    if not enabled() or type(n) is not int or n not in APPROVED:
        raise ValueError("Unreleased PdP")
    from docx import Document
    from tools.bm_kssr_y2_premium_print_candidate_20261204 import (print_record, print_reference, draft_word, ordinary_adjustments, ORDINARY_SUPPLEMENT, DETAIL, early_records, FOLLOWUP_DRAFTS, last_six_overlay)
    item = APPROVED[n]
    title, sp, page = item["title"], item["sp"], item["page"]
    row, ref = print_record(n), print_reference(n)
    if n in ORDINARY_SUPPLEMENT:
        detail = tuple(row[k] for k in ("objective","induction","closure","emk","pak21","bbm")) if n in early_records() else DETAIL[n]
        row, ref, _ = ordinary_adjustments(n,row,ref,detail)
    if (row["title"] != title or row["page"] != page or row["theme"] != item["theme"]
            or normalized(row["unit"]) != normalized(item["unit"]) or "PKJR" in row["title"]
            or not ref["sp"].startswith(sp + " ")):
        raise ValueError("Released content identity changed")
    fields = {"teacher_class": teacher.get("class", ""), "teacher_date": teacher.get("date", ""),
              "teacher_students": teacher.get("students", "")}
    time = teacher.get("time", "")
    if time:
        parts = time.split(" - ")
        if len(parts) != 2:
            raise ValueError("Both start and end times required")
        fields.update(teacher_start=parts[0], teacher_end=parts[1])
    if teacher.get("reflection"):
        fields.update(reflection_mode="manual", reflection=teacher["reflection"])
    doc = Document(BytesIO(draft_word(n, fields, ordinary_release=True)))
    footer = doc.sections[0].footer.paragraphs[0]
    expected = ("DRAF SEMAKAN — BUKAN UNTUK EDARAN"
                + (" | Melodi belum disahkan" if n in (75,80,103,153,158) else "")
                + (" | Sesi susulan belum disahkan" if n in FOLLOWUP_DRAFTS or n in (2,7,13,22,34,35,36,43,44) else "")
                + (" | Padanan akhir belum diluluskan" if n in last_six_overlay() or n in early_records() else ""))
    if footer.text != expected:
        raise ValueError("Unresolved draft warning")
    # Remove only the exact approved draft stamp. Keep layout and source content.
    for run in footer.runs:
        run.text = ""
    if os.getenv("CIKGULAJU_RPH_BLACK_TYPE_BM2", "1") == "1":
        from web.rph_black_type import apply as apply_house_type
        apply_house_type(doc)
    output = BytesIO()
    doc.save(output)
    return output.getvalue()

def document(n, fmt, teacher):
    raw = word(n, teacher)
    if fmt == "word":
        return BytesIO(raw)
    if fmt == "pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(raw, 1, timeout=90))
    raise ValueError("Invalid document format")
