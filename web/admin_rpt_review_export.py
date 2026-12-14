"""Read-only, authenticated admin review of the exact Dec 1 Word-master batch."""
import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED

from flask import Blueprint, current_app, jsonify, request, send_file
from web.admin_usage_web import allowed_admin_ids
from web.english_rpt_2027_http import _has_paid_access
from web.rpt_kssr_unified_private_candidate import fetch_entry, valid_sha, ReleaseUnavailable
from web_v1_sessions import verify_session_ticket
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup

bp = Blueprint("admin_rpt_review_export", __name__)
ROOT = Path(__file__).resolve().parents[1] / "rpt_2027" / "kssr_unified_private_2027"
SUBJECTS = {
    "pendidikan_moral": ("20", range(2, 7), "20"),
    "bahasa_melayu": ("bahasa_melayu", range(2, 7), "20"),
    "matematik": ("matematik", range(2, 4), "20"),
    "sains": ("sains", range(2, 5), "20"),
    "pjpk": ("pjpk", range(2, 7), "20"),
    "muzik": ("muzik", range(2, 7), "16"),
    "psv": ("psv", range(2, 7), "16"),
    "rbt": ("rbt", range(4, 7), "16"),
    "sejarah": ("sejarah", range(4, 7), "16"),
}
MAX_BYTES = 25 * 1024 * 1024

@bp.after_request
def private_headers(response):
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Vary"] = "Cookie"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response

def entries(subjects, root=ROOT):
    result = []
    total = 0
    for subject in subjects:
        file_id, years, batch = SUBJECTS[subject]
        path = root / ("word_master_" + file_id + ".json")
        if path.is_symlink() or path.stat().st_size > 512000:
            raise ReleaseUnavailable("Manifest invalid")
        m = json.loads(path.read_bytes())
        expected = {f"{subject}:{year}" for year in years}
        if (m["status"] != "RELEASE_VERIFIED" or m["year"] != 2027
                or m["groups"] != ["A", "B"] or set(m["files"]) != expected):
            raise ReleaseUnavailable("Manifest scope mismatch")
        for year in years:
            e = m["files"][f"{subject}:{year}"]
            if (e["pdf_derivation"] != "direct-word-render"
                    or e["master_docx_sha256"] != e["docx"]["sha256"]):
                raise ReleaseUnavailable("Word master mismatch")
            for fmt in ("docx", "pdf"):
                f = e[fmt]
                if (f["path"] != f"word-master-{batch}-20261201/{subject}/tahun_{year}.{fmt}"
                        or not valid_sha(f["sha256"])
                        or type(f["bytes"]) is not int or not 8000 <= f["bytes"] <= MAX_BYTES):
                    raise ReleaseUnavailable("Object metadata mismatch")
                total += f["bytes"]
                result.append((f"{subject}/tahun_{year}.{fmt}", e, fmt))
    if not result or total > MAX_BYTES:
        raise ReleaseUnavailable("Review package too large")
    return result

def archive(items, account, conf):
    def fetch(item):
        name, e, fmt = item
        blob, _ = fetch_entry(e, fmt, account, conf)
        return name, blob
    out = BytesIO()
    with ThreadPoolExecutor(max_workers=6) as pool:
        with ZipFile(out, "w", compression=ZIP_STORED) as z:
            for name, blob in pool.map(fetch, items):
                z.writestr(name, blob)
    out.seek(0)
    return out

@bp.get("/api/web/admin/rpt-review/word-master-20261202.zip")
def export_review():
    conf = _config()
    if conf is None:
        return jsonify(error="Sambungan akaun belum tersedia"), 503
    uid = verify_session_ticket(request.cookies.get(COOKIE), conf["CIKGULAJU_WEB_SESSION_SECRET"])
    if type(uid) is not int or uid <= 0:
        return jsonify(error="Sila log masuk"), 401
    if uid not in allowed_admin_ids():
        return jsonify(error="Akses admin diperlukan"), 403
    if conf.get("account_backend") != "supabase":
        return jsonify(error="Sambungan storan belum tersedia"), 503
    if (set(request.args) - {"subject", "utm_source"}
            or len(request.args.getlist("subject")) > 1
            or len(request.args.getlist("utm_source")) > 1
            or request.args.get("utm_source", "chatgpt.com") != "chatgpt.com"):
        return jsonify(error="Penapis tidak sah"), 400
    subject = request.args.get("subject")
    if subject is not None and subject not in SUBJECTS:
        return jsonify(error="Subjek tidak sah"), 400
    try:
        account = _lookup(conf, uid)
        if not account or account.get("telegram_user_id") != uid or not _has_paid_access(account):
            return jsonify(error="Akaun admin berbayar diperlukan"), 403
        items = entries([subject] if subject else SUBJECTS)
        if not subject and len(items) != 72:
            raise ReleaseUnavailable("Expected 72 files")
        out = archive(items, account, conf)
        suffix = "_" + subject if subject else ""
        return send_file(out, mimetype="application/zip", as_attachment=True,
                         download_name="CikguLaju_RPT_Word_Master_20261202" + suffix + ".zip",
                         max_age=0)
    except Exception as exc:
        current_app.logger.warning("Admin RPT review export failed: %s", type(exc).__name__)
        return jsonify(error="Pakej semakan tidak tersedia. Cuba satu subjek."), 503
