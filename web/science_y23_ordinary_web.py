"""Isolated Web release adapter for ordinary Sains SK Years 2 and 3."""
import json
import os
import re
from datetime import date
from functools import lru_cache
from io import BytesIO
from pathlib import Path

SOURCE = "sains-sk-y23-ordinary-reviewed"
FLAG = "CIKGULAJU_SCIENCE_Y23_ORDINARY_WEB_ENABLED"
MANIFEST = Path(__file__).resolve().parents[1] / "audits/science_y23_ordinary_web_approved_20261207.json"
PREFIX = "sci-ordinary-y"
DAYS = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")
LABEL = re.compile(r"^(PdP(?: \d+)? • )(.+?)( · (?:30|60) minit)?$")
UNIT = re.compile(r"^u[a-f0-9]{24}$")


def enabled(year, subject):
    return (type(year) is int and year in (2, 3) and subject == "SCIENCE"
            and os.getenv(FLAG, "1") == "1")


@lru_cache(maxsize=1)
def records():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    old, new = data["existing_repairs"], data["new_candidates"]
    result = {r["existing_id"]: r for r in old} | {r["release_id"]: r for r in new}
    if (data["status"] != "APPROVED_WEB_ORDINARY" or data["variant"] != "ordinary"
            or len(old) != 2 or len(new) != 5 or len(result) != 7
            or any(r.get("ready") is not True or r.get("year") not in (2, 3)
                   for r in result.values())):
        raise ValueError("Unexpected Science ordinary approved release manifest")
    return result


def _anchor(record):
    return record.get("expected") or record["expected_anchor"]


def _title(label):
    match = LABEL.fullmatch(label)
    return match[2] if match else None


def _unit_title(label):
    return label.split(" • ", 1)[-1]


def _matches_anchor(record, unit_label, rows):
    expected = _anchor(record)
    if _unit_title(unit_label) != expected["unit_title"]:
        return False
    matches = [row for row in rows if row["value"] == expected["pdp_sequence_code"]]
    return len(matches) == 1 and _title(matches[0]["label"]) == expected["pdp_title"]


def options(year, subject, source_units, tagged):
    if not enabled(year, subject):
        return tagged
    from web.math_unit_groups import tagged_math_lessons
    candidates = {key: row for key, row in records().items() if row["year"] == year}
    units = {unit["value"]: unit["label"] for unit in source_units}
    raw = {}
    for row in tagged:
        raw.setdefault(row.get("origin_unit"), []).append(row)
    output = []
    seen = {row["value"] for row in tagged}
    for row in tagged:
        token, unit = row["value"], row.get("origin_unit")
        label = units.get(unit, "")
        group = raw[unit]
        repair = candidates.get(token)
        if repair and _matches_anchor(repair, label, group):
            prefix = LABEL.fullmatch(row["label"])[1]
            row = {k: v for k, v in row.items() if k != "science_copy_pages"}
            row.update(label=prefix + repair["title"], textbook_ref="Buku Teks m/s " + repair["book"])
        output.append(row)
        for key, pending in candidates.items():
            if (key in seen or "release_id" not in pending or pending["after"] != token
                    or not _matches_anchor(pending, label, group)):
                continue
            if any(_title(old["label"]) == pending["title"] for old in group):
                continue
            output.extend(tagged_math_lessons([(unit, [{
                "value": key, "label": "PdP • " + pending["title"],
                "textbook_ref": "Buku Teks m/s " + pending["book"],
            }])]))
    return output


def resolve(year, subject, unit, token):
    if not enabled(year, subject):
        return None
    target = records().get(token)
    if target is None or target["year"] != year:
        return None
    from web.native_telegram_sequence_rph_client import list_native_units, list_native_lessons
    from web.math_unit_groups import tagged_math_lessons
    if not UNIT.fullmatch(unit):
        raise ValueError("Invalid Science unit")
    units = list_native_units(year, subject)
    chosen = [row for row in units if row["value"] == unit]
    if len(chosen) != 1 or _unit_title(chosen[0]["label"]) != _anchor(target)["unit_title"]:
        if "release_id" in target:
            raise ValueError("Unknown Science unit for added PdP")
        return None
    tagged = tagged_math_lessons([(unit, list_native_lessons(year, subject, unit))])
    matches = [row for row in options(year, subject, chosen, tagged) if
               row["value"] == token and _title(row["label"]) == target["title"]]
    if len(matches) == 1:
        return target
    if "release_id" in target:
        raise ValueError("Science addition not available")
    return None


def fields(record):
    src = record["content"]
    result = {"topic": record["title"], "reflection": ""}
    if "existing_id" in record:
        return result | src
    return result | {
        "sk": f"{src['sk']['code']} {src['sk']['text']}",
        "sp": "\n".join(f"{q['code']} {q['text']}" for q in src["sp"]),
        "objective": src["objective"],
        "criteria": src["criterion"],
        "induction": src["set_induksi"],
        "activities": "\n".join(a["title"] + "\n" + "\n".join(
            f"{i}. {s}" for i, s in enumerate(a["steps"], 1)) for a in src["aktiviti_utama"]),
        "assessment": src["penilaian"],
        "closure": src["penutup"],
        "bbm": src["bbm"],
        "pak21": src["pak21"],
        "emk": src["emk"],
        "remedial_enrichment": "Pemulihan: " + src["pemulihan"] + "\nPengayaan: " + src["pengayaan"],
    }


def document(record, fmt, teacher):
    from web.science_y23_ordinary_word import render_word
    profile = dict(teacher)
    if profile.get("date"):
        day = date.fromisoformat(profile["date"])
        profile["date"] = day.strftime("%d/%m/%Y")
        profile["day"] = DAYS[day.weekday()]
    content = fields(record)
    custom = (profile.get("reflection") or "").strip()
    criteria = " ".join(content["criteria"].split())
    if not criteria:
        raise ValueError("Missing Science success criterion")
    remedial = next((line.partition(":")[2].strip()
                    for line in content["remedial_enrichment"].splitlines()
                    if line.partition(":")[0].strip().casefold() == "pemulihan"), "")
    content["reflection"] = custom or (
        criteria + "\nBilangan murid menguasai: \n"
        "Bilangan murid belum menguasai: \nTindakan susulan: "
        + (remedial or "Bimbing mengikut aktiviti pemulihan.")
    )
    content["bbm"] += "\nBuku Teks m/s " + record["book"]
    raw = render_word(record, content, profile)
    from web.rph_subject_palette import recolor_rph
    raw = recolor_rph(raw, "SCIENCE", ("E4F1E5",))
    if fmt == "word":
        return BytesIO(raw)
    if fmt == "pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(raw, 1, timeout=90))
    raise ValueError("Invalid Science document format")

