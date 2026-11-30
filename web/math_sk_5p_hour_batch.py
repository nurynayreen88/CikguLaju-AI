"""Print-reviewed 60-minute Mathematics SK Year 4 RPH sources."""
import hashlib
import json

from web.math_sk_5p_batch_expansion import checked_json

HOUR_IDS = frozenset("SK27-MATH-Y4-L" + n for n in ["001","002","003","004","006","007","008","009","010","012","013","014"])
BANK_PATH = "audits/rph_5p_math_sk_t4_60min_batch01_20261130.json"
LOCK_PATH = "audits/rph_5p_math_sk_t4_60min_batch01_print_locks_20261130.json"


def record_for(lesson):
    if lesson not in HOUR_IDS:
        raise ValueError("Unknown 60-minute lesson")
    bank = checked_json(BANK_PATH, "884213ce08b707fa39f0aedb45790ae286fc0863")
    locks = checked_json(LOCK_PATH, "70cddefa148aab6b5f9d53c817ab2dabdd5e5d52")
    records = {record["lesson_id"]: record for record in bank["records"]}
    if (
        len(bank["records"]) != len(HOUR_IDS)
        or set(records) != HOUR_IDS
        or set(locks["records"]) != HOUR_IDS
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
    lock = checked_json(LOCK_PATH, "70cddefa148aab6b5f9d53c817ab2dabdd5e5d52")["records"][lesson]
    source = lock["source"]
    raw = json.dumps(source, ensure_ascii=False, sort_keys=True).encode()
    if hashlib.sha256(raw).hexdigest() != lock["sha256"]:
        raise ValueError("60-minute source differs from print QA")
    return source, lock["sha256"]
