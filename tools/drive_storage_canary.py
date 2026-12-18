"""Opt-in, staging-only integrity probe; no HTTP routes or artifact logging."""
import hashlib
import json
import logging
from io import BytesIO
import os
import re
from pathlib import Path
from threading import Thread
from time import monotonic

_LOG = logging.getLogger("gunicorn.error")
_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
_TOKEN_HOST = "https://oauth2.googleapis.com/token"
_ARCHIVE_ROOT = "https://www.googleapis.com/drive/v3/files/"
_KEY_PATH = "/etc/secrets/cikgulaju-drive-reader.json"
_MAX = 8 * 1024 * 1024


def enabled(env):
    return (env.get("RENDER_SERVICE_NAME") == "cikgulaju-web-v1-api-test"
            and env.get("CIKGULAJU_DRIVE_CANARY") == "1")


def _fetch_archive():
    phase = "config"
    try:
        import requests
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account

        reader = os.environ["CIKGULAJU_DRIVE_READER_EMAIL"]
        key = os.environ["CIKGULAJU_DRIVE_CANARY_FILE"]
        sha = os.environ["CIKGULAJU_DRIVE_CANARY_SHA256"]
        size = int(os.environ["CIKGULAJU_DRIVE_CANARY_SIZE"])
        if (not re.fullmatch(r"[A-Za-z0-9_-]{18,128}", key)
                or not re.fullmatch(r"[a-f0-9]{64}", sha) or not 0 < size <= _MAX
                or not re.fullmatch(r"[a-z0-9-]+@[a-z0-9-]+\.iam\.gserviceaccount\.com", reader)):
            raise ValueError("Invalid probe config")
        phase = "reader"
        with Path(_KEY_PATH).open("rb") as handle:
            raw = handle.read(16385)
        if not 1 <= len(raw) <= 16384:
            raise ValueError("Invalid credential file size")
        info = json.loads(raw)
        if (info.get("type") != "service_account" or info.get("client_email") != reader
                or info.get("token_uri") != _TOKEN_HOST
                or info.get("universe_domain", "googleapis.com") != "googleapis.com"):
            raise ValueError("Invalid reader identity")
        cred = service_account.Credentials.from_service_account_info(info, scopes=[_SCOPE])
        phase = "auth"
        transport = Request()
        def bound_request(url, method="GET", body=None, headers=None, **kwargs):
            if url != _TOKEN_HOST or method != "POST":
                raise ValueError("Unexpected token request")
            kwargs["timeout"] = 9
            kwargs["allow_redirects"] = False
            return transport(url, method=method, body=body, headers=headers, **kwargs)
        cred.refresh(bound_request)
        if not cred.valid:
            raise ValueError("No valid reader token")
        phase = "drive"
        deadline = monotonic() + 60
        digest = hashlib.sha256()
        archive = bytearray()
        count = 0
        with requests.get(_ARCHIVE_ROOT + key, params={"alt":"media"},
                          headers={"Authorization":"Bearer " + cred.token,
                                   "Accept-Encoding":"identity"},
                          stream=True, timeout=(10, 25), allow_redirects=False) as response:
            if response.status_code != 200:
                _LOG.warning("DRIVE_STORAGE_CANARY_FAIL phase=drive status=%d", response.status_code)
                return
            for block in response.iter_content(262144):
                count += len(block)
                if count > size:
                    _LOG.warning("DRIVE_STORAGE_CANARY_FAIL phase=drive reason=size_bound")
                    return
                if monotonic() > deadline:
                    _LOG.warning("DRIVE_STORAGE_CANARY_FAIL phase=drive reason=time_bound")
                    return
                digest.update(block)
                archive.extend(block)
        phase = "integrity"
        if count != size or digest.hexdigest() != sha:
            raise ValueError("Integrity mismatch")
        return bytes(archive)
    except Exception as exc:
        reason = "other"
        if phase == "drive":
            if isinstance(exc, requests.exceptions.Timeout):
                reason = "timeout"
            elif isinstance(exc, requests.exceptions.SSLError):
                reason = "tls"
            elif isinstance(exc, requests.exceptions.ProxyError):
                reason = "proxy"
            elif isinstance(exc, requests.exceptions.ConnectionError):
                reason = "connection"
            elif isinstance(exc, requests.exceptions.ChunkedEncodingError):
                reason = "stream"
        _LOG.warning("DRIVE_STORAGE_CANARY_FAIL phase=%s reason=%s", phase, reason)



