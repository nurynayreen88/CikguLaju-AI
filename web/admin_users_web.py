"""CikguLaju private user directory and audited admin-only access actions.

The browser receives a chat target only through an admin-only session.
It never accesses Supabase credentials or auth.users UUIDs directly. An explicitly allowlisted admin session is rechecked
against the authoritative account table for every query. Search and status
pagination occur inside a service-role-only database RPC, not in browser JS.
"""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, HTTPSHandler, build_opener

from flask import Blueprint, current_app, jsonify, request

from web.admin_usage_web import _api_config, allowed_admin_ids
from web.web_login_analytics import _NoRedirect
from web_v1_sessions import verify_session_ticket
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup


bp = Blueprint("cikgulaju_admin_users", __name__)
ALLOWED_STATUS = frozenset(("all", "free", "rakan", "langganan"))
PAGE_SIZE = 20
MAX_RESULT = 262144


@bp.after_request
def _private_headers(response):
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Vary"] = "Cookie"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def _admin_users_data(conf, status, search, page, *, opener=None):
    base, headers = _api_config(conf)
    payload = {"p_status": status, "p_search": search, "p_page": page}
    req = Request(
        base + "/rest/v1/rpc/admin_user_directory",
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        method="POST",
        headers={**headers, "Content-Type": "application/json"},
    )
    client = opener or build_opener(HTTPSHandler(), _NoRedirect())
    with client.open(req, timeout=12) as response:
        if response.status != 200:
            raise RuntimeError("Admin directory source rejected request")
        raw = response.read(MAX_RESULT + 1)
    if len(raw) > MAX_RESULT:
        raise RuntimeError("Admin directory exceeded safe response limit")
    result = json.loads(raw)
    if (not isinstance(result, dict)
            or type(result.get("total")) is not int or result["total"] < 0
            or type(result.get("page")) is not int or result["page"] != page
            or result.get("page_size") != PAGE_SIZE
            or not isinstance(result.get("items"), list)
            or len(result["items"]) > PAGE_SIZE):
        raise RuntimeError("Admin directory returned invalid data")
    safe = []
    for entry in result["items"]:
        if not isinstance(entry, dict):
            raise RuntimeError("Invalid admin directory item")
        if (entry.get("access_status") not in ("free", "rakan", "langganan")
                or entry.get("account_type") not in ("email", "telegram")):
            raise RuntimeError("Invalid user classification")
        # Strictly validate the server-only lookup key before releasing a chat
        # target through the verified admin response. Keep 64-bit IDs as text.
        chat_id = entry.get("chat_user_id")
        if (not isinstance(chat_id, str)
                or not re.fullmatch(r"[1-9][0-9]{0,18}", chat_id)
                or int(chat_id) >= 2**63):
            raise RuntimeError("Admin chat target is invalid")
        # Do not return unrecognized columns from a privileged query.
        safe.append({key: entry.get(key) for key in (
            "account_type", "telegram_id", "email", "display_name",
            "registered_at", "last_login_at", "access_status",
            "subscription_expires_at", "trial_remaining", "chat_user_id",
        )})
    return {"items": safe, "total": result["total"], "page": page,
            "page_size": PAGE_SIZE, "more": (page + 1) * PAGE_SIZE < result["total"]}


@bp.get("/api/web/admin/users")
def admin_users():
    conf = _config()
    if conf is None:
        return jsonify({"error": "Sambungan akaun belum tersedia"}), 503
    uid = verify_session_ticket(
        request.cookies.get(COOKIE), conf["CIKGULAJU_WEB_SESSION_SECRET"])
    if type(uid) is not int or uid <= 0:
        return jsonify({"error": "Sila log masuk"}), 401
    if uid not in allowed_admin_ids():
        return jsonify({"error": "Akses admin diperlukan"}), 403
    if conf.get("account_backend") != "supabase":
        return jsonify({"error": "Senarai pengguna belum tersedia"}), 503

    args = request.args
    if set(args) - {"status", "search", "page"}:
        return jsonify({"error": "Penapis tidak sah"}), 400
    if any(len(args.getlist(key)) != 1 for key in args):
        return jsonify({"error": "Penapis tidak sah"}), 400
    status = args.get("status", "all")
    raw_search = args.get("search", "")
    search = raw_search.strip()
    page_raw = args.get("page", "0")
    if (status not in ALLOWED_STATUS or len(raw_search) > 100
            or any(ord(char) < 32 or ord(char) == 127 for char in raw_search)
            or not re.fullmatch(r"[0-9]{1,5}", page_raw)
            or int(page_raw) > 50000):
        return jsonify({"error": "Penapis tidak sah"}), 400
    try:
        account = _lookup(conf, uid)
        if not account or account.get("telegram_user_id") != uid:
            return jsonify({"error": "Akaun admin belum disahkan"}), 403
        return jsonify(_admin_users_data(conf, status, search, int(page_raw)))
    except (HTTPError, URLError, OSError, RuntimeError, ValueError,
            TypeError, KeyError, json.JSONDecodeError) as exc:
        current_app.logger.warning("Web admin directory unavailable: %s",
                                   type(exc).__name__)
        return jsonify({"error": "Senarai pengguna tidak dapat dimuatkan. Cuba semula."}), 503


