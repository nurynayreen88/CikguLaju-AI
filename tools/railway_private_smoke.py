"""Private-only, credential-free smoke harness. Never the production entrypoint.

Imports the actual Web WSGI app after refusing copied production credentials
or release flags. Only read-only probe paths are exposed; deliberately does
not test account ownership, payments, document downloads or the new origin.
"""
import json
import os

MARKER = "CIKGULAJU_RAILWAY_SMOKE_ONLY"
DENY_PREFIXES = (
    "CIKGULAJU_", "SUPABASE_", "GOOGLE_", "TELEGRAM_", "DRIVE_",
    "DATABASE_", "AWS_", "RENDER_", "STRIPE_", "PAYMENT_",
)
DENY_KEYS = {"DATABASE_URL", "PIP_REQUIREMENT", "WEBHOOK_SECRET",
             "BOT_TOKEN", "API_KEY", "SESSION_SECRET"}
SAFE_PATHS = frozenset({
    "/", "/healthz", "/readyz", "/health", "/api/auth/capabilities",
    "/api/auth/telegram/session", "/assets/cikgulaju-logo.svg",
})


def check_isolated(environ):
    if environ.get(MARKER) != "1":
        raise RuntimeError("Explicit private smoke marker required")
    if any(
        value and key != MARKER
        and (key in DENY_KEYS or key.startswith(DENY_PREFIXES))
        for key, value in environ.items()
    ):
        # No secret names or values are logged on failure.
        raise RuntimeError("Production settings are not permitted in smoke mode")


def restrict(application):
    def wrapped(environ, start_response):
        if (environ.get("REQUEST_METHOD") not in ("GET", "HEAD")
                or environ.get("PATH_INFO") not in SAFE_PATHS
                or environ.get("QUERY_STRING")):
            raw = json.dumps({"error": "private smoke route unavailable"}).encode()
            start_response("403 Forbidden", [
                ("Content-Type", "application/json"),
                ("Content-Length", str(len(raw))),
                ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"),
            ])
            return [] if environ.get("REQUEST_METHOD") == "HEAD" else [raw]
        # Never pass an accidentally forwarded live session/authorization.
        clean = environ.copy()
        clean.pop("HTTP_COOKIE", None)
        clean.pop("HTTP_AUTHORIZATION", None)
        return application(clean, start_response)
    return wrapped


def create_app():
    check_isolated(os.environ)
    from tools.run_web_production import app
    return restrict(app)
