"""Signed, order-scoped link for Transisi buyers; no email or user account."""
import base64
import hmac
import re
import time
from uuid import UUID

SECONDS = 30 * 86400
PRODUCT = "transisi-zip-sk-2027"


def _tag(secret, order_id, revision, expiry):
    payload = f"guest-link/v2|{PRODUCT}|{order_id.hex}|{revision}|{expiry}".encode("ascii")
    digest = hmac.digest(secret, payload, "sha256")
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def signed_token(secret, order_id, revision, issued_at):
    if len(secret) < 32 or not re.fullmatch(r"[0-9a-f]{32}", revision):
        raise ValueError("Unsafe token settings")
    order_id, expiry = UUID(str(order_id)), int(issued_at) + SECONDS
    return f"{order_id.hex}.{revision}.{expiry}.{_tag(secret, order_id, revision, expiry)}"


def read_token(secret, token, *, now=None):
    if len(secret) < 32 or len(token) > 125:
        raise ValueError("Invalid token")
    match = re.fullmatch(r"([a-f0-9]{32})\.([a-f0-9]{32})\.([0-9]{1,11})\.([A-Za-z0-9_-]{43})", token)
    if not match:
        raise ValueError("Invalid token")
    order_id, revision, expiry, tag = match.groups()
    order_id, expiry = UUID(hex=order_id), int(expiry)
    now = int(time.time() if now is None else now)
    if (not now <= expiry <= now + SECONDS
            or not hmac.compare_digest(tag, _tag(secret, order_id, revision, expiry))):
        raise ValueError("Expired or invalid token")
    return order_id, revision


def rate_key(secret, value, day):
    return hmac.digest(secret, f"rate/v2|{day}|{value}".encode(), "sha256").hex()
