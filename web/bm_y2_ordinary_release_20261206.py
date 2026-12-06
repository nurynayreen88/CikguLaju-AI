"""Explicit, narrow teacher release; the 164-item draft bank stays private."""
import os
import re
from io import BytesIO

SOURCE = "bm-y2-ordinary-reviewed"
FLAG = "CIKGULAJU_BM_Y2_ORDINARY_RELEASE_ENABLED"
PREFIX = "bm2rph-"
THEME = "Kebersihan dan Kesihatan"
UNIT = "Kebersihan Bermula dari Rumah"
# 50 content pass; 51/52 textbook-checked corrections in first-batch overlay.
# No PKJR, follow-up, unresolved source or duplicate legacy PdP is admitted.
APPROVED = {
    50: ("Basuh Sebelum Makan", "3.2.2 (i), (ii)", 46, "Menulis"),
    51: ("Utamakan Kebersihan Diri", "4.2.1 (ii)", 47, "Seni Bahasa"),
    52: ("Kemas di Dapur", "5.1.3 (iv)", 48, "Tatabahasa"),
}

def enabled():
    return os.environ.get(FLAG, "1") == "1"

def normalized(value):
    return " ".join(re.sub(r"^(?:tema|unit)\s+\d+\s*[:.\-–]?\s*", "", str(value).strip(), flags=re.I).casefold().split())

def scope(year, theme, unit):
    return (enabled() and year == 2 and normalized(theme) == normalized(THEME)
            and normalized(unit) == normalized(UNIT))

def matches(row, title):
    return any(normalized(row.get(key, "")) == normalized(title) for key in ("value", "label"))

def missing(rows, title):
    return not any(matches(row, title) for row in rows)

def add_topics(year, theme, unit, rows):
    if not scope(year, theme, unit):
        return rows
    return list(rows) + [{"value": title, "label": title}
                         for title, _, _, _ in APPROVED.values() if missing(rows, title)]

def new_pdps(source, year, theme, unit, topic):
    if not scope(year, theme, unit):
        return None
    for n, (title, sp, page, skill) in APPROVED.items():
        if topic == title and missing(source.list_bm_topics(year, theme, unit), title):
            return [{"value": f"{PREFIX}{n:03d}", "label": f"PdP {n:03d} — {title} • {skill}",
                     "pdp_no": n, "skill": skill, "textbook_ref": f"BT1 m/s {page}", "activitybook_ref": ""}]
    return None

def resolve(year, unit, token, source=None):
    if not enabled() or year != 2 or not isinstance(token, str) or not re.fullmatch(r"bm2rph-\d{3}", token):
        raise ValueError("Invalid release selection")
    n = int(token[len(PREFIX):])
    if n not in APPROVED or normalized(unit) != normalized(UNIT):
        raise ValueError("Unreleased PdP")
    if source is None:
        from web.authoritative_http_source import AuthoritativeHttpCurriculumSource
        source = AuthoritativeHttpCurriculumSource(
            os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL", "").strip(),
            os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN", ""))
    themes = [r["value"] for r in source.list_bm_themes(2) if matches(r, THEME)]
    if len(themes) != 1:
        raise ValueError("Native theme not uniquely established")
    units = [r["value"] for r in source.list_bm_units(2, themes[0]) if matches(r, UNIT)]
    if units != [unit] or not missing(source.list_bm_topics(2, themes[0], unit), APPROVED[n][0]):
        raise ValueError("Native identity conflict")
    return n

def word(n, teacher):
    if not enabled() or type(n) is not int or n not in APPROVED:
        raise ValueError("Unreleased PdP")
    from docx import Document
    from tools.bm_kssr_y2_premium_print_candidate_20261204 import print_record, print_reference, draft_word
    title, sp, page, _ = APPROVED[n]
    row, ref = print_record(n), print_reference(n)
    if (row["title"] != title or row["page"] != page or row["theme"] != THEME
            or normalized(row["unit"]) != normalized(UNIT) or "PKJR" in row["title"]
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
    doc = Document(BytesIO(draft_word(n, fields)))
    footer = doc.sections[0].footer.paragraphs[0]
    if footer.text != "DRAF SEMAKAN — BUKAN UNTUK EDARAN":
        raise ValueError("Unresolved draft warning")
    # Remove only the exact approved draft stamp. Keep layout and source content.
    for run in footer.runs:
        run.text = ""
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
