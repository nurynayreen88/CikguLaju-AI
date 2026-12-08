"""Exact 57-PdP English PPKI RPT. Serve only through the existing paid RPT gate."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess

CODE = "bahasa_inggeris_ppki"
LABEL = "Bahasa Inggeris (PPKI)"
YEAR = 2
FLAG = "CIKGULAJU_RPT_PPKI_EN_Y2_57"
KEY = "CIKGULAJU_RPT_PPKI_EN_Y2_57_KEY"
NAME = "CIKGULAJU_RPT_BAHASA_INGGERIS_PPKI_TAHUN_2_2027"
_PINS = {'pdf': (353008, 'ad72bfc94de5b13530066d471fe079f33a0ceda76feee4657e3418a9ecf04f95', '937b0545e4c523ef7cf609e3a9a8790f5f951a00bd826c643736b07b9452d7a0'), 'docx': (81568, 'af97735778af0d0824b1c6039e6c0fd1d6967bc7a1ab0e6a8319d247814c3aa0', '720fafc98429cbcf235ab1b2b71df86eba950a7c02400da1bbb0ba3d7872d9d5')}
_FORMATS = {"pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def enabled(year=YEAR):
    return (type(year) is int and year == YEAR and os.getenv(FLAG) == "1"
            and re.fullmatch(r"[0-9a-f]{64}", os.getenv(KEY, "")) is not None)


@lru_cache(maxsize=2)
def _read(fmt):
    size, encrypted_sha, plain_sha = _PINS[fmt]
    path = Path(__file__).with_name(f"rpt_ppki_en_y2_{fmt}.b64")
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
        "year": YEAR, "status": "AGIHAN UNIT 1–12",
        "pdf_ready": True, "docx_ready": True, "download_enabled": bool(paid),
        "docx_download_enabled": bool(paid), "word_paid_only": True,
        "docx_url": f"/api/rpt/2027/all/{CODE}/{YEAR}.docx",
        "is_draft": False,
        "note": "57 PdP bagi 12 unit. Guru melaras tarikh mengikut jadual kelas.",
    }]}
