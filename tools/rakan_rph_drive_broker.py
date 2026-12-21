"""Exact read-only Drive relay for the Rakan RPH catalogue. OFF by default.
No preloader, thread, cache, or writes. Not a public file endpoint.
"""
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
import re
from threading import Lock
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
_BUDGET = 17
_IO = 4
_PINNED_SERVICES = {"staging": "cikgulaju-web-v1-api-test", "production": "cikgulaju-web"}
_HEX = re.compile(r"[a-f0-9]{64}\Z")
_BEARER = re.compile(r"Bearer ([a-f0-9]{64})\Z")
_LOCK = Lock()
_LOG = logging.getLogger("gunicorn.error")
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


def _drive_chunks(remaining):
    # Imports run only on verified demand, inside the serving WSGI worker. Nothing imports in a background thread.
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    import requests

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
        kwargs.update(timeout=remaining(), allow_redirects=False)
        reply = transport(url, method=method, body=body, headers=headers, **kwargs)
        if reply.status != 200:
            raise ValueError("OAuth response")
        return reply

    cred.refresh(auth)
    if not cred.valid or not isinstance(cred.token, str) or not cred.token:
        raise ValueError("reader token")
    timeout = remaining()
    with requests.get(_DRIVE + _FILE, params={"alt": "media"},
                      headers={"Authorization": "Bearer " + cred.token, "Accept-Encoding": "identity"},
                      stream=True, timeout=(timeout, timeout), allow_redirects=False) as src:
        if src.status_code != 200 or src.headers.get("Content-Encoding", "identity").lower() != "identity":
            raise ValueError("Drive response")
        reported = src.headers.get("Content-Length")
        if reported is not None and reported != str(_SIZE):
            raise ValueError("upstream size")
        for block in src.iter_content(262144):
            remaining()
            if block:
                yield block


def _archive(chunks=None, timer=monotonic):
    chunks = _drive_chunks if chunks is None else chunks
    deadline = timer() + _BUDGET

    def remaining():
        seconds = deadline - timer()
        if seconds <= 0:
            raise TimeoutError("archive deadline")
        return min(_IO, seconds)

    remaining()
    total = bytearray()
    digest = hashlib.sha256()
    for block in chunks(remaining):
        remaining()
        if not isinstance(block, bytes) or len(total) + len(block) > _SIZE:
            raise ValueError("archive size")
        digest.update(block)
        total.extend(block)
    remaining()
    if len(total) != _SIZE or not hmac.compare_digest(digest.hexdigest(), _SHA):
        raise ValueError("archive verification")
    return bytes(total)


@bp.route("/internal/rakan-rph/<alias>/<digest>", methods=["GET","POST","OPTIONS"], provide_automatic_options=False)
def archive(alias, digest):
    if not _admit(os.environ, request, alias, digest):
        return _reply(404)
    if not _LOCK.acquire(blocking=False):
        return _reply(503, headers={"Retry-After": "8"})
    try:
        data = _archive()
    except Exception as exc:
        _LOG.warning("RAKAN_RPH_RELAY_UNAVAILABLE class=%s", type(exc).__name__)
        return _reply(503, headers={"Retry-After": "8"})
    finally:
        _LOCK.release()
    return _reply(200, data, {"Content-Length": str(_SIZE), "X-Verified-Sha256": _SHA})