MANUAL_RAKAN_REASONS = frozenset(
    ("hadiah_promosi", "rakan_awal", "pembetulan_akses", "lain_lain")
)


def _manual_rakan_grant(conf, user_id, admin_id, reason, *, opener=None):
    """Call service-role-only atomic grant: no payment, referral, or credit writes."""
    base, headers = _api_config(conf)
    body = json.dumps({
        "p_user_id": user_id, "p_admin_id": admin_id, "p_reason": reason
    }, separators=(",", ":")).encode("utf-8")
    req = Request(
        base + "/rest/v1/rpc/grant_pioneer_manually",
        method="POST",
        data=body,
        headers={**headers, "Content-Type": "application/json"},
    )
    client = opener or build_opener(HTTPSHandler(), _NoRedirect())
    with client.open(req, timeout=12) as response:
        if response.status != 200:
            raise RuntimeError("Manual grant not confirmed")
        raw = response.read(4097)
    if len(raw) > 4096:
        raise RuntimeError("Manual grant response too large")
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise RuntimeError("Manual grant response invalid")
    if result.get("granted") is True:
        if (type(result.get("count")) is not int
                or type(result.get("remaining")) is not int):
            raise RuntimeError("Manual grant confirmation invalid")
        return {"granted": True, "remaining": result["remaining"]}
    if result.get("error") in (
        "invalid_input", "user_not_found", "already_active",
        "previously_revoked", "pending_payment", "quota_full"
    ):
        return {"error": result["error"]}
    raise RuntimeError("Manual grant outcome unknown")


@bp.post("/api/web/admin/users/<user_id>/grant-rakan")
def admin_manual_rakan_grant(user_id):
    """Only an authenticated allowlisted admin can grant lifetime Rakan access.

    No arbitrary browser-provided admin ID, account identifier substitutions,
    or automatic referral payments. Requires explicit reason; audited in DB.
    """
    conf = _config()
    if conf is None:
        return jsonify({"error": "Sambungan akaun belum tersedia"}), 503
    uid = verify_session_ticket(
        request.cookies.get(COOKIE), conf["CIKGULAJU_WEB_SESSION_SECRET"])
    if type(uid) is not int or uid <= 0:
        return jsonify({"error": "Sila log masuk"}), 401
    if uid not in allowed_admin_ids():
        return jsonify({"error": "Akses admin diperlukan"}), 403
    if conf.get("account_backend") != "supabase":
        return jsonify({"error": "Sumber akaun belum tersedia"}), 503
    if (request.headers.get("Origin") != "https://" + request.host
            or request.content_length is None
            or request.content_length > 512
            or request.mimetype != "application/json"
            or not re.fullmatch(r"[1-9][0-9]{0,18}", user_id)
            or int(user_id) >= 2**63):
        return jsonify({"error": "Permintaan pengaktifan tidak sah"}), 400
    body = request.get_json(silent=True)
    if (not isinstance(body, dict) or set(body) != {"reason"}
            or type(body.get("reason")) is not str
            or body["reason"] not in MANUAL_RAKAN_REASONS):
        return jsonify({"error": "Pilih sebab pengaktifan yang sah"}), 400

    try:
        account = _lookup(conf, uid)
        if not account or account.get("telegram_user_id") != uid:
            return jsonify({"error": "Akaun admin belum disahkan"}), 403
        result = _manual_rakan_grant(
            conf, int(user_id), uid, body["reason"])
    except (HTTPError, URLError, OSError, RuntimeError, ValueError,
            TypeError, KeyError, json.JSONDecodeError) as exc:
        current_app.logger.warning("Admin manual Rakan grant unavailable: %s",
                                   type(exc).__name__)
        return jsonify({"error": "Pengaktifan belum dapat disahkan. Semak status pengguna sebelum mencuba lagi."}), 503

    if result.get("granted") is True:
        return jsonify({
            "granted": True,
            "message": "Rakan Pembangun diaktifkan secara manual oleh admin.",
            "remaining": result["remaining"],
        }), 200
    errors = {
        "invalid_input": ("Permintaan tidak sah", 400),
        "user_not_found": ("Akaun pengguna tidak ditemui", 404),
        "already_active": ("Pengguna sudah menjadi Rakan Pembangun", 409),
        "previously_revoked": ("Akses pernah dibatalkan. Semak sejarah akaun sebelum memulihkan akses.", 409),
        "pending_payment": ("Bayaran pengguna masih Pending. Semak bayaran dahulu, jangan aktifkan secara manual.", 409),
        "quota_full": ("Kuota 1,000 Rakan Pembangun telah penuh", 409),
    }
    message, status = errors[result["error"]]
    return jsonify({"error": message}), status
