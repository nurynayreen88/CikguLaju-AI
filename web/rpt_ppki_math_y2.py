"""Exact 49-PdP Mathematics PPKI RPT. Serve only through the existing paid RPT gate."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

CODE = "matematik_ppki"
LABEL = "Matematik (PPKI)"
YEAR = 2
FLAG = "CIKGULAJU_RPT_PPKI_MATH_Y2_49"
KEY = "CIKGULAJU_RPT_PPKI_MATH_Y2_49_KEY"
NAME = "CIKGULAJU_RPT_MATEMATIK_PPKI_TAHUN_2_2027"
_PINS = {'pdf': (303696, 'dc7e3bed9b14afacdb6928f15eb1660dd4bbbe6b0f65acdd860b330b1392aeed', 'da8e71997fd4a34446e03d4cdaa27055d06ab6142348d3d362646c2239fa18d8'), 'docx': (78352, '505feff14a4829995d4a28bbf87ce08fd72018d0c50176577e1caedd750534d0', 'bc113f470241faedab70189151e62e78c42655af8c69dd542b45960edf160df7')}
_FORMATS = {"pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def enabled(year=YEAR):
    return (type(year) is int and year == YEAR and os.getenv(FLAG) == "1"
            and re.fullmatch(r"[0-9a-f]{64}", os.getenv(KEY, "")) is not None)


@lru_cache(maxsize=2)
def _read(fmt):
    size, encrypted_sha, plain_sha = _PINS[fmt]
    path = Path(__file__).with_name(f"rpt_ppki_math_y2_{fmt}.b64")
    with path.open("rb") as f:
        raw = f.read(700001)
    if len(raw) > 700000:
        raise ValueError("RPT private asset too large")
    enc = b64decode(b"".join(raw.split()), validate=True)
    if len(enc) != size or sha256(enc).hexdigest() != encrypted_sha:
        raise ValueError("Wrong encrypted RPT")
    output = subprocess.run(
        ["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
         "-md", "sha256", "-pass", "env:" + KEY], input=enc, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=12, check=True,
        env={KEY: os.environ[KEY], "PATH": os.defpath},
    ).stdout
    if sha256(output).hexdigest() != plain_sha:
        raise ValueError("Wrong RPT content")
    return output, plain_sha


def document(year, fmt):
    if not enabled(year) or fmt not in _FORMATS:
        raise ValueError("RPT not available")
    data, digest = _read(fmt)
    return data, digest, _FORMATS[fmt], f"{NAME}.{fmt}"


def catalog_entry(paid):
    return {"code": CODE, "label": LABEL, "years": [{
        "year": YEAR, "status": "AGIHAN UNIT 1–6",
        "pdf_ready": True, "docx_ready": True, "download_enabled": bool(paid),
        "docx_download_enabled": bool(paid), "word_paid_only": True,
        "docx_url": f"/api/rpt/2027/all/{CODE}/{YEAR}.docx",
        "is_draft": False,
        "note": "49 PdP bagi 6 unit. PdP 011 dan 012 belum dimasukkan kerana perbezaan kod standard. Guru melaras tarikh mengikut jadual kelas.",
    }]}
