"""Optional BM SK Years 2–6 road-safety RPH, separate from ordinary and legacy IDs."""
import json
import os
from datetime import date
from io import BytesIO
from pathlib import Path
import re

SOURCE = "bm-pkjr-reviewed"
PREFIX = "bmpkjr-"
THEME = "PKJR"
THEME_LABEL = "PKJR — Pendidikan Keselamatan Jalan Raya"
FLAG = "CIKGULAJU_BM_PKJR_ENABLED"
_DATA = json.loads((Path(__file__).resolve().parents[1] / "audits/bm_pkjr_catalogue_20261207.json").read_text(encoding="utf-8"))
ROWS = {(row["year"], row["n"]): row for row in _DATA["records"]}
if len(ROWS) != len(_DATA["records"]) or any(y not in (2, 3, 4, 5, 6) or not r["reviewed_source"] for (y, _), r in ROWS.items()):
    raise ValueError("Unreviewed or duplicate PKJR catalogue rows")
DAYS = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")


def enabled(year):
    return os.environ.get(FLAG, "1") == "1" and any(y == year for y, _ in ROWS)


def append_theme(year, rows):
    return list(rows) + [{"value": THEME, "label": THEME_LABEL}] if enabled(year) else rows


def choices(year, kind, unit, topic):
    if not enabled(year):
        return []
    rows = [r for (y, _), r in ROWS.items() if y == year]
    if kind == "bm-units":
        return [{"value": u, "label": u} for u in dict.fromkeys(r["unit"] for r in rows)]
    rows = [r for r in rows if r["unit"] == unit]
    if kind == "bm-topics":
        return [{"value": r["title"], "label": r["title"]} for r in rows]
    if kind == "bm-pdp":
        return [{"value": f"{PREFIX}{year}-{r['n']:02}", "label": f"{r['title']} • {r['skill']}",
                 "pdp_no": r["n"], "skill": r["skill"], "textbook_ref": "",
                 "activitybook_ref": f"BAM PKJR T{year}, Aktiviti {r['n']}, m/s {r['page']}"}
                for r in rows if r["title"] == topic]
    return []


def resolve(year, unit, token):
    m = re.fullmatch(r"bmpkjr-([23456])-(\d{2})", token or "")
    if m is None or not enabled(year) or int(m[1]) != year:
        raise ValueError("Invalid PKJR token")
    n = int(m[2])
    row = ROWS.get((year, n))
    if not row or row["unit"] != unit:
        raise ValueError("Unknown PKJR choice")
    return n


def word(year, n, teacher):
    if not enabled(year) or (year, n) not in ROWS:
        raise ValueError("Unreleased PKJR")
    teacher = dict(teacher)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", teacher.get("date", "")):
        actual = date.fromisoformat(teacher["date"])
        teacher["date"] = actual.strftime("%d/%m/%Y")
        teacher["day"] = DAYS[actual.weekday()]
    from web.bm_y3_format_20261207 import render_word
    out = BytesIO()
    render_word(ROWS[(year, n)], out, teacher, release=True)
    return out.getvalue()


def document(year, n, fmt, teacher):
    raw = word(year, n, teacher)
    if fmt == "word":
        return BytesIO(raw)
    if fmt == "pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(raw, 1, timeout=90))
    raise ValueError("Unknown PKJR format")
