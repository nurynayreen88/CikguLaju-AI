"""PSV worksheets: exact native source and byte-verified private PDF pairs."""
import json
import re
from pathlib import Path
from web.native_telegram_sequence_rph_client import _read
from web.worksheet_complete_pdf import _pdf, MAX_SIZE

CATALOG = Path(__file__).resolve().parents[1] / "worksheets/staging/psv_sk_y2_first13_20261130.json"
FIELDS = ("unit_title", "focus", "technique", "sk", "sp", "book_reference", "source_path")

def resolve_psv(year, unit, token):
    if type(year) is not int or year != 2 or not isinstance(token, str):
        return None
    match = re.fullmatch(r"v-2-(00[1-9]|01[0-3])", token)
    if not match or not isinstance(unit, str):
        return None
    lesson = int(match[1])
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if (catalog.get("scope"), catalog.get("subject")) != ("KSSR SK", "PSV"):
        return None
    matches = [r for r in catalog["records"] if r.get("year") == year and r.get("pdp") == lesson
               and r.get("unit_title") == unit and r.get("qa", {}).get("archive_crc_and_a4_verified") is True]
    if len(matches) != 1:
        return None
    record = matches[0]
    row = _read("worksheet-identity", {"year": year, "lesson": lesson}, route="/internal/rph/v1/psv")
    if (not isinstance(row, dict) or row.get("available") is not True
            or row.get("year") != year or row.get("subject") != "PSV" or row.get("lesson") != lesson
            or any(not isinstance(record.get(k), str) or not record[k] or row.get(k) != record[k] for k in FIELDS)):
        return None
    for key in ("student", "teacher_key"):
        asset = record.get(key)
        if (not isinstance(asset, dict)
                or not re.fullmatch(r"[A-Za-z0-9_-]{10,100}", str(asset.get("drive_file_id", "")))
                or not re.fullmatch(r"[a-f0-9]{64}", str(asset.get("sha256", "")))
                or type(asset.get("size_bytes")) is not int or not 450 <= asset["size_bytes"] <= MAX_SIZE):
            return None
    if record["student"]["sha256"] == record["teacher_key"]["sha256"]:
        return None
    return record

def _asset_pdf(asset):
    return _pdf(asset["drive_file_id"], asset["sha256"], asset["size_bytes"])

def available_psv(year, unit, token):
    record = resolve_psv(year, unit, token)
    if record is None:
        return False
    return all(_asset_pdf(record[k]) for k in ("student", "teacher_key"))

def complete_psv_pdf(year, unit, token, kind):
    if kind not in ("murid", "skema"):
        return None
    record = resolve_psv(year, unit, token)
    if record is None:
        return None
    asset = record["student" if kind == "murid" else "teacher_key"]
    return _asset_pdf(asset), f"CIKGULAJU_LATIHAN_PSV_T{year}_{record['pdp']:03d}_{kind.upper()}.pdf"
