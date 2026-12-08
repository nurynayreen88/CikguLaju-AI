"""Exact 98-PdP BM PPKI RPT. Serve only through the existing paid RPT gate."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

CODE = "bahasa_melayu_ppki"
LABEL = "Bahasa Melayu (PPKI)"
YEAR = 2
FLAG = "CIKGULAJU_RPT_PPKI_BM_Y2_98"
KEY = "CIKGULAJU_RPT_PPKI_BM_Y2_98_KEY"
NAME = "CIKGULAJU_RPT_BAHASA_MELAYU_PPKI_TAHUN_2_2027"
_PINS = {'pdf': (468128, '9fbed36bfc207224669902911052860588a0dd73c3e4f7d091477df9fd3f44a4', 'd3ca4cc186e7c7d847c6a6db0c5e80465c03a10029eb5e5c93c72c5f43815c9e'), 'docx': (82912, 'b5323de9c39b35c71898db986940c99a26ca0835f0cc5ee82b91e19eec206e5c', 'cf8fb52c5337a23dba0500076e5844490b8d16dc39422a42146c44ea966589f1')}
_FORMATS = {"pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def enabled(year=YEAR):
    return (type(year) is int and year == YEAR and os.getenv(FLAG) == "1"
            and re.fullmatch(r"[0-9a-f]{64}", os.getenv(KEY, "")) is not None)


@lru_cache(maxsize=2)
def _read(fmt):
    size, encrypted_sha, plain_sha = _PINS[fmt]
    path = Path(__file__).with_name(f"rpt_ppki_bm_y2_{fmt}.b64")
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
        "year": YEAR, "status": "AGIHAN TEMA 1–6",
        "pdf_ready": True, "docx_ready": True, "download_enabled": bool(paid),
        "docx_download_enabled": bool(paid), "word_paid_only": True,
        "docx_url": f"/api/rpt/2027/all/{CODE}/{YEAR}.docx",
        "is_draft": False,
        "note": "98 PdP bagi enam tema. Guru melaras tarikh mengikut jadual kelas.",
    }]}
