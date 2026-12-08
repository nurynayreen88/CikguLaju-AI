"""Read verified PPKI annual plans via the existing fixed RPT access gate."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

_FORMATS = {"pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
_META = json.loads(Path(__file__).with_name("rpt_ppki_reviewed_metadata.json").read_bytes())


def _key(code, year):
    return "CIKGULAJU_RPT_PPKI_" + code.upper() + f"_T{year}_KEY"


@lru_cache(maxsize=24)
def _read(code, year, fmt, key, *, bbm=False):
    size, encrypted_sha, plain_sha = _META[code]["bbm_pins" if bbm else "pins"][fmt]
    path = Path(__file__).with_name(f"rpt_ppki_{code}_{'bbm_' if bbm else ''}{fmt}.b64")
    with path.open("rb") as asset:
        raw = asset.read(950001)
    if len(raw) > 950000:
        raise ValueError("RPT private asset too large")
    enc = b64decode(b"".join(raw.split()), validate=True)
    if len(enc) != size or sha256(enc).hexdigest() != encrypted_sha:
        raise ValueError("Wrong encrypted RPT")
    output = subprocess.run(
        ["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
         "-md", "sha256", "-pass", "env:PPKI_RPT_KEY"],
        input=enc, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=12, check=True, env={"PPKI_RPT_KEY": key, "PATH": os.defpath},
    ).stdout
    magic = b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"
    if sha256(output).hexdigest() != plain_sha or not output.startswith(magic):
        raise ValueError("Wrong RPT content")
    return output, plain_sha


class Bank:
    def __init__(self, code, meta):
        self.CODE = code
        self.LABEL = meta["label"]
        self.YEAR = meta["year"]
        self.meta = meta

    def enabled(self, year=None):
        return ((year is None or (type(year) is int and year == self.YEAR)) and
                os.getenv(self.meta["flag"]) == "1" and
                re.fullmatch(r"[0-9a-f]{64}", os.getenv(_key(self.CODE, self.YEAR), "")) is not None)

    def document(self, year, fmt):
        if not self.enabled(year) or fmt not in _FORMATS:
            raise ValueError("RPT not available")
        data, digest = _read(self.CODE, year, fmt, os.environ[_key(self.CODE, year)])
        name = f"CIKGULAJU_RPT_{self.CODE.upper()}_TAHUN_{year}_2027.{fmt}"
        return data, digest, _FORMATS[fmt], name

    def bbm_document(self, year, fmt):
        if not self.enabled(year) or fmt not in _FORMATS or not self.meta.get("bbm_pins"):
            raise ValueError("BBM not available")
        data, digest = _read(self.CODE, year, fmt, os.environ[_key(self.CODE, year)], bbm=True)
        name = f"BBM_GURU_{self.CODE.upper()}_TAHUN_{year}.{fmt}"
        return data, digest, _FORMATS[fmt], name

    def catalog_entry(self, paid):
        return {"code": self.CODE, "label": self.LABEL, "years": [{
            "year": self.YEAR, "status": "AGIHAN CADANGAN IKUT KURIKULUM",
            "pdf_ready": True, "docx_ready": True, "download_enabled": bool(paid),
            "docx_download_enabled": bool(paid), "word_paid_only": True,
            "docx_url": f"/api/rpt/2027/all/{self.CODE}/{self.YEAR}.docx",
            "is_draft": False,
            "note": f"{self.meta['count']} PdP dalam {self.meta['units']} unit. Tarikh ditentukan guru mengikut jadual sekolah.",
        }]}


REVIEWED_RPT_BANKS = {code: Bank(code, meta) for code, meta in _META.items()}
