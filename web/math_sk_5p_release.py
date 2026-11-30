"""Scoped release allowlist for the internally reviewed Mathematics SK batch 01.
Source checks and ordinary RPH availability are still mandatory at runtime.
"""
import os
from hashlib import sha1
from pathlib import Path
from web.math_sk_5p_batch_expansion import NEW_IDS, record_for, print_lock

from web import math_sk_5p_hour_batch as hour_batch

ROOT=Path(__file__).resolve().parents[1]
APPROVED=frozenset("SK27-MATH-Y4-L"+n for n in ("044","046","048","050","055","063","071","073"))
FLAG="CIKGULAJU_MATH_SK_5P_ENABLED"
LOCKS={
    "audits/rph_5p_math_sk_t4_batch01_20261130.json":"fdb79706533334c0e2974cb69f23f1ad09373b2b",
    "audits/rph_5p_math_sk_t4_batch01_print_locks_20261130.json":"302ba243d35686929895c4ffcb8944206f0ba195",
}
def is_released(year,lesson):
    if os.getenv(FLAG,"1")!="1" or type(year) is not int or year!=4 or not isinstance(lesson,str) or lesson not in (APPROVED | NEW_IDS | hour_batch.HOUR_IDS):
        return False
    try:
        if lesson in hour_batch.HOUR_IDS:
            hour_batch.record_for(lesson)
            return True
        if lesson in NEW_IDS:
            record_for(lesson)
            print_lock(lesson)
            return True
        for path,digest in LOCKS.items():
            raw=(ROOT/path).read_bytes()
            if sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=digest:
                return False
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return True
