"""Exact KSSR SK Mathematics 2027 replacement, limited to Years 4–6."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import ZipFile

from web.kp2027_pj_private_web import _settings, _headers, NoRedirects

PINS = {
    4: {"pdf": ("e50be69155b79e372631b140909d4368aad13e29c0935c9fb1b4b24aa2b91eec", 625370), "docx": ("b9988223220181acb8c046b05979234664510ddc4f96ae9ddc5ea01d319d99ec", 90538)},
    5: {"pdf": ("6cedb1c4cb0b888b4968c98fc15ff71ae9efe6ebf00f878d1a900bc2da8d715f", 627498), "docx": ("054b8cfa900bd62a64ae66be67f91350dda34b0b57bb65b4bd946d589adf21fe", 91230)},
    6: {"pdf": ("ea5e3d6ee2d726120ce72da3ce540343c0965612b5d463af659262391501ad32", 619379), "docx": ("b034536dea46b3a3167bddf678c662650f5db70522623f7ca8762532210809a3", 90731)}
}
BASELINE = {
    4: "57f3e88155422c3f34327145beaae8067b114fb01cf65f2b231d17f378b05de3",
    5: "c740fb70bfa711b8ebdd54dbaf6b13aeb9c66018bf9dda1b7b3d1153ddaf4909",
    6: "1eda26ae8a13fda98535ce95e62e0f94ebfe7924106127df3581c21a55720847",
}
PAGES = {4: 25, 5: 26, 6: 28}
TABLE = "kssr_math_rpt_2027_release"
MIME = {"pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
CHUNK = 72000


def _read_pair(year, config, opener=None):
    pins = PINS[year]
    base, key = _settings(config)
    request = Request(base + "/rest/v1/" + TABLE + "?" + urlencode({
        "year": f"eq.{year}", "release_state": "eq.approved",
        "select": "format,ordinal,payload_b64", "order": "format.asc,ordinal.asc", "limit": "64",
    }), headers=_headers(key))
    cap = 4096 + sum(4 * ((n + 2) // 3) for _, n in pins.values())
    with (opener or build_opener(NoRedirects()).open)(request, timeout=8) as res:
        raw = res.read(cap + 1)
        if res.status != 200 or len(raw) > cap:
            raise ValueError("Unexpected approved RPT response")
    rows = json.loads(raw)
    grouped = {"docx": {}, "pdf": {}}
    for row in rows:
        fmt, index = row["format"], row["ordinal"]
        count = (pins[fmt][1] + CHUNK - 1) // CHUNK
        if type(index) is not int or not 0 <= index < count or index in grouped[fmt]:
            raise ValueError("Unexpected approved RPT part")
        piece = b64decode(row["payload_b64"], validate=True)
        if len(piece) != min(CHUNK, pins[fmt][1] - index * CHUNK):
            raise ValueError("Invalid approved RPT part size")
        grouped[fmt][index] = piece
    pair = {}
    for fmt, (pin, size) in pins.items():
        parts = grouped[fmt]
        data = b"".join(parts[i] for i in range((size + CHUNK - 1) // CHUNK))
        if len(data) != size or sha256(data).hexdigest() != pin or not data.startswith(
            b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"
        ):
            raise ValueError("Unexpected approved document")
        pair[fmt] = data
    return pair


def _cover_output(pair, year, fmt, identity):
    import fitz
    from docx import Document
    from docx.oxml.ns import qn
    from web.rpt_sk_approved_cover_20261208 import _front

    with fitz.open(stream=pair["pdf"], filetype="pdf") as source, fitz.open() as dest:
        if len(source) != PAGES[year] or source.embfile_count():
            raise ValueError("Unexpected RPT PDF")
        tags = _front(dest, f"matematik:{year}", identity)
        if fmt == "pdf":
            dest.insert_pdf(source, from_page=1)
            return dest.tobytes(garbage=4, deflate=True), tags
        image = dest[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).tobytes("png")
    doc = Document(BytesIO(pair["docx"]))
    anchors = doc.paragraphs[0]._p.xpath(".//wp:anchor")
    if len(anchors) != 1 or len(doc._element.xpath(".//a:blip")) != 1:
        raise ValueError("Unexpected RPT Word cover")
    node, = anchors[0].xpath(".//a:blip")
    part = doc.part.related_parts[node.get(qn("r:embed"))]
    member = str(part.partname).lstrip("/")
    if part.content_type != "image/png":
        raise ValueError("Unexpected RPT cover image type")
    out = BytesIO()
    with ZipFile(BytesIO(pair["docx"])) as src, ZipFile(out, "w") as dst:
        for info in src.infolist():
            dst.writestr(info, image if info.filename == member else src.read(info))
    return out.getvalue(), tags


def download_if_approved(subject, year, fmt, account, paid, root):
    """Return None on any availability or integrity failure, preserving the old response."""
    if subject != "matematik" or year not in PINS or fmt not in MIME:
        return None
    if fmt == "docx" and not paid:
        return None  # Existing paid guard handles the response.
    try:
        from pathlib import Path
        from flask import send_file
        from rpt_2027.matematik.sk_documents import document_path
        from web_v1_telegram_auth_routes import _config
        from web.rpt_school_cover import school_identity
        from web.kp2027_year1_rpt_personalize import _identity_fields

        original = document_path(year, root=Path(root) / "matematik")
        if original is None or sha256(original.read_bytes()).hexdigest() != BASELINE[year]:
            return None
        cfg = _config()
        if not isinstance(cfg, dict) or cfg.get("account_backend") != "supabase":
            return None
        pair = _read_pair(year, cfg)
        identity = {}
        if paid:
            identity = school_identity(cfg, account["telegram_user_id"], allow_teacher_only=True) or {}
        school, teacher, _, logo = _identity_fields(identity)
        tags = (False, False, False)
        output = pair[fmt]
        if school or teacher or logo:
            output, tags = _cover_output(pair, year, fmt, identity)
        response = send_file(BytesIO(output), mimetype=MIME[fmt], as_attachment=True,
                             conditional=False, download_name=f"CIKGULAJU_RPT_MATEMATIK_SK_TAHUN_{year}_2027.{fmt}")
        response.headers.update({
            "Cache-Control": "private, no-store",
            "X-RPT-Source-SHA256": sha256(output).hexdigest(),
            "X-RPT-Original-Source-SHA256": BASELINE[year],
            "X-RPT-Academic-Status": "TERSEDIA",
            "X-RPT-Layout-Release": "kssr-math-2027-weekly",
            "X-RPT-Personalization-Allowed": "1" if paid else "0",
            "X-RPT-Personalization-Applied": "1" if any(tags) else "0",
            "X-RPT-Has-School": "1" if tags[0] else "0",
            "X-RPT-Has-Teacher": "1" if tags[1] else "0",
            "X-RPT-Has-Logo": "1" if tags[2] else "0",
        })
        if fmt == "docx":
            response.headers["X-RPT-Word-Access"] = "paid-founder-only"
        return response
    except Exception:
        return None

