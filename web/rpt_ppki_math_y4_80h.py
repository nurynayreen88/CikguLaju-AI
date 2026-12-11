"""Published SHA-pinned private Word/PDF pair for the 80-hour 2027 RPT."""
import hashlib
import os
from urllib.request import Request, build_opener
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings

CODE = "matematik_ppki"
YEAR = 4
FLAG = "CIKGULAJU_RPT_PPKI_MATH_Y4_80H"
BUCKET = "cikgulaju-materials"
PREFIX = "rpt-ppki/matematik-tahun-4-2027-80h"
NAME = "RPT-Matematik-PPKI-Tahun-4-2027"
PINS = {
    "pdf": (256612, "171639d456c82a93779d636ffb5cf3c37acc373b01c14f3981aead9faf69c6a3", "application/pdf"),
    "docx": (45462, "e83f9633a3771bcf25a5d5d332c997ac64152a537e8fdd273421d5f80b89aef7",
             "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
}


def enabled(year=YEAR):
    return type(year) is int and year == YEAR and os.environ.get(FLAG, "1") == "1"


def document(year, fmt, *, config=None, opener=None):
    if not enabled(year) or fmt not in PINS:
        raise ValueError("RPT not available")
    size, digest, mime = PINS[fmt]
    name = f"{NAME}.{fmt}"
    if config is None:
        from web_v1_telegram_auth_routes import _config
        config = _config()
    base, key = _server_settings(config)
    headers = {"apikey": key, "Accept": mime, "Cache-Control": "no-store"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    request = Request(f"{base}/storage/v1/object/authenticated/{BUCKET}/{PREFIX}/{name}",
                      method="GET", headers=headers)
    with (opener or build_opener(NoRedirects()).open)(request, timeout=12) as response:
        if response.status != 200:
            raise ValueError("RPT storage unavailable")
        data = response.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("RPT version did not match")
    return data, digest, mime, name


def catalog_year(paid):
    return {"year": YEAR, "status": "TERSEDIA", "pdf_ready": True, "docx_ready": True,
            "download_enabled": True, "docx_download_enabled": bool(paid),
            "word_paid_only": True, "is_draft": False,
            "docx_url": f"/api/rpt/2027/all/{CODE}/{YEAR}.docx",
            "note": "KSSR Pendidikan Khas (Masalah Pembelajaran). 12 unit, 80 jam, Kumpulan A dan B dalam satu dokumen."}
