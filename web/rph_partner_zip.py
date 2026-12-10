"""Private prebuilt RPH Word packs, with no per-request document assembly."""
from hashlib import sha256
from pathlib import Path
import json
import os
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener

from flask import Blueprint, jsonify, request, send_file
from web.english_rpt_2027_http import _account
from web_v1_telegram_auth_routes import _config
from web.kp2027_pj_private_web import _headers, _settings, NoRedirects

ORIGIN = "https://cikgulaju-web.onrender.com"
SUPABASE = "https://soxakntcanbycjoygrcx.supabase.co"
BUCKET = "cikgulaju-materials"
KEY = ("kp2027", "1", "PJ_KP2027")
EDITION = "pj-sk-t1-2027-30m-v1"
MEMBER_PIN = "fba25925ba1aa8b0aed3b89c0dee0fcb86cd0e5ff3596a5ec6e44e5018203750"
ARCHIVE_PIN = "6922625afdf2c273afc9ca9c7e58cf83ee9b4e5c1604df10af336af11aebab5c"
FILENAME = "CikguLaju_RPH_PJ_SK_Tahun_1_KP2027_Word.zip"
OBJECT_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-pj-sk-tahun-1-v1.zip"


def _post(config, path, payload):
    base, key = _settings(config)
    if base != SUPABASE:
        raise ValueError("Unexpected storage origin")
    req = Request(base + path, method="POST", data=json.dumps(payload).encode(),
                  headers={**_headers(key), "Content-Type": "application/json"})
    with build_opener(NoRedirects()).open(req, timeout=6) as r:
        if not 200 <= r.status < 300:
            raise ValueError("Storage unavailable")
        data = r.read(4097)
    if len(data) > 4096:
        raise ValueError("Storage response too large")
    return json.loads(data)


def _ready(config):
    from web import kp2027_pj_30_single as pj
    members = sorted((i["no"], i["formats"]["docx"]["sha256"]) for i in pj.ITEMS.values())
    pin = sha256(json.dumps(members, separators=(",", ":")).encode()).hexdigest()
    return pj.EDITION == EDITION and len(members) == 96 and pin == MEMBER_PIN and pj.ready(config)


def _signed(config):
    ans = _post(config, "/storage/v1" + OBJECT_PATH, {"expiresIn": 120})
    raw = ans.get("signedURL") if isinstance(ans, dict) else None
    if not isinstance(raw, str) or len(raw) > 2000:
        raise ValueError("Invalid link")
    u = urlsplit(raw)
    if u.scheme or u.netloc or u.fragment or u.path not in (OBJECT_PATH, "/storage/v1" + OBJECT_PATH):
        raise ValueError("Unexpected link")
    q = parse_qs(u.query, strict_parsing=True)
    if set(q) != {"token"} or len(q["token"]) != 1:
        raise ValueError("Invalid token")
    return SUPABASE + "/storage/v1" + OBJECT_PATH + "?" + urlencode({
        "token": q["token"][0], "download": FILENAME,
    })


def make_blueprint():
    bp = Blueprint("partner_word_zip", __name__)

    @bp.after_request
    def private(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @bp.get("/assets/partner-word-zip.js")
    def ui():
        return send_file(Path(__file__).resolve().parents[1] / "web_v1_static_preview"
                         / "partner-word-zip.js", mimetype="application/javascript")

    @bp.route("/api/web/rph/partner-word-zip", methods=["GET", "POST"])
    def pack():
        posting = request.method == "POST"
        if os.environ.get("CIKGULAJU_PARTNER_WORD_ZIP", "1") != "1":
            return jsonify(error="ZIP Word belum tersedia."), 404
        if posting and request.headers.get("Origin") != ORIGIN:
            return jsonify(error="Asal permintaan tidak sah."), 400
        account, err = _account()
        if err is not None:
            return err
        uid = account.get("telegram_user_id")
        if account.get("rakan_pembangun") is not True or type(uid) is not int or uid < 1:
            return jsonify(error="ZIP Word khas untuk Rakan Pembangun."), 403
        if posting and (request.content_length is None or request.content_length > 350):
            return jsonify(error="Pilihan tidak sah."), 400
        q = request.get_json(silent=True) if posting else request.args
        if not hasattr(q, "get") or tuple(q.get(k) for k in ("curriculum", "year", "subject")) != KEY:
            return (jsonify(error="Pilihan ZIP belum tersedia."), 404) if posting else jsonify(available=False)
        config = _config()
        if not isinstance(config, dict) or config.get("account_backend") != "supabase":
            return jsonify(error="ZIP Word belum tersedia."), 503
        try:
            if not _ready(config):
                return (jsonify(error="Bank RPH belum tersedia."), 404) if posting else jsonify(available=False)
            if not posting:
                return jsonify(available=True, word_count=96, archive_bytes=3699158)
            url = _signed(config)
            ok = _post(config, "/rest/v1/rpc/cikgulaju_reserve_partner_word_zip", {"p_uid": uid})
            if ok is False:
                return jsonify(error="Had 5 muat turun ZIP hari ini sudah dicapai."), 429
            if ok is not True:
                raise ValueError("Unconfirmed limit")
            return jsonify(url=url, word_count=96, sha256=ARCHIVE_PIN)
        except (ValueError, OSError, TypeError, AttributeError, KeyError):
            return jsonify(error="ZIP Word belum dapat disediakan. Sila cuba semula."), 503
    return bp
