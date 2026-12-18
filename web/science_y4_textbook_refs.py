"""Source-anchored, references-only overlay for ordinary Sains Tahun 4 staging."""
import json
import os
from functools import lru_cache
from pathlib import Path
import re

FLAG = "CIKGULAJU_SCIENCE_Y4_TEXTBOOK_REF_STAGING"
HOLD = {"SCI-Y4-PDP-048"}
MANIFEST = Path(__file__).resolve().parents[1] / "staging/sains/y4_textbook_reference_review_20261207.json"


def _checked_pages(row):
    numbers = set()
    for part in row["pages"].split(","):
        endpoints = [int(n) for n in part.split("–")]
        numbers.update(range(endpoints[0], endpoints[-1]+1))
    tags = row.get("tagged_printed_pages", [])
    return (row.get("page_review") == "CODE_PRINTED_IN_RANGE" and bool(tags)
            and all(type(n) is int and n in numbers for n in tags))


@lru_cache(maxsize=1)
def _bank():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = data["references"]
    bank = {r["id"]: r for r in rows}
    if (data["status"] != "STAGING_ONLY" or data["year"] != 4 or data["subject"] != "SCIENCE"
            or data["variant"] != "ordinary" or len(rows) != 79 or len(bank) != 79
            or set(bank) != {f"SCI-Y4-PDP-{n:03d}" for n in range(1,80)}
            or any(not re.fullmatch(r"u[a-f0-9]{24}", row["unit_token"]) or
                   not re.fullmatch(r"\d{1,3}(?:–\d{1,3})?(?:,\d{1,3}(?:–\d{1,3})?)*",row["pages"]) or not _checked_pages(row)
                   for row in rows)):
        raise ValueError("Unverified Year 4 reference draft")
    flagged = {row["id"] for row in rows if row.get("needs_activity_review") is True}
    if flagged != HOLD or any(type(row.get("needs_activity_review")) is not bool for row in rows):
        raise ValueError("Unexpected Year 4 activity review set")
    return {key: row for key, row in bank.items() if key not in HOLD}


def add_references(year, subject, variant, choices):
    if ((year,subject,variant)!=(4,"SCIENCE","ordinary")
            or os.getenv(FLAG)!="1"):
        return choices
    bank = _bank()
    result = []
    for choice in choices:
        row = bank.get(choice.get("value"))
        match = re.fullmatch(r"PdP(?: \d+)? • (.+?)(?: · (?:30|60) minit)?", choice.get("label",""))
        if (row and not choice.get("textbook_ref") and choice.get("origin_unit")==row["unit_token"]
                and match and match[1] == row["title"]):
            prefix = "Buku Teks (rujukan sokongan) m/s " if row["status"].startswith("Sokongan") else "Buku Teks m/s "
            choice = {**choice,"textbook_ref":prefix+row["pages"]}
        result.append(choice)
    return result
