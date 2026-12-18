"""Opt-in, staging-only integrity probe; no HTTP routes or artifact logging."""
import hashlib
import json
import logging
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


def _probe():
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
        phase = "integrity"
        if count != size or digest.hexdigest() != sha:
            raise ValueError("Integrity mismatch")
        _LOG.info("DRIVE_STORAGE_CANARY_PASS sha_match=true length_match=true")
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


def start():
    if enabled(os.environ):
        Thread(target=_probe, name="drive-storage-canary", daemon=True).start()
