"""Approved RBT-style cover for two checksum-locked Mathematics DPK PDFs."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import logging
import os


from rpt_2027.matematik.sk_documents import DPK_DIGESTS

FLAG = "CIKGULAJU_RPT_DPK_APPROVED_COVER"
_ASSET = Path(__file__).resolve().parents[1] / "rpt_2027" / "dpk_covers" / "rbt-2027.pdf"
_ASSET_SHA = "49661fe7e47ddad7eef1a96847faa05ccd40f40f96d8258b75491eff8cd161df"
_LOG = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _covers():
    raw = _ASSET.read_bytes()
    if sha256(raw).hexdigest() != _ASSET_SHA:
        raise ValueError("Unexpected approved DPK cover asset")
    return raw


def _render(raw, year, fields):
    import fitz
    from web.rpt_approved_cover_20261201 import _fill

    school, teacher, _, logo = fields
    with fitz.open(stream=raw, filetype="pdf") as src,          fitz.open(stream=_covers(), filetype="pdf") as covers, fitz.open() as out:
        if len(src) != 15 or len(covers) != 2 or src.get_toc() or src.embfile_count():
            raise ValueError("Unexpected approved DPK source or cover length")
        out.insert_pdf(covers, from_page=year-2, to_page=year-2)
        p = out[0]
        t = " ".join(p.get_text().split())
        if (not f"MATEMATIK SK (DPK EDISI 3) TAHUN {year}" in t
                or abs(p.rect.width-841.89)>1 or abs(p.rect.height-595.28)>1):
            raise ValueError("DPK cover selection mismatch")
        if logo:
            p.insert_image(fitz.Rect(p.rect.width/2-32,75,p.rect.width/2+32,143),
                           stream=logo,keep_proportion=True)
        _fill(p, (65,149,p.rect.width-65,181), school, 20, "center")
        _fill(p, (348,406,607,433), teacher, 12, "left")
        out.insert_pdf(src, from_page=1)
        out.set_metadata(src.metadata)
        if len(out) != len(src):
            raise ValueError("DPK cover replacement changed page count")
        return out.tobytes(garbage=4, deflate=True)


def approved_pdf(raw, year, account, paid):
    """Return matching cover and flags, or None to retain the existing route."""
    if os.environ.get(FLAG) != "1" or DPK_DIGESTS.get(year) != sha256(raw).hexdigest():
        return None
    try:
        fields = ("", "", "", None)
        if paid:
            # Resolve only the signed-in teacher's identity and only if already paid.
            from web_v1_telegram_auth_routes import _config
            from web.rpt_school_cover import school_identity
            from web.kp2027_year1_rpt_personalize import _identity_fields

            config = _config()
            if not config or config.get("account_backend") != "supabase":
                return None
            fields = _identity_fields(school_identity(config, account["telegram_user_id"],
                                                      allow_teacher_only=True) or {})
        school, teacher, _, logo = fields
        return _render(raw, year, fields), (bool(school), bool(teacher), bool(logo))
    except Exception:
        # An unavailable profile or unrecognized PDF must not break the old path.
        # Do not log private profile values or storage errors with request details.
        _LOG.warning("DPK approved cover unavailable; using existing download")
        return None
