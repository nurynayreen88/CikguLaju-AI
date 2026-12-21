"""Opt-in owner-only D1 canary on the existing main Web shell.

This does not issue/accept the legacy main-app account session or grant any
feature. A later, separately reviewed account/entitlement/quota adapter is
required before any customer can use the main application.
"""
import hashlib
import hmac
import os
import re
import secrets
from functools import wraps

from web_v1_backup_owner_bridge import ORIGIN, broker_call
from web_v1_backup_owner_workspace import render_workspace

COOKIE = "__Host-cikgulaju-d1-owner"  # Existing proof pilot cookie.
SIGNOUT_CSRF = "__Host-cikgulaju-d1-main-signout"
ROOT = "/api/auth/backup-owner"
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
OWNER = re.compile(r"[1-9][0-9]{0,17}\Z")
APP_KEY = re.compile(r"[a-f0-9]{64}\Z")


def enabled(env):
    # The existing explicitly enabled owner-only pilot is the opt-in.
    # Optional per-stage overrides may still disable either stage.
    return (
        env.get("CIKGULAJU_D1_OWNER_MAIN_PILOT", "1") == "1"
        and env.get("CIKGULAJU_D1_OWNER_PILOT") == "1"
        and bool(OWNER.fullmatch(env.get("CIKGULAJU_WEB_ADMIN_IDS", "").strip()))
        and bool(APP_KEY.fullmatch(env.get("CIKGULAJU_D1_AUTH_APP_SECRET", "")))
    )


def _session_digest(ticket):
    if not isinstance(ticket, str) or not TOKEN.fullmatch(ticket):
        return None
    return hashlib.sha256(ticket.encode("ascii")).hexdigest()


def _authorize_digest(digest, env, call):
    reply = call("authorize", {"session": digest, "scope": "app-login"}, env)
    if reply is False:
        return False
    owner = env["CIKGULAJU_WEB_ADMIN_IDS"].strip()
    if isinstance(reply, dict) and type(reply.get("subject")) is str:
        if hmac.compare_digest(reply["subject"], owner):
            return True
    # Never interpret malformed or mismatched identity as a validated denial
    # (particularly when proving that a session was revoked).
    raise RuntimeError("Broker response not verified")


def resolve_owner(ticket, env, call=None):
    call = call or broker_call
    digest = _session_digest(ticket)
    if not enabled(env) or digest is None:
        return False
    return _authorize_digest(digest, env, call)


def context_enabled(env):
    return enabled(env) and env.get("CIKGULAJU_D1_OWNER_CONTEXT_PILOT", "1") == "1"


def resolve_context(ticket, env, call=None):
    digest = _session_digest(ticket)
    if not context_enabled(env) or digest is None:
        return None
    result = (call or broker_call)("account-context", {"session": digest}, env)
    if result is False:
        return None
    expected = {"subject", "rakan_pembangun", "subscription_known",
                "subscription_expires_at", "subscription_active", "free_remaining",
                "zip_daily_remaining"}
    owner = env["CIKGULAJU_WEB_ADMIN_IDS"].strip()
    if (not isinstance(result, dict) or set(result) != expected
            or type(result["subject"]) is not str
            or not hmac.compare_digest(result["subject"], owner)):
        raise RuntimeError("Broker context not verified")
    rakan = result["rakan_pembangun"]
    known = result["subscription_known"]
    expiry = result["subscription_expires_at"]
    active = result["subscription_active"]
    trial = result["free_remaining"]
    if (rakan is not None and type(rakan) is not bool
            or type(known) is not bool
            or expiry is not None and (type(expiry) is not int or not 1 <= expiry <= 2**53-1)
            or known and type(active) is not bool
            or not known and (expiry is not None or active is not None)
            or known and expiry is None and active is not False
            or trial is not None and (type(trial) is not int or not 0 <= trial <= 10)
            or result["zip_daily_remaining"] is not None):
        raise RuntimeError("Broker context malformed")
    # Imported rights are status only, not usable feature grants. No identity
    # or cookie is returned and no legacy session is issued.
    return {**status_snapshot(), "account_context_verified": True,
            "rakan_pembangun": rakan, "subscription_known": known,
            "subscription_expires_at": expiry, "subscription_active": active,
            "free_remaining": trial}


def revoke_owner(ticket, env, call=None):
    call = call or broker_call
    digest = _session_digest(ticket)
    if not enabled(env) or digest is None:
        return False
    if _authorize_digest(digest, env, call):
        call("signout", {"session": digest}, env)
    # Require an explicit broker denial even if the signout response was 200.
    if _authorize_digest(digest, env, call):
        raise RuntimeError("Broker revocation not confirmed")
    return True


def status_snapshot():
    """No raw identity, no entitlements or quota/balance fabricated."""
    return {
        "authenticated": True,
        "backend": "d1-owner-main-pilot",
        "main_shell_only": True,
        "legacy_account_session_issued": False,
        "rakan_download_available": False,
        "subscription_download_available": False,
        "zip_quota_verified": False,
        "zip_daily_remaining": None,
    }


