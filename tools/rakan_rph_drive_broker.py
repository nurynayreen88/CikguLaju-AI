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
_FULL_ALIAS = "sk-kp2027-bi-t1-set"
_FULL_FILE = "15gnKMGYjCrIhH-6PhLlpEI6T680eLMzh"
_FULL_SIZE = 42_697_028
_FULL_SHA = "bd59a73235cf06c659ffd133bce87d4088cd74148d436b67b92c78a8c4161b3d"
_FULL_LOCK = Lock()
_full_verified = None
_full_retry_at = 0.0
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


def _admit(env, req, alias, digest, *, pin_alias=_ALIAS, pin_sha=_SHA):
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
            and alias == pin_alias and digest == pin_sha and _HEX.fullmatch(key) and auth
            and not any(hmac.compare_digest(key, v) for name in other_scope
                        if _HEX.fullmatch(v := env.get(name, "")))
            and hmac.compare_digest(auth[1], key))


def _drive_chunks(remaining, *, archive_file=_FILE, archive_size=_SIZE):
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
                                stream=True, timeout=_timeouts(remaining, _WARM_DRIVE_READ_TIMEOUT if warming else _DRIVE_READ_TIMEOUT,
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


def _archive(chunks=None, timer=monotonic, *, expected_size=_SIZE, expected_sha=_SHA):
    chunks = _drive_chunks if chunks is None else chunks
    deadline = timer() + (_WARM_BUDGET if _cache_mode() else _BUDGET)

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


_CATALOGUE_PIN_FILE = Path("/etc/secrets/cikgulaju-rakan-catalogue-pins.json")
_CATALOGUE_ALIAS = re.compile(r"(?:rph-biasa-(?:0[1-9]|[12][0-9]|3[01])|sk-kssr-bm-t2-batch61-110)\Z")
_DRIVE_ID = re.compile(r"[A-Za-z0-9_-]{16,100}\Z")
_CATALOGUE_MAX_BYTES = 24 * 1024 * 1024


def _catalogue_verified_row(env, alias, digest):
    # Operator mounts only pins allowed to use the dedicated reader. No Drive ID in requests.
    if (env.get("CIKGULAJU_RAKAN_CATALOGUE_RELAY_ENABLED") != "yes"
            or not _CATALOGUE_ALIAS.fullmatch(alias) or not _HEX.fullmatch(digest)):
        return None
    try:
        with _CATALOGUE_PIN_FILE.open("rb") as f:
            raw = f.read(24577)
        if not raw or len(raw) > 24576:
            return None
        def reject_duplicates(pairs):
            d = dict(pairs)
            if len(d) != len(pairs):
                raise ValueError("duplicate registry key")
            return d
        registry = json.loads(raw, object_pairs_hook=reject_duplicates)
        if not isinstance(registry, dict) or len(registry) > 32:
            return None
        row = registry.get(alias)
        if (not isinstance(row, dict) or set(row) != {"file", "sha256", "bytes"}
                or not isinstance(row.get("file"), str) or not _DRIVE_ID.fullmatch(row["file"])
                or not isinstance(row.get("sha256"), str) or not _HEX.fullmatch(row["sha256"])
                or not hmac.compare_digest(digest, row["sha256"])
                or type(row["bytes"]) is not int or not 1 <= row["bytes"] <= _CATALOGUE_MAX_BYTES):
            return None
        return row
    except (OSError, ValueError, TypeError):
        return None


def _catalogue_reply(alias, digest):
    if not _admit(os.environ, request, alias, digest, pin_alias=alias, pin_sha=digest):
        return _reply(404)
    row = _catalogue_verified_row(os.environ, alias, digest)
    if not row:
        return _reply(404)
    if not _LOCK.acquire(blocking=False):
        return _reply(503, headers={"Retry-After":"8"})
    trace = _TRACE.set({"phase":"start", "bytes":0, "attempts":0})
    try:
        data = _archive(lambda time_left: _drive_chunks(time_left,
                         archive_file=row["file"], archive_size=row["bytes"]),
                         expected_sha=digest, expected_size=row["bytes"])
        return _reply(200, data, {"Content-Length":str(row["bytes"]), "X-Verified-Sha256":digest})
    except Exception:
        return _reply(503, headers={"Retry-After":"8"})
    finally:
        _TRACE.reset(trace)
        _LOCK.release()


@bp.route("/internal/rakan-rph/<alias>/<digest>", methods=["GET","POST","OPTIONS"], provide_automatic_options=False)
def archive(alias, digest):
    if _CATALOGUE_ALIAS.fullmatch(alias):
        return _catalogue_reply(alias, digest)
    if alias == _FULL_ALIAS and digest == _FULL_SHA:
        if not _admit(os.environ, request, alias, digest, pin_alias=_FULL_ALIAS, pin_sha=_FULL_SHA):
            return _reply(404)
        if not _staging_warm_enabled(os.environ):
            return _reply(503, headers={"Retry-After": "12"})
        return _full_warm_response()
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


def _fill_full_archive():
    global _full_verified, _full_retry_at
    trace = {"phase": "start", "bytes": 0, "attempts": 0, "cache_mode": True}
    tracing = _TRACE.set(trace)
    try:
        body = _archive(lambda time_left: _drive_chunks(
            time_left, archive_file=_FULL_FILE, archive_size=_FULL_SIZE),
            expected_size=_FULL_SIZE, expected_sha=_FULL_SHA)
        _full_verified = (monotonic() + _WARM_TTL, body)
        _full_retry_at = 0.0
        _LOG.info("RAKAN_BRIGHT_FULL_WARM_READY bytes=%d", len(body))
    except Exception as exc:
        _full_verified = None
        _full_retry_at = monotonic() + _WARM_FAILURE_BACKOFF
        _LOG.warning("RAKAN_BRIGHT_FULL_WARM_UNAVAILABLE phase=%s bytes=%d class=%s",
                     trace["phase"], trace["bytes"], type(exc).__name__)
    finally:
        _TRACE.reset(tracing)
        _FULL_LOCK.release()


def _full_warm_response():
    global _full_verified, _full_retry_at

    def ready(v, now):
        return v is not None and v[0] > now

    def send(v):
        return _reply(200, v[1], {"Content-Length": str(_FULL_SIZE),
                                 "X-Verified-Sha256": _FULL_SHA})

    def pending(seconds):
        return _reply(503, headers={"Retry-After": str(seconds)})

    cached = _full_verified
    if ready(cached, monotonic()):
        return send(cached)
    if not _FULL_LOCK.acquire(blocking=False):
        return pending(_WARM_RETRY_AFTER)
    launched = False
    try:
        now = monotonic()
        cached = _full_verified
        if ready(cached, now):
            return send(cached)
        _full_verified = None
        if _full_retry_at > now:
            return pending(max(1, int(_full_retry_at - now + .999)))
        try:
            Thread(target=_fill_full_archive, name="rakan-bright-full-warm", daemon=True).start()
            launched = True
        except RuntimeError:
            _full_retry_at = now + _WARM_FAILURE_BACKOFF
            return pending(int(_WARM_FAILURE_BACKOFF))
        return pending(_WARM_RETRY_AFTER)
    finally:
        if not launched:
            _FULL_LOCK.release()

