"""Resolve private PPKI cohort settings within Render's service variable cap."""
import json
import os
import re
from functools import lru_cache

BUNDLE = "CIKGULAJU_PPKI_RELEASE_ENV"
_NAME = re.compile(r"CIKGULAJU_(?:RPT_)?PPKI_[A-Z0-9_]{1,112}")
_VALUE = re.compile(r"(?:[01]|[0-9a-f]{64})")


@lru_cache(maxsize=2)
def _bundle(raw):
    if not raw or len(raw) > 16384:
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return {}
    if not isinstance(data, dict) or not all(
        _NAME.fullmatch(k) and k != BUNDLE and isinstance(v, str) and _VALUE.fullmatch(v)
        for k, v in data.items()
    ):
        return {}
    return data


def release_setting(name, default=None):
    # Direct values, including explicit "0" or empty, keep rollback precedence.
    value = os.environ.get(name)
    if value is not None:
        return value
    return _bundle(os.environ.get(BUNDLE, "")).get(name, default)
