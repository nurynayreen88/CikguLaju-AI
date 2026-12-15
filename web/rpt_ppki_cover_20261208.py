"""Opt-in RBT-style front page for the existing PPKI Web PDF downloads."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import logging
import os
from pathlib import Path

import fitz

_FLAG = "CIKGULAJU_RPT_PPKI_APPROVED_COVER"
_ASSET = Path(__file__).resolve().parents[1] / "rpt_2027" / "ppki_covers" / "rbt-2027.pdf"
_ASSET_SHA256 = "0ac04d4d4a005651b723a829e064c5e2675128fc76c571de0a99003171452927"
_SUBJECT_LABELS = ("PENGURUSAN KEHIDUPAN", "KEMAHIRAN MANIPULATIF")
_LOG = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _assets():
    blob = _ASSET.read_bytes()
    if sha256(blob).hexdigest() != _ASSET_SHA256:
        raise ValueError("Unexpected PPKI cover asset")
    return blob


def _layout(page):
    return (not page.rotation and abs(page.rect.width - 841.89) <= 1
            and abs(page.rect.height - 595.28) <= 1)


def _prepend(raw, year, manipulative):
    if type(year) is not int or not 2 <= year <= 6 or type(manipulative) is not bool:
        return None
    if not raw.startswith(b"%PDF-") or len(raw) > 10_000_000:
        return None
    idx = (year - 2) * 2 + int(manipulative)
    with fitz.open(stream=raw, filetype="pdf") as src:
        # Do not reshape unknown documents, PDFs with interactive features, or an
        # input already containing a cover. The original download is the fallback.
        if (src.is_encrypted or src.is_repaired or not 1 <= len(src) <= 25
                or src.get_toc() or src.embfile_count()):
            return None
        head = " ".join(src[0].get_text().split())
        if not head.startswith("RPT 2027 · Agihan PdP Unit ") or f"Pengurusan Kehidupan Tahun {year} ·" not in head:
            return None
        if any(not _layout(p) or p.first_widget or p.first_annot or p.first_link for p in src):
            return None
        with fitz.open(stream=_assets(), filetype="pdf") as covers, fitz.open() as result:
            if len(covers) != 10:
                raise ValueError("Incomplete PPKI cover bundle")
            page = covers[idx]
            text = " ".join(page.get_text().split())
            if (not _layout(page) or f"{_SUBJECT_LABELS[int(manipulative)]} (PPKI) TAHUN {year}" not in text
                    or "RANCANGAN PENGAJARAN TAHUNAN" not in text):
                raise ValueError("PPKI cover selection mismatch")
            result.insert_pdf(covers, from_page=idx, to_page=idx)
            result.insert_pdf(src)
            result.set_metadata(src.metadata)
            if len(result) != len(src) + 1:
                raise ValueError("PPKI PDF body page count changed")
            return result.tobytes(garbage=4, deflate=True)


def apply_approved_cover(document, year, *, manipulative=False):
    """Return the original stream unless the opt-in transformation succeeds."""
    if os.environ.get(_FLAG) != "1":
        return document
    try:
        revised = _prepend(document.getvalue(), year, manipulative)
        return BytesIO(revised) if revised is not None else document
    except (OSError, ValueError, RuntimeError):
        _LOG.warning("Could not add approved PPKI RPT cover; using original download", exc_info=True)
        return document
