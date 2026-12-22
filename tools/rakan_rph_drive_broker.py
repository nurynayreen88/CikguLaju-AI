"""Exact read-only Drive relay for the Rakan RPH catalogue. OFF by default.
No preloader, thread, cache, or writes. Not a public file endpoint.
"""
from contextvars import ContextVar
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
import re
from threading import Lock, Thread
from time import monotonic

from flask import Blueprint, Response, request

bp = Blueprint("rakan_rph_drive_broker", __name__)
_READER = Path("/etc/secrets/cikgulaju-drive-reader.json")
_READER_EMAIL = "cikgulaju-drive-reader@gen-lang-client-0905322811.iam.gserviceaccount.com"
_TOKEN = "https://oauth2.googleapis.com/token"
_DRIVE = "https://www.googleapis.com/drive/v3/files/"
_ALIAS = "sk-kp2027-bi-t1"
_FILE = "1VKRs9VTvd4zFLiZsPIIkETc-wVnfPN4q"
_SIZE = 5_501_132
_SHA = "5ebddc96345f7933a7968415271c7f4991936c1ec0a7fc461008360978932ebb"
_BUDGET = 16.0  # Measured soft deadline; longest single network idle read remains bounded.
_CONNECT_TIMEOUT = 3.0
_OAUTH_READ_TIMEOUT = 6.0
_DRIVE_READ_TIMEOUT = 7.5
_RETRY_MIN_REMAINING = 9.0
# The opt-in staging background fill has its own budget; it never occupies a synchronous HTTP request.
_WARM_BUDGET = 64.0
_WARM_CONNECT_TIMEOUT = 3.0
_WARM_DRIVE_READ_TIMEOUT = 40.0
_WARM_TTL = 300.0
_WARM_RETRY_AFTER = 12
_WARM_FAILURE_BACKOFF = 60.0
_recent_verified = None  # Per worker immutable bytes; never persisted.
_warm_retry_at = 0.0
_PINNED_SERVICES = {"staging": "cikgulaju-web-v1-api-test", "production": "cikgulaju-web"}
_HEX = re.compile(r"[a-f0-9]{64}\Z")
_BEARER = re.compile(r"Bearer ([a-f0-9]{64})\Z")
_LOCK = Lock()
_LOG = logging.getLogger("gunicorn.error")
_TRACE = ContextVar("rakan_rph_relay_trace", default=None)


def _phase(stage, attempt=None):
    trace = _TRACE.get()
    if trace is not None:
        trace["phase"] = stage
        if attempt is not None:
            trace["attempts"] = attempt


def _cache_mode():
    trace = _TRACE.get()
    return bool(trace and trace.get("cache_mode"))


def _staging_warm_enabled(env):
    return (env.get("CIKGULAJU_RAKAN_RPH_EPHEMERAL_CACHE_ENABLED") == "yes"
            and env.get("RENDER_SERVICE_NAME") == _PINNED_SERVICES["staging"]
            and env.get("CIKGULAJU_RAKAN_RPH_RELAY_TARGET") == "staging")


def _cached(now):
    value = _recent_verified
    if value is None or now >= value[0]:
        return None
    _phase("cache_hit", 0)
    return value[1]


def _timeouts(remaining, read, connect_cap=_CONNECT_TIMEOUT):
    available = remaining()
    if available < 1.0:
        raise TimeoutError("archive time budget too short")
    connect = min(connect_cap, available / 3)
    return connect, min(read, available - connect)
_PRIVATE = {"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex, nofollow"}


def _reply(status, data=b"", headers=None):
    merged = {**_PRIVATE, **(headers or {})}
    return Response(data, status=status, headers=merged, mimetype="application/zip" if status == 200 else "text/plain")


def _admit(env, req, alias, digest):
    selected = _PINNED_SERVICES.get(env.get("CIKGULAJU_RAKAN_RPH_RELAY_TARGET"))
    key = env.get("CIKGULAJU_RAKAN_RPH_RELAY_KEY", "")
    auth = _BEARER.fullmatch(req.headers.get("Authorization", ""))
    other_scope = ("CIKGULAJU_BRIGHT_SALE_RELAY_KEY", "CIKGULAJU_BRIGHT_DRIVE_RELAY_KEY",
                   "CIKGULAJU_D1_AUTH_APP_SECRET")
    return (req.method == "POST" and not req.query_string
            and not req.headers.get("Transfer-Encoding") and not req.headers.get("Range")
            and req.content_length in (None, 0)
            and env.get("CIKGULAJU_RAKAN_RPH_RELAY_ENABLED") == "yes"
            and selected is not None and env.get("RENDER_SERVICE_NAME") == selected
            and alias == _ALIAS and digest == _SHA and _HEX.fullmatch(key) and auth
            and not any(hmac.compare_digest(key, v) for name in other_scope
                        if _HEX.fullmatch(v := env.get(name, "")))
            and hmac.compare_digest(auth[1], key))


