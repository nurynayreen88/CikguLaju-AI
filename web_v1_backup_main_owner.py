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
import time
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from functools import wraps

from web_v1_backup_owner_bridge import ORIGIN, broker_call
from web_v1_backup_owner_workspace import render_workspace

COOKIE = "__Host-cikgulaju-d1-owner"  # Existing proof pilot cookie.
SIGNOUT_CSRF = "__Host-cikgulaju-d1-main-signout"
ROOT = "/api/auth/backup-owner"
INDIVIDUAL = ROOT + "/individual-rph"
INDIVIDUAL_CSRF = "__Host-cikgulaju-d1-rph-csrf"
INDIVIDUAL_PENDING = "__Host-cikgulaju-d1-rph-pending"
INDIVIDUAL_FILENAME = "CikguLaju_BI_SK_Tahun_1_Bright_Minds_001.docx"
INDIVIDUAL_MEMBER = "03 - RPH Individu Ikut Unit/Unit 01 Hello, Friends!/" + INDIVIDUAL_FILENAME
INDIVIDUAL_BYTES = 38867
INDIVIDUAL_SHA = "c0e90e6a239164f51810de3fba60c28450e1971f909fc8e7e2b410aad3959de2"
INDIVIDUAL_TTL = 150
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


def _authorize_digest(digest, env, call, scope="app-login"):
    reply = call("authorize", {"session": digest, "scope": scope}, env)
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



def individual_enabled(env):
    from web import bright_drive_client as drive
    return (context_enabled(env)
            and env.get("CIKGULAJU_D1_OWNER_INDIVIDUAL_PILOT","1")=="1"
            and env.get("CIKGULAJU_KP2027_ENGLISH_Y1_V2_ENABLED")=="1"
            and drive.enabled())


def individual_access(ticket, env, call=None):
    """Independent D1 paid scope, neither browser identity nor legacy cookie."""
    if not individual_enabled(env):
        return 404
    digest=_session_digest(ticket)
    if digest is None:
        return 401
    context=resolve_context(ticket,env,call)
    if context is None:
        return 401
    if context["rakan_pembangun"] is not True:
        return 403
    if not _authorize_digest(digest,env,call or broker_call,"rakan-download"):
        return 403
    return 200


def individual_pending(ticket, now=None):
    if _session_digest(ticket) is None:
        raise ValueError("invalid session")
    issued=int(time.time() if now is None else now)
    tag=hmac.new(ticket.encode("ascii"),
                 ("individual-bright-001\0"+str(issued)).encode("ascii"),hashlib.sha256).hexdigest()
    return str(issued)+"."+tag


def valid_individual_pending(ticket, value, now=None):
    if (_session_digest(ticket) is None or not isinstance(value,str)
            or not re.fullmatch(r"[0-9]{10}\.[a-f0-9]{64}",value)):
        return False
    issued=int(value.split(".",1)[0])
    age=int(time.time() if now is None else now)-issued
    return 0<=age<=INDIVIDUAL_TTL and hmac.compare_digest(value,individual_pending(ticket,issued))


def individual_member(raw):
    """Extract one exact member from the already SHA-pinned immutable relay."""
    from web import bright_drive_client as drive
    if (not isinstance(raw,bytes) or len(raw)!=drive.SIZE
            or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),drive.DIGEST)):
        raise ValueError("archive integrity")
    with ZipFile(BytesIO(raw)) as archive:
        selected=[entry for entry in archive.infolist() if entry.filename==INDIVIDUAL_MEMBER]
        if len(selected)!=1 or selected[0].is_dir() or selected[0].file_size!=INDIVIDUAL_BYTES or selected[0].flag_bits&1:
            raise ValueError("member mismatch")
        data=archive.read(selected[0])
    if len(data)!=INDIVIDUAL_BYTES or not hmac.compare_digest(hashlib.sha256(data).hexdigest(),INDIVIDUAL_SHA):
        raise ValueError("member integrity")
    return data

def preview_referrer_policy(blueprint):
    """Only verified, server-rendered owner forms need a serialized Origin.

    Flask g is request-local and set only after a canonical owner context
    successfully rendered our no-script workspace. Keep all unrelated
    response policies, including the existing Transisi exception.
    """
    from flask import g
    if getattr(g,"cikgulaju_verified_owner_forms",False) is True or blueprint in {"transisi_guest","transisi_guest.support"}:
        return "same-origin"
    return "no-referrer"


