"""Print-reviewed 60-minute Mathematics SK Year 4 RPH sources."""
import hashlib
import json

from web.math_sk_5p_batch_expansion import checked_json

FIRST_HOUR_IDS = frozenset("SK27-MATH-Y4-L" + n for n in ["001","002","003","004","006","007","008","009","010","012","013","014"])
BANK_PATH = "audits/rph_5p_math_sk_t4_60min_batch01_20261130.json"
LOCK_PATH = "audits/rph_5p_math_sk_t4_60min_batch01_print_locks_20261130.json"

REMAINING_BANKS = (
    ("audits/math_sk_y4_hour_remaining_01.json", "a79973b0251555864c4560e7963686246148d758",
     ("016", "018", "020", "022", "024", "025", "026", "027", "029")),
    ("audits/math_sk_y4_hour_remaining_02.json", "1dff241464395c0a5e569168b317935fdbb9521d",
     ("031", "032", "033", "035", "036", "038", "039", "041", "042")),
    ("audits/math_sk_y4_hour_remaining_03.json", "2a33c328f7e6e5e952f1b9bf86066e1b08ee11ae",
     ("043", "045", "047", "049", "051", "052", "053", "054", "056")),
    ("audits/math_sk_y4_hour_remaining_04.json", "8e406b66ad65a6fab8b6f4e1510ceca2cfe273d4",
     ("059", "060", "062", "065", "068", "069", "070", "072", "075")),
    ("audits/math_sk_y4_hour_remaining_05.json", "22ccef3e017c9f09530cd9624bdf7428a92a4373",
     ("076", "078", "079", "080", "081", "083", "085", "087", "089")),
    ("audits/math_sk_y4_hour_remaining_06.json", "f1f5823ce03c65301fbf45186221c97897fbff56",
     ("090", "091", "093", "095", "096", "097", "098", "099", "101")),
    ("audits/math_sk_y4_hour_remaining_07.json", "2e95c3a36d5a9acc133c4cbc511875f582c1ffe7",
     ("102", "104", "105", "107", "109", "110", "111", "114", "116")),
)
REMAINING_BY_ID = {
    "SK27-MATH-Y4-L" + number: (path, digest)
    for path, digest, numbers in REMAINING_BANKS
    for number in numbers
}
HOUR_IDS = FIRST_HOUR_IDS | REMAINING_BY_ID.keys()


def _remaining(lesson):
    path, digest = REMAINING_BY_ID[lesson]
    bank = checked_json(path, digest)
    if bank["schema"] != "math-sk-y4-hour-v1":
        raise ValueError("Unknown Mathematics 5P source format")
    entry = bank["records"][lesson]
    source = entry["source"]
    if (source["lesson_id"], source["year"], source["curriculum"], source["subject"]) != (
        lesson, 4, "KSSR SK", "Matematik"
    ):
        raise ValueError("Mathematics 5P lesson identity mismatch")
    if len(entry["phase_minutes"]) != 5 or sum(entry["phase_minutes"]) + entry["closure_minutes"] != 60:
        raise ValueError("Mathematics 5P duration mismatch")
    raw = json.dumps(source, ensure_ascii=False, sort_keys=True).encode()
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("Mathematics 5P source lock mismatch")
    return entry


def record_for(lesson):
    if lesson not in HOUR_IDS:
        raise ValueError("Unknown 60-minute lesson")
    if lesson in REMAINING_BY_ID:
        entry = _remaining(lesson)
        return {
            "lesson_id": lesson,
            "year": 4,
            "curriculum": "KSSR SK",
            "title": entry["title"],
            "sp_codes": entry["sp_codes"],
            "duration_minutes": 60,
            "phase_minutes": entry["phase_minutes"],
            "closure_minutes": entry["closure_minutes"],
            "phases": entry["phases"],
            "ready": False,
        }
    bank = checked_json(BANK_PATH, "884213ce08b707fa39f0aedb45790ae286fc0863")
    locks = checked_json(LOCK_PATH, "70cddefa148aab6b5f9d53c817ab2dabdd5e5d52")
    records = {record["lesson_id"]: record for record in bank["records"]}
    if (
        len(bank["records"]) != len(FIRST_HOUR_IDS)
        or set(records) != FIRST_HOUR_IDS
        or set(locks["records"]) != FIRST_HOUR_IDS
        or locks["qa_run"] != 46375954192
    ):
        raise ValueError("60-minute inventory differs from print QA")
    record = records[lesson]
    if record["duration_minutes"] != 60 or sum(record["phase_minutes"]) + record["closure_minutes"] != 60:
        raise ValueError("60-minute duration differs from print QA")
    return {**record, "sp_codes": locks["records"][lesson]["sp_codes"]}


def source_for(record):
    lesson = record["lesson_id"]
    if record_for(lesson) != record:
        raise ValueError("60-minute candidate changed")
    if lesson in REMAINING_BY_ID:
        entry = _remaining(lesson)
        return entry["source"], entry["sha256"]
    lock = checked_json(LOCK_PATH, "70cddefa148aab6b5f9d53c817ab2dabdd5e5d52")["records"][lesson]
    source = lock["source"]
    raw = json.dumps(source, ensure_ascii=False, sort_keys=True).encode()
    if hashlib.sha256(raw).hexdigest() != lock["sha256"]:
        raise ValueError("60-minute source differs from print QA")
    return source, lock["sha256"]