def _drive_chunks(remaining, *, archive_file=_FILE, archive_size=_SIZE, read_timeout=None):
    _phase("worker_import")
    # Imports run only on verified demand, inside the serving WSGI worker. Nothing imports in a background thread.
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    import requests

    _phase("reader")
    with _READER.open("rb") as source:
        raw = source.read(16385)
    if not 1 <= len(raw) <= 16384:
        raise ValueError("reader size")
    info = json.loads(raw)
    if (not isinstance(info, dict) or info.get("type") != "service_account"
            or info.get("token_uri") != _TOKEN or info.get("client_email") != _READER_EMAIL
            or os.environ.get("CIKGULAJU_DRIVE_READER_EMAIL") != _READER_EMAIL
            or info.get("universe_domain", "googleapis.com") != "googleapis.com"):
        raise ValueError("reader identity")
    cred = service_account.Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/drive.readonly"])
    transport = Request()

    def auth(url, method="GET", body=None, headers=None, **kwargs):
        if url != _TOKEN or method != "POST":
            raise ValueError("OAuth endpoint")
        kwargs.update(timeout=_timeouts(remaining, _OAUTH_READ_TIMEOUT), allow_redirects=False)
        reply = transport(url, method=method, body=body, headers=headers, **kwargs)
        if reply.status != 200:
            raise ValueError("OAuth response")
        return reply

    _phase("oauth")
    cred.refresh(auth)
    if not cred.valid or not isinstance(cred.token, str) or not cred.token:
        raise ValueError("reader token")
    warming = _cache_mode()
    for attempt in ((1,) if warming else (1, 2)):
        _phase("drive_headers", attempt)
        try:
            connection = requests.get(_DRIVE + archive_file, params={"alt": "media"},
                                headers={"Authorization": "Bearer " + cred.token, "Accept-Encoding": "identity"},
                                stream=True, timeout=_timeouts(remaining, _WARM_DRIVE_READ_TIMEOUT if warming else (read_timeout or _DRIVE_READ_TIMEOUT),
                                                               _WARM_CONNECT_TIMEOUT if warming else _CONNECT_TIMEOUT),
                                allow_redirects=False)
        except (requests.exceptions.ConnectTimeout, requests.exceptions.ReadTimeout):
            # Retry only while no HTTP response exists; do not retry partial streams,
            # upstream HTTP errors, or malformed/incorrect content. No extra OAuth call.
            if warming or attempt != 1 or remaining() < _RETRY_MIN_REMAINING:
                raise
            continue
        with connection as src:
            if src.status_code != 200 or src.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("Drive response")
            reported = src.headers.get("Content-Length")
            if reported is not None and reported != str(archive_size):
                raise ValueError("upstream size")
            _phase("drive_body")
            remaining()
            for block in src.iter_content(65536):
                remaining()
                if block:
                    yield block
        return


def _archive(chunks=None, timer=monotonic, *, expected_size=_SIZE, expected_sha=_SHA, budget=None):
    chunks = _drive_chunks if chunks is None else chunks
    deadline = timer() + (budget if budget is not None else (_WARM_BUDGET if _cache_mode() else _BUDGET))

    def remaining():
        seconds = deadline - timer()
        if seconds <= 0:
            raise TimeoutError("archive deadline")
        return seconds

    remaining()
    total = bytearray()
    digest = hashlib.sha256()
    for block in chunks(remaining):
        remaining()
        if not isinstance(block, bytes) or len(total) + len(block) > expected_size:
            raise ValueError("archive size")
        digest.update(block)
        total.extend(block)
        trace = _TRACE.get()
        if trace is not None:
            trace["bytes"] = len(total)
    _phase("verify")
    remaining()
    if len(total) != expected_size or not hmac.compare_digest(digest.hexdigest(), expected_sha):
        raise ValueError("archive verification")
    return bytes(total)