def install(app):
    from flask import jsonify, request, make_response, redirect, send_file, g
    from owner_original_access import install_owner_original, owner_original_context, owner_original_enabled
    install_owner_original(app)

    def private(response):
        response = app.make_response(response)
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.vary.add("Cookie")
        return response


    def pending_page():
        # No JS or external requests. Browser rechecks the same origin only;
        # the GET cannot initiate a new relay read.
        response=private(('<!doctype html><html lang="ms"><head><meta charset="utf-8">'
                        '<meta name="viewport" content="width=device-width,initial-scale=1">'
                        '<meta http-equiv="refresh" content="3;url='+INDIVIDUAL+'/result">'
                        '<title>Menyediakan RPH</title></head><body>'
                        '<h1>Sedang menyediakan fail asal</h1><p>Tunggu sebentar. '
                        'Muat turun Word akan bermula secara automatik apabila fail tersedia.</p>'
                        '<p><a href="'+INDIVIDUAL+'/result">Semak sekarang</a></p></body></html>',202))
        response.headers['Content-Security-Policy']="default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        response.headers['Referrer-Policy']='no-referrer'
        return response

    def access():
        try:
            verdict=individual_access(request.cookies.get(COOKIE),os.environ)
        except Exception:
            verdict=503
        return verdict

    @app.post(INDIVIDUAL)
    def backup_owner_individual_start():
        if not individual_enabled(os.environ):
            return private(("",404))
        csrf=request.cookies.get(INDIVIDUAL_CSRF,"")
        if (request.headers.get("Origin")!=ORIGIN or request.args
                or request.mimetype!="application/x-www-form-urlencoded"
                or request.content_length is None or not 1<=request.content_length<=256
                or not TOKEN.fullmatch(csrf)):
            return private(("Permintaan muat turun tidak sah.",403))
        values=request.form.getlist("csrf")
        if (set(request.form)!={"csrf"}
                or len(values)!=1 or not TOKEN.fullmatch(values[0])
                or not hmac.compare_digest(csrf,values[0])):
            return private(("Permintaan muat turun tidak sah.",403))
        verdict=access()
        if verdict!=200:
            return private(("Akses RPH belum disahkan.",verdict))
        from web import bright_drive_client as drive
        state=drive.preparation(start=True)
        if state not in ("ready","preparing"):
            return private(("Fail belum tersedia. Sila kembali dan cuba kemudian.",503))
        response=private(redirect(INDIVIDUAL+"/result",code=303)) if state=="ready" else pending_page()
        response.set_cookie(INDIVIDUAL_PENDING,individual_pending(request.cookies.get(COOKIE)),
                            max_age=INDIVIDUAL_TTL,secure=True,httponly=True,samesite="Strict",path="/")
        return response

    @app.get(INDIVIDUAL + "/result")
    def backup_owner_individual_result():
        if not individual_enabled(os.environ):
            return private(("",404))
        ticket=request.cookies.get(COOKIE)
        pending=request.cookies.get(INDIVIDUAL_PENDING)
        if request.args or not valid_individual_pending(ticket,pending):
            return private(("Permintaan muat turun tamat atau tidak sah. Kembali ke Sediakan RPH.",403))
        verdict=access()
        if verdict!=200:
            return private(("Akses RPH belum disahkan.",verdict))
        from web import bright_drive_client as drive
        state=drive.preparation()
        if state=="preparing":
            return pending_page()
        if state!="ready":
            return private(("Fail belum tersedia. Sila kembali dan cuba kemudian.",503))
        try:
            data=individual_member(drive.read_archive())
        except (ValueError,OSError,BadZipFile,RuntimeError,NotImplementedError):
            return private(("Fail asal tidak dapat disahkan.",503))
        # Source integrity is not permission. Re-read authoritative paid
        # scope and session after extraction, and never extend pending TTL.
        verdict=access()
        if verdict!=200:
            return private(("Akses RPH belum disahkan.",verdict))
        if not valid_individual_pending(ticket,pending):
            return private(("Permintaan muat turun tamat. Kembali ke Sediakan RPH.",403))
        response=private(send_file(BytesIO(data),
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            as_attachment=True,download_name=INDIVIDUAL_FILENAME,conditional=False,etag=False))
        response.delete_cookie(INDIVIDUAL_PENDING,path="/",secure=True,httponly=True,samesite="Strict")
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
        response.delete_cookie(INDIVIDUAL_CSRF, path="/", secure=True, httponly=True, samesite="Strict")
        response.delete_cookie(INDIVIDUAL_PENDING, path="/", secure=True, httponly=True, samesite="Strict")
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
                if owner_original_enabled(os.environ):
                    try:
                        verified=owner_original_context(request.cookies.get(COOKIE),os.environ)
                    except Exception:
                        return private(("Sesi pemilik belum dapat disahkan.",503))
                    if verified is not None:
                        from native_original_access import render_original_shell
                        response.set_data(render_original_shell(page).replace(
                            "Rakan Pembangun disahkan melalui akses sandaran.",
                            "Sesi pemilik disahkan melalui akses sandaran.").replace(' <a href="https://cikgulaju-rakan-zip-pilot.nurynayreen88-44f.workers.dev/transisi/rakan">Muat turun ZIP sedia ada</a>.',''))
                        response.headers.pop("ETag",None)
                        response.headers.pop("Last-Modified",None)
                        g.cikgulaju_native_rakan_response=True
                        g.cikgulaju_verified_owner_forms=True
                        return private(response)
                try:
                    rph_query = None
                    if request.path.rstrip("/") == "/menu/sediakan-rph":
                        if (set(request.args)-{"bank","curriculum","stream","subject","year","version","unit","lesson"}
                            or any(len(request.args.getlist(k))!=1 or len(request.args[k])>300 for k in request.args)):
                            return private(("Pilihan katalog tidak sah.",400))
                        rph_query = dict(request.args)
                    rph_csrf = secrets.token_urlsafe(32) if (rph_query is not None
                        and individual_enabled(os.environ) and context["rakan_pembangun"] is True) else None
                    workspace = render_workspace(page, context, csrf, request.path.rstrip("/") or "/", ROOT + "/logout", rph_query, rph_csrf)

                except (ValueError, KeyError, TypeError):
                    return private(("Ruang Guru sandaran belum dapat dipaparkan. Cuba semula.", 503))
                response.set_data(workspace)
                if rph_csrf:
                    response.set_cookie(INDIVIDUAL_CSRF,rph_csrf,max_age=300,secure=True,httponly=True,samesite="Strict",path="/")
                response.set_cookie(SIGNOUT_CSRF, csrf, max_age=300, secure=True,
                                    httponly=True, samesite="Strict", path="/")
                response.headers["Content-Security-Policy"] = (
                    "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; "
                    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
                response.headers.pop("ETag", None)
                response.headers.pop("Last-Modified", None)
                # Native form POSTs under no-referrer send Origin: null.
                # Mark only this successful verified workspace for the global
                # after-request policy; the existing strict Origin/CSRF stay.
                g.cikgulaju_verified_owner_forms=True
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


