"""Isolated WSGI entry point for operator-only synthetic sign-in tests."""
import os
import re
import secrets
from urllib.parse import urlsplit

from werkzeug.datastructures import Authorization
from werkzeug.wrappers import Request, Response

from web_d1_pilot import create_d1_pilot

TOKEN = re.compile(r"[a-f0-9]{64}\Z")
PROTECTED_HEADERS = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"}

def create_isolated_preview_from_env(environ=None):
    settings = os.environ if environ is None else environ
    if settings.get("CIKGULAJU_PILOT_MODE") != "synthetic-preview":
        raise RuntimeError("Synthetic preview is not enabled")
    origin = settings.get("CIKGULAJU_PILOT_ORIGIN", "")
    broker = settings.get("CIKGULAJU_PILOT_BROKER_ORIGIN", "")
    broker_key = settings.get("PILOT_BROKER_SECRET", "")
    operator_key = settings.get("CIKGULAJU_PILOT_OPERATOR_SECRET", "")
    if not (TOKEN.fullmatch(broker_key) and TOKEN.fullmatch(operator_key)):
        raise RuntimeError("Separate test-only keys are required")
    if secrets.compare_digest(broker_key, operator_key):
        raise RuntimeError("Preview and broker keys must differ")
    app = create_d1_pilot(origin, broker, broker_key, remote_preview=True,
                          remote_preview_broker_origin=broker)
    expected_host = urlsplit(origin).netloc

    def gated(environ, start_response):
        req = Request(environ)
        # The hosting proxy must establish HTTPS and preserve the configured Host.
        # Client-supplied forwarding headers do not override either check.
        if not req.is_secure or req.host != expected_host:
            return Response(status=404, headers=PROTECTED_HEADERS)(environ, start_response)
        auth = Authorization.from_header(req.headers.get("Authorization"))
        password = (auth.password or "") if auth and auth.type == "basic" else ""
        if not (auth and auth.type == "basic" and auth.username == "pilot"
                and TOKEN.fullmatch(password) and secrets.compare_digest(password, operator_key)):
            headers = {**PROTECTED_HEADERS, "WWW-Authenticate": 'Basic realm="Synthetic preview"'}
            return Response(status=401, headers=headers)(environ, start_response)
        # Do not propagate the outer test credential to application handlers.
        cleaned = {k: v for k, v in environ.items() if k != "HTTP_AUTHORIZATION"}
        def protect(status, headers, exc_info=None):
            return start_response(status, [*headers, ("X-Robots-Tag", "noindex, nofollow")], exc_info)
        return app(cleaned, protect)

    return gated
