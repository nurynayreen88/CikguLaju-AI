"""Original reviewed Mathematics PDF assets; native source matching only."""
from pathlib import Path
import json
import re
from web.native_telegram_sequence_rph_client import _selection, _read
from web.worksheet_complete_pdf import _pdf

CATALOG = Path(__file__).resolve().parents[1] / "worksheets/staging/math_t2_verified_20261128.json"

def _norm(value):
    return " ".join(str(value or "").split()).casefold()

def _code(value):
    # Normalize only the optional whitespace before an explicit subpart.
    return re.sub(r"\s+\(", "(", value.strip())

def resolve_math(year, unit, token):
    if type(year) is not int or not 1 <= year <= 6:
        return None
    catalog_path = CATALOG if year == 2 else CATALOG.parent / f"math_t{year}_verified.json"
    if not catalog_path.is_file():
        return None
    route, args = _selection(year, "MATH", unit, token)
    row = _read("worksheet-identity", args, route=route)
    if (not isinstance(row, dict) or row.get("available") is not True
            or row.get("year") != year or row.get("subject") != "MATH"
            or row.get("unit") != args["unit"] or row.get("token") != token):
        return None
    standards = row.get("standards")
    if not isinstance(standards, list) or not standards or not all(
            isinstance(s, dict) and isinstance(s.get("sk"), str)
            and isinstance(s.get("sp"), str) for s in standards):
        return None
    pairs = {(_code(s["sk"]), _code(s["sp"])) for s in standards}
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if (catalog.get("scope"), catalog.get("subject"), catalog.get("year")) != ("KSSR SK", "MATH", year):
        return None
    matches = [r for r in catalog["records"]
               if r.get("runtime_unit") == unit and r.get("runtime_lesson") == token
               and _norm(r["title"]) == _norm(row.get("topic"))
               and pairs == {(_code(r["sk"]), _code(r["sp"]))}
               and r["qa"].get("storage_integrity_verified") is True
               and r["qa"].get("answer_key_match") is True]
    return matches[0] if len(matches) == 1 else None

def worksheet_parts(record):
    """Return explicit reviewed parts, or the original single-pair interface."""
    parts = record.get("parts")
    if parts is None:
        return [("", record)]
    if not isinstance(parts, list) or not 1 <= len(parts) <= 4:
        return []
    keys = set()
    result = []
    for part in parts:
        if not isinstance(part, dict):
            return []
        key = part.get("key")
        if (not isinstance(key, str) or not re.fullmatch(r"[a-z]{1,16}", key)
                or key in keys or not isinstance(part.get("title"), str)
                or not part["title"].strip() or not isinstance(part.get("student"), dict)
                or not isinstance(part.get("teacher_key"), dict)):
            return []
        keys.add(key)
        result.append((key, part))
    return result

def complete_math_pdf(year, unit, token, kind):
    if not isinstance(kind, str) or not re.fullmatch(r"(murid|skema)(-[a-z]{1,16})?", kind):
        return None
    base, _, key = kind.partition("-")
    record = resolve_math(year, unit, token)
    if record is None:
        return None
    matches = [part for name, part in worksheet_parts(record) if name == key]
    if len(matches) != 1:
        return None
    part = matches[0]
    asset = part["student" if base == "murid" else "teacher_key"]
    slug = re.sub(r"[^A-Z0-9]+", "_", part["title"].upper()).strip("_")
    if not slug:
        return None
    filename = f"CIKGULAJU_LATIHAN_MATH_T{year}_" + slug + "_" + base.upper() + ".pdf"
    return _pdf(asset["drive_file_id"], asset["sha256"], asset["size_bytes"]), filename
