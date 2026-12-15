"""Checksum-pinned 2027 Mathematics DPK layout; no public asset URLs."""
import logging
import os
import json
from hashlib import sha256
from io import BytesIO
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import ZipFile

from flask import send_file
from rpt_2027.matematik import sk_documents
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings

FLAG = "CIKGULAJU_RPT_DPK_WEEKLY_20261210"
TABLE = "rpt_math_dpk_layout_20261210"
CODE = "matematik_dpk"
PINS = {
    2: {
        "docx": ("1fdecb8eb025cf27e179bf256b5956f6cd9d2a568245e62a36a5fafc8b3b47cc", 91859),
        "pdf": ("5d9b091cf30d023e486a3c3dc14a4fdd5b4951267c69604fc59c6317e5e9df3f", 561368),
    },
    3: {
        "docx": ("c03fc4195d22410dbb1a893ff2d76511b62c27668f58fbd21525464acff801d4", 92264),
        "pdf": ("c388b926a1cc0697fbab71b4f56c515bc851d089af5f0dc9fab84bd8eb73e6c1", 564094),
    },
}
PAGES = {2: 21, 3: 20}
CHUNK = 61440
MIME = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf"}
_LOG = logging.getLogger(__name__)


def enabled(year):
    return type(year) is int and year in PINS and os.environ.get(FLAG, "1") == "1"


def _fetch(year, fmt, config, *, opener=None):
    digest, size = PINS[year][fmt]
    count = (size + CHUNK - 1) // CHUNK
    base, key = _server_settings(config)
    headers = {"apikey": key, "Accept": "application/json", "Cache-Control": "no-store"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    params = urlencode({"school_year": f"eq.{year}", "format": f"eq.{fmt}",
                        "select": "ordinal,content", "order": "ordinal.asc", "limit": count + 1})
    req = Request(f"{base}/rest/v1/{TABLE}?{params}", headers=headers, method="GET")
    max_bytes = 2 * size + 4096  # PostgREST uses PostgreSQL's bytea hex form.
    with (opener or build_opener(NoRedirects()).open)(req, timeout=5) as res:
        if res.status != 200:
            raise ValueError("Private RPT read unavailable")
        raw = res.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError("Unexpected response length")
    rows = json.loads(raw)
    if type(rows) is not list or len(rows) != count:
        raise ValueError("Unexpected count of RPT parts")
    parts = []
    for index, row in enumerate(rows):
        piece = row["content"]
        expected = min(CHUNK, size - CHUNK * index)
        if (type(row["ordinal"]) is not int or row["ordinal"] != index
                or not isinstance(piece, str) or not piece.startswith(r"\x")
                or len(piece) != 2 * expected + 2):
            raise ValueError("Unexpected RPT part")
        data = bytes.fromhex(piece[2:])
        if len(data) != expected:
            raise ValueError("Unexpected RPT part length")
        parts.append(data)
    blob = b"".join(parts)
    if sha256(blob).hexdigest() != digest or not blob.startswith(b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"):
        raise ValueError("Private RPT source doesn't match reviewed release")
    return blob


def _word_cover(raw, personalized_pdf):
    import fitz
    from docx import Document
    from docx.oxml.ns import qn

    with fitz.open(stream=personalized_pdf, filetype="pdf") as pdf:
        image = pdf[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).tobytes("png")
    doc = Document(BytesIO(raw))
    anchors = doc.paragraphs[0]._p.xpath(".//wp:anchor")
    images = doc._element.xpath(".//a:blip")
    if len(anchors) != 1 or len(images) != 1 or anchors[0].xpath(".//a:blip") != images:
        raise ValueError("Unexpected editable RPT cover")
    part = doc.part.related_parts[images[0].get(qn("r:embed"))]
    if part.content_type != "image/png":
        raise ValueError("Unexpected editable RPT cover type")
    member = str(part.partname).lstrip("/")
    out = BytesIO()
    with ZipFile(BytesIO(raw)) as src, ZipFile(out, "w") as dst:
        for item in src.infolist():
            dst.writestr(item, image if item.filename == member else src.read(item))
    return out.getvalue()


def download_if_approved(year, fmt, account, paid, root):
    """Keep PDF baseline usable and ensure Word is never read for free users."""
    if not enabled(year) or fmt not in MIME or (fmt == "docx" and not paid):
        return None
    try:
        from pathlib import Path
        from web_v1_telegram_auth_routes import _config
        baseline = sk_documents.document_path(year, root=Path(root) / "matematik", dpk=True)
        if baseline is None:
            return None
        config = _config()
        reviewed = _fetch(year, fmt, config)
    except Exception:
        # Do not expose configuration, service keys, source bytes or profile data.
        _LOG.warning("Approved weekly DPK RPT unavailable")
        return None
    output = reviewed
    school = teacher = logo = None
    if paid:
        # Identity lookup never accepts caller-supplied profile or document IDs.
        try:
            from web.kp2027_year1_rpt_personalize import _identity_fields
            from web.rpt_dpk_cover_20261208 import _render
            from web.rpt_school_cover import school_identity
            fields = _identity_fields(school_identity(config, account["telegram_user_id"], allow_teacher_only=True) or {})
            if fields[0] or fields[1] or fields[3]:
                raw_pdf = reviewed if fmt == "pdf" else _fetch(year, "pdf", config)
                pdf = _render(raw_pdf, year, fields, expected_pages=PAGES[year])
                output = pdf if fmt == "pdf" else _word_cover(reviewed, pdf)
                school, teacher, _, logo = fields
        except Exception:
            _LOG.warning("Optional weekly DPK cover details unavailable")
    name = sk_documents.DPK_FILE_TEMPLATE % year
    if fmt == "docx":
        name = name[:-4] + ".docx"
    response = send_file(BytesIO(output), as_attachment=True, mimetype=MIME[fmt], download_name=name, conditional=False)
    response.headers.update({
        "X-RPT-Source-SHA256": sha256(output).hexdigest(),
        "X-RPT-Original-Source-SHA256": sk_documents.DPK_DIGESTS[year],
        "X-RPT-Academic-Status": "TERSEDIA",
        "X-RPT-Layout-Release": "kssr-math-dpk-2027-weekly",
        "X-RPT-Personalization-Allowed": "1" if paid else "0",
        "X-RPT-Personalization-Mode": "server-unified-v1",
        "X-RPT-Personalization-Applied": "1" if school or teacher or logo else "0",
        "X-RPT-Has-School": "1" if school else "0",
        "X-RPT-Has-Teacher": "1" if teacher else "0",
        "X-RPT-Has-Logo": "1" if logo else "0",
    })
    if fmt == "docx":
        response.headers["X-RPT-Word-Access"] = "paid-founder-only"
    return response
