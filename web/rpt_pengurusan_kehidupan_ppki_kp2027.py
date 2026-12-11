"""Pinned Pendidikan Khas KP2027 Year 1 Pengurusan Kehidupan RPT."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import os
from urllib.request import Request, build_opener

from flask import jsonify, send_file
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings
from web_v1_telegram_auth_routes import _config

CODE = "pengurusan_kehidupan_kp2027_ppki"
PREFIX = "/api/rpt/2027/pendidikan-khas/kp2027/tahun-1/pengurusan-kehidupan"
LABEL = "Pengurusan Kehidupan (KP2027)"
NOTE = "Cadangan pelaksanaan: 45 Standard Pembelajaran, satu RPT untuk Kumpulan A dan B. Padanan dengan edisi akhir Dokumen Kurikulum BPK belum disahkan berasingan."
STEM = "RPT-Pengurusan-Kehidupan-Pendidikan-Khas-Tahun-1-KP2027-v2"
PINS = {
    "pdf": (307970, "0e98a443110e0bb7a7b70291ef990e7e39628b99ce485304c8842e486865206c", "application/pdf"),
    "docx": (46468, "d94eda98fe5fd392f3ebf1f5055ee9e9288c096564cd903a4168671ee48a2bc1", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
}


def enabled():
    return os.getenv("CIKGULAJU_RPT_PK_PPKI_KP2027_READY", "1") == "1"


def catalog_entry(paid):
    return {"code": CODE, "label": LABEL, "years": [{
        "year": 1, "year_label": "Tahun 1 (KP2027)", "pdf_ready": True,
        "download_enabled": True, "docx_ready": bool(paid),
        "docx_download_enabled": bool(paid), "word_paid_only": True,
        "is_draft": True, "status": "CADANGAN PELAKSANAAN", "note": NOTE,
    }]}


@lru_cache(maxsize=2)
def exact_document(fmt):
    size, digest, mime = PINS[fmt]
    base, key = _server_settings(_config())
    headers = {"apikey": key, "Accept": mime, "Cache-Control": "no-store"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    url = f"{base}/storage/v1/object/authenticated/cikgulaju-materials/{STEM}.{fmt}"
    with build_opener(NoRedirects()).open(Request(url, headers=headers), timeout=12) as response:
        if response.status != 200:
            raise ValueError("Private RPT storage unavailable")
        payload = response.read(size + 1)
    if len(payload) != size or sha256(payload).hexdigest() != digest:
        raise ValueError("Unexpected RPT bytes")
    return payload, digest, mime


def install(bp, account_lookup, paid_access):
    @bp.get(PREFIX + "/rpt.<fmt>")
    def pengurusan_ppki_kp2027_rpt(fmt):
        if not enabled() or fmt not in PINS:
            return jsonify(error="Pilihan RPT tidak tersedia."), 404
        account, denied = account_lookup()
        if denied is not None:
            return denied
        if fmt == "docx" and not paid_access(account):
            return jsonify(error="RPT Word untuk pengguna berbayar dan Rakan Pembangun aktif."), 403
        try:
            payload, digest, mime = exact_document(fmt)
        except Exception:
            return jsonify(error="RPT belum tersedia. Sila cuba sebentar lagi."), 503
        response = send_file(BytesIO(payload), mimetype=mime, as_attachment=True,
                             download_name=f"{STEM}.{fmt}", conditional=False)
        response.headers["X-RPT-Source-SHA256"] = digest
        response.headers["X-RPT-Personalization-Allowed"] = "0"
        return response