def _fill_staging_warm_once():
    # The authorized POST has already returned or is about to return. Never use Flask request context here.
    # This is called only after fork, with the worker's in-process single-flight lock held.
    global _recent_verified, _warm_retry_at
    started = monotonic()
    trace = {"phase": "start", "bytes": 0, "attempts": 0, "cache_mode": True}
    tracing = _TRACE.set(trace)
    try:
        data = _archive()
        _recent_verified = (monotonic() + _WARM_TTL, data)
        _warm_retry_at = 0.0
        _LOG.info("RAKAN_RPH_WARM_READY elapsed_ms=%d bytes=%d drive_attempts=%d",
                  int((monotonic() - started) * 1000), len(data), trace["attempts"])
    except Exception as exc:
        _recent_verified = None
        _warm_retry_at = monotonic() + _WARM_FAILURE_BACKOFF
        _LOG.warning("RAKAN_RPH_WARM_UNAVAILABLE phase=%s elapsed_ms=%d bytes=%d drive_attempts=%d class=%s",
                     trace["phase"], int((monotonic() - started) * 1000), trace["bytes"], trace["attempts"], type(exc).__name__)
    finally:
        _TRACE.reset(tracing)
        _LOCK.release()


def _staging_warm_response():
    global _recent_verified, _warm_retry_at

    def available(data):
        _LOG.info("RAKAN_RPH_WARM_HIT bytes=%d drive_attempts=0", len(data))
        return _reply(200, data, {"Content-Length": str(_SIZE), "X-Verified-Sha256": _SHA})

    data = _cached(monotonic())
    if data is not None:
        return available(data)
    if not _LOCK.acquire(blocking=False):
        return _reply(503, headers={"Retry-After": str(_WARM_RETRY_AFTER)})

    launched = False
    try:
        now = monotonic()
        data = _cached(now)
        if data is not None:
            return available(data)
        _recent_verified = None
        if now < _warm_retry_at:
            return _reply(503, headers={"Retry-After": str(max(1, int(_warm_retry_at - now + .999)))})
        try:
            Thread(target=_fill_staging_warm_once, name="rakan-rph-archive-warm", daemon=True).start()
            launched = True
        except RuntimeError:
            _warm_retry_at = monotonic() + _WARM_FAILURE_BACKOFF
            _LOG.warning("RAKAN_RPH_WARM_START_UNAVAILABLE")
            return _reply(503, headers={"Retry-After": str(int(_WARM_FAILURE_BACKOFF))})
        return _reply(503, headers={"Retry-After": str(_WARM_RETRY_AFTER)})
    finally:
        if not launched:
            _LOCK.release()


@bp.route("/internal/rakan-rph/<alias>/<digest>", methods=["GET","POST","OPTIONS"], provide_automatic_options=False)
def archive(alias, digest):
    if not _admit(os.environ, request, alias, digest):
        return _reply(404)
    if _staging_warm_enabled(os.environ):
        return _staging_warm_response()
    if not _LOCK.acquire(blocking=False):
        return _reply(503, headers={"Retry-After": "8"})
    trace = {"phase": "start", "bytes": 0, "attempts": 0}
    started = monotonic()
    tracing = _TRACE.set(trace)
    try:
        data = _archive()
    except Exception as exc:
        _LOG.warning("RAKAN_RPH_RELAY_UNAVAILABLE phase=%s elapsed_ms=%d bytes=%d drive_attempts=%d class=%s",
                     trace["phase"], int((monotonic() - started) * 1000), trace["bytes"], trace["attempts"], type(exc).__name__)
        return _reply(503, headers={"Retry-After": "8"})
    finally:
        _TRACE.reset(tracing)
        _LOCK.release()
    _LOG.info("RAKAN_RPH_RELAY_READY elapsed_ms=%d bytes=%d drive_attempts=%d", int((monotonic() - started) * 1000), len(data), trace["attempts"])
    return _reply(200, data, {"Content-Length": str(_SIZE), "X-Verified-Sha256": _SHA})


