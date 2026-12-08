"""Read verified PPKI annual plans via the existing fixed RPT access gate."""
from base64 import b64decode
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from web.ppki_release_env import release_setting

_FORMATS = {"pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
_META = json.loads(Path(__file__).with_name("rpt_ppki_reviewed_metadata.json").read_bytes())


def _key(code, year):
    return "CIKGULAJU_RPT_PPKI_" + code.upper() + f"_T{year}_KEY"


def _by_year(code):
    rows = _META[code]
    return {row["year"]: row for row in (rows if isinstance(rows, list) else [rows])}


@lru_cache(maxsize=48)
def _read(code, year, fmt, key, *, bbm=False):
    spec = _by_year(code)[year]
    size, encrypted_sha, plain_sha = spec["bbm_pins" if bbm else "pins"][fmt]
    stem = spec.get("stem", f"rpt_ppki_{code}")
    if not re.fullmatch(r"rpt_ppki_[a-z0-9_]{3,120}", stem):
        raise ValueError("Invalid RPT asset identity")
    path = Path(__file__).with_name(f"{stem}_{'bbm_' if bbm else ''}{fmt}.b64")
    with path.open("rb") as asset:
        raw = asset.read(950001)
    if len(raw) > 950000:
        raise ValueError("RPT private asset too large")
    enc = b64decode(b"".join(raw.split()), validate=True)
    if len(enc) != size or sha256(enc).hexdigest() != encrypted_sha:
        raise ValueError("Wrong encrypted RPT")
    # A cold Render instance may be busy with converter startup. Retry only
    # the observed transient timeout; wrong keys or integrity failures still fail closed.
    for attempt in range(2):
        try:
            output = subprocess.run(
                ["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
                 "-md", "sha256", "-pass", "env:PPKI_RPT_KEY"],
                input=enc, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=12, check=True, env={"PPKI_RPT_KEY": key, "PATH": os.defpath},
            ).stdout
            break
        except subprocess.TimeoutExpired:
            if attempt:
                raise
    magic = b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"
    if sha256(output).hexdigest() != plain_sha or not output.startswith(magic):
        raise ValueError("Wrong RPT content")
    return output, plain_sha


class Bank:
    def __init__(self, code, meta):
        self.CODE = code
        self.rows = _by_year(code)
        self.YEAR = min(self.rows)
        self.LABEL = self.rows[self.YEAR]["label"]

    def enabled(self, year=None):
        if year is None:
            return any(self.enabled(candidate) for candidate in self.rows)
        spec = self.rows.get(year) if type(year) is int else None
        return (bool(spec) and release_setting(spec["flag"]) == "1" and
                all(release_setting(flag) == "1" for flag in spec.get("required_flags", ())) and
                re.fullmatch(r"[0-9a-f]{64}", release_setting(_key(self.CODE, year), "")) is not None)

    def bbm_available(self, year, lesson):
        spec = self.rows.get(year, {})
        tokens = spec.get("bbm_lessons", [])
        return self.enabled(year) and bool(spec.get("bbm_pins")) and (not tokens or lesson in tokens)

    def document(self, year, fmt):
        if not self.enabled(year) or fmt not in _FORMATS:
            raise ValueError("RPT not available")
        data, digest = _read(self.CODE, year, fmt, release_setting(_key(self.CODE, year), ""))
        name = f"CIKGULAJU_RPT_{self.CODE.upper()}_TAHUN_{year}_2027.{fmt}"
        return data, digest, _FORMATS[fmt], name

    def bbm_document(self, year, fmt, lesson=None):
        if not self.bbm_available(year, lesson) or fmt not in _FORMATS:
            raise ValueError("BBM not available")
        data, digest = _read(self.CODE, year, fmt, release_setting(_key(self.CODE, year), ""), bbm=True)
        name = f"BBM_GURU_{self.CODE.upper()}_TAHUN_{year}.{fmt}"
        return data, digest, _FORMATS[fmt], name

    def catalog_entry(self, paid):
        items = []
        for year, meta in sorted(self.rows.items()):
            if not self.enabled(year):
                continue
            items.append({
                "year": year, "status": "AGIHAN CADANGAN IKUT KURIKULUM",
                "pdf_ready": True, "docx_ready": True, "download_enabled": bool(paid),
                "docx_download_enabled": bool(paid), "word_paid_only": True,
                "docx_url": f"/api/rpt/2027/all/{self.CODE}/{year}.docx", "is_draft": False,
                "note": (f"{meta['count']} PdP dalam {meta['units']} unit. Tarikh ditentukan guru mengikut jadual sekolah."
                         + (" " + meta["note"] if meta.get("note") else "")),
            })
        return {"code": self.CODE, "label": self.LABEL, "years": items}


REVIEWED_RPT_BANKS = {code: Bank(code, meta) for code, meta in _META.items()}