def _verify_download(fetch):
    """Exercise the HTTP response privately: synthetic sessions/orders, real reader."""
    from flask import Flask, abort, request, send_file, session
    from uuid import UUID

    probe_app = Flask("private_drive_download_test")
    probe_app.secret_key = os.urandom(32)
    order_id = UUID("00000000-0000-4000-8000-000000000011")
    origin = "https://pilot.invalid"
    selection = "math2"
    counters = {"lookups": 0, "reads": 0}
    orders = {}

    @probe_app.after_request
    def private(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @probe_app.post("/pilot/pesanan/<uuid:oid>/muat-turun")
    def download(oid):
        if request.headers.get("Origin") != origin:
            abort(403)
        buyer = session.get("uid")
        if type(buyer) is not int or buyer < 1:
            abort(401)
        counters["lookups"] += 1
        row = orders.get((oid, buyer))
        if row is None or row[0] != buyer or row[1] != selection:
            abort(404)
        if row[2] != "approved" or row[3] != 500:
            abort(403)
        counters["reads"] += 1
        payload = fetch()
        if payload is None:
            abort(503)
        return send_file(BytesIO(payload), mimetype="application/zip",
                         as_attachment=True, download_name="CikguLaju-RPH-Matematik-Tahun-2.zip",
                         conditional=False, etag=False, max_age=0)

    approved = (1, selection, "approved", 500)
    cases = (
        (None, origin, approved, 401, 0, 0),
        (2, origin, approved, 404, 1, 0),
        (1, origin, (1, selection, "pending", 500), 403, 1, 0),
        (1, origin, (1, selection, "approved", 499), 403, 1, 0),
        (1, origin, (1, "other", "approved", 500), 404, 1, 0),
        (1, "https://other.invalid", approved, 403, 0, 0),
        (1, origin, approved, 200, 1, 1),
    )
    url = "/pilot/pesanan/" + str(order_id) + "/muat-turun"
    for uid, source, order, expected, lookups, reads in cases:
        counters.update(lookups=0, reads=0)
        orders[(order_id, 1)] = order
        with probe_app.test_client() as client:
            if uid is not None:
                with client.session_transaction() as signed_session:
                    signed_session["uid"] = uid
            with client.post(url, headers={"Origin": source}) as response:
                if (response.status_code != expected
                        or counters != {"lookups": lookups, "reads": reads}
                        or response.headers.get("Cache-Control") != "private, no-store"
                        or response.headers.get("Location") is not None):
                    return False
                if expected == 200:
                    if (response.mimetype != "application/zip"
                            or not response.headers.get("Content-Disposition", "").startswith("attachment;")
                            or len(response.data) != int(os.environ["CIKGULAJU_DRIVE_CANARY_SIZE"])
                            or hashlib.sha256(response.data).hexdigest() != os.environ["CIKGULAJU_DRIVE_CANARY_SHA256"]):
                        return False
    return True


def _probe():
    if os.environ.get("CIKGULAJU_DRIVE_DOWNLOAD_PROBE") == "1":
        try:
            if _verify_download(_fetch_archive):
                _LOG.info("DRIVE_DOWNLOAD_PROBE_PASS signed_fixture=true denied=6 sha_match=true length_match=true")
            else:
                _LOG.warning("DRIVE_DOWNLOAD_PROBE_FAIL")
        except Exception:
            _LOG.warning("DRIVE_DOWNLOAD_PROBE_FAIL")
    elif _fetch_archive() is not None:
        _LOG.info("DRIVE_STORAGE_CANARY_PASS sha_match=true length_match=true")


def start():
    if enabled(os.environ):
        Thread(target=_probe, name="drive-storage-canary", daemon=True).start()