# Restricted owner pilot: one archive, separate key, bounded volatile RAM only.
_PILOT_ALIAS = "rph-biasa-23"
_PILOT_DRIVE_ID = re.compile(r"[A-Za-z0-9_-]{20,100}\Z")
_PILOT_SIZE = 2693071
_PILOT_SHA = "b8da1208ec9316971528c01477c01572691b063381bf9c485de296fe36014cf6"
_PILOT_LOCK = Lock()
_pilot_ready = None
_pilot_retry_at = 0.0
_PILOT_TTL = 180.0
_PILOT_BACKOFF = 60.0

def _pilot_fill_once(archive_file):
    global _pilot_ready, _pilot_retry_at
    trace = {"phase": "start", "bytes": 0, "attempts": 0, "cache_mode": True}
    token = _TRACE.set(trace)
    started = monotonic()
    try:
        data = _archive(chunks=lambda remaining: _drive_chunks(
            remaining, archive_file=archive_file, archive_size=_PILOT_SIZE),
            expected_size=_PILOT_SIZE, expected_sha=_PILOT_SHA, budget=64.0)
        if (os.environ.get("CIKGULAJU_RAKAN_CANARY_RELAY_ENABLED") == "yes"
                and os.environ.get("CIKGULAJU_RAKAN_CANARY_FILE_ID") == archive_file):
            _pilot_ready = (monotonic()+_PILOT_TTL, archive_file, data)
            _LOG.info("rakan_owner_reader_canary verified bytes=%d elapsed_ms=%d", len(data), int((monotonic()-started)*1000))
    except Exception as exc:
        _pilot_ready = None
        _pilot_retry_at = monotonic()+_PILOT_BACKOFF
        _LOG.warning("rakan_owner_reader_canary failed phase=%s kind=%s bytes=%d elapsed_ms=%d",
                     trace["phase"], type(exc).__name__, trace["bytes"], int((monotonic()-started)*1000))
    finally:
        _TRACE.reset(token)
        _PILOT_LOCK.release()

@bp.route("/internal/rakan-rph-canary/<alias>/<digest>", methods=["GET", "POST", "OPTIONS"], provide_automatic_options=False)
def owner_reader_canary(alias, digest):
    env = os.environ
    key = env.get("CIKGULAJU_RAKAN_CANARY_RELAY_KEY", "")
    auth = _BEARER.fullmatch(request.headers.get("Authorization", ""))
    archive_file = env.get("CIKGULAJU_RAKAN_CANARY_FILE_ID", "")
    other = ("CIKGULAJU_BRIGHT_SALE_RELAY_KEY", "CIKGULAJU_BRIGHT_DRIVE_RELAY_KEY",
             "CIKGULAJU_D1_AUTH_APP_SECRET", "CIKGULAJU_RAKAN_RPH_RELAY_KEY",
             "CIKGULAJU_BACKUP_BRIDGE_SECRET")
    if not (env.get("RENDER_SERVICE_NAME") == _PINNED_SERVICES["staging"]
            and env.get("CIKGULAJU_RAKAN_CANARY_RELAY_ENABLED") == "yes"
            and request.method == "POST" and not request.query_string
            and not request.headers.get("Transfer-Encoding") and not request.headers.get("Range")
            and request.content_length in (None, 0)
            and alias == _PILOT_ALIAS and digest == _PILOT_SHA and _PILOT_DRIVE_ID.fullmatch(archive_file)
            and _HEX.fullmatch(key) and auth and hmac.compare_digest(auth[1], key)
            and not any(hmac.compare_digest(key, v) for name in other
                        if _HEX.fullmatch(v := env.get(name, "")))):
        return _reply(404)
    global _pilot_ready
    now = monotonic()
    ready = _pilot_ready
    if ready is not None and now < ready[0] and archive_file == ready[1]:
        return _reply(200, ready[2], {"Content-Disposition": 'attachment; filename="RPH-Pendidikan-Islam-Jawi-PPKI-Tahun-3-4.zip"',
                                     "Content-Length": str(_PILOT_SIZE), "X-Verified-Sha256": _PILOT_SHA})
    _pilot_ready = None
    if now < _pilot_retry_at or not _PILOT_LOCK.acquire(blocking=False):
        return _reply(503, headers={"Retry-After": "12"})
    try:
        Thread(target=_pilot_fill_once, args=(archive_file,), daemon=True).start()
    except Exception:
        _PILOT_LOCK.release()
        return _reply(503, headers={"Retry-After": "12"})
    return _reply(503, headers={"Retry-After": "12"})