def install(app):
    from flask import jsonify, request, make_response, redirect

    def private(response):
        response = app.make_response(response)
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.vary.add("Cookie")
        return response

    @app.get(ROOT + "/session")
    def backup_owner_main_status():
        if not enabled(os.environ):
            return private((jsonify(authenticated=False), 404))
        if request.args:
            return private((jsonify(authenticated=False), 400))
        try:
            if context_enabled(os.environ):
                context = resolve_context(request.cookies.get(COOKIE), os.environ)
                if context is None:
                    return private((jsonify(authenticated=False), 401))
                return private(jsonify(context))
            ok = resolve_owner(request.cookies.get(COOKIE), os.environ)
        except Exception:
            return private((jsonify(authenticated=False, error="Sesi sandaran belum dapat disemak."), 503))
        if not ok:
            return private((jsonify(authenticated=False), 401))
        return private(jsonify(status_snapshot()))

    @app.post(ROOT + "/logout")
    def backup_owner_main_logout():
        if not enabled(os.environ):
            return private(("", 404))
        cookie = request.cookies.get(SIGNOUT_CSRF, "")
        if (request.headers.get("Origin") != ORIGIN
                or request.args or request.mimetype != "application/x-www-form-urlencoded"
                or request.content_length is None or not 1 <= request.content_length <= 256
                or not TOKEN.fullmatch(cookie)):
            return private(("Permintaan log keluar tidak sah.", 403))
        provided = request.form.getlist("csrf")
        if (set(request.form) != {"csrf"} or len(provided) != 1
                or not TOKEN.fullmatch(provided[0])
                or not hmac.compare_digest(cookie, provided[0])):
            return private(("Permintaan log keluar tidak sah.", 403))
        try:
            ok = revoke_owner(request.cookies.get(COOKIE), os.environ)
        except Exception:
            return private(("Log keluar sandaran belum dapat disahkan. Cuba semula.", 503))
        if not ok:
            return private(("Sesi sandaran tidak sah.", 401))
        response = private(redirect("/", code=303))
        response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="Strict")
        response.delete_cookie(SIGNOUT_CSRF, path="/", secure=True, httponly=True, samesite="Strict")
        return response

    # The home page and native menu route both call the existing "preview"
    # view. Insert only a private status on that same shell. Do not change
    # normal account/session endpoints, signed cookies or feature access.
    original = app.view_functions["preview"]

    @wraps(original)
    def preview_with_backup_owner_status():
        if not enabled(os.environ) or not _session_digest(request.cookies.get(COOKIE)):
            return original()
        try:
            context = resolve_context(request.cookies.get(COOKIE), os.environ) if context_enabled(os.environ) else None
            ok = (context is not None) if context_enabled(os.environ) else resolve_owner(request.cookies.get(COOKIE), os.environ)
        except Exception:
            ok = None
            context = None
        if ok is False:
            return original()
        response = app.make_response(original())
        if response.status_code != 200 or response.mimetype != "text/html":
            return response
        response.direct_passthrough = False
        page = response.get_data(as_text=True)
        if "<body>" not in page:
            return response
        if ok is True:
            csrf = secrets.token_urlsafe(32)
            if context is not None:
                try:
                    rph_query = None
                    if request.path.rstrip("/") == "/menu/sediakan-rph":
                        if (set(request.args)-{"bank","curriculum","stream","subject","year","version","unit","lesson"}
                            or any(len(request.args.getlist(k))!=1 or len(request.args[k])>300 for k in request.args)):
                            return private(("Pilihan katalog tidak sah.",400))
                        rph_query = dict(request.args)
                    workspace = render_workspace(page, context, csrf, request.path.rstrip("/") or "/", ROOT + "/logout", rph_query)
                except (ValueError, KeyError, TypeError):
                    return private(("Ruang Guru sandaran belum dapat dipaparkan. Cuba semula.", 503))
                response.set_data(workspace)
                response.set_cookie(SIGNOUT_CSRF, csrf, max_age=300, secure=True,
                                    httponly=True, samesite="Strict", path="/")
                response.headers["Content-Security-Policy"] = (
                    "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; "
                    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
                response.headers.pop("ETag", None)
                response.headers.pop("Last-Modified", None)
                return private(response)
            detail = ""
            panel = (
                '<aside class="notice" id="backup-owner-main-status" role="status">'
                '<strong>Sesi sandaran pemilik disahkan</strong>'
                '<p>Ini laman utama CikguLaju yang sama. Ujian sesi sahaja: '
                'akses akaun biasa, Rakan Pembangun, langganan dan had ZIP '
                'belum disambungkan kepada sistem sandaran.</p>' + detail +
                '<form method="post" action="' + ROOT + '/logout">'
                '<input type="hidden" name="csrf" value="' + csrf + '">'
                '<button type="submit">Log keluar sesi sandaran</button></form></aside>'
            )
            response.set_cookie(SIGNOUT_CSRF, csrf, max_age=300, secure=True,
                                httponly=True, samesite="Strict", path="/")
        else:
            panel = (
                '<aside class="notice" id="backup-owner-main-unavailable" role="status">'
                '<strong>Sesi sandaran belum dapat disemak.</strong> '
                '<a href="/log-masuk-semula">Semak semula</a></aside>'
            )
        response.set_data(page.replace("<body>", "<body>" + panel, 1))
        response.headers.pop("ETag", None)
        response.headers.pop("Last-Modified", None)
        return private(response)

    app.view_functions["preview"] = preview_with_backup_owner_status


