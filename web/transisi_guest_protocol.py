"""Purpose-bound capabilities and transactional mail for Transisi guest checkout."""
import base64
import hmac
import re
import time
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from uuid import UUID

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\Z")
LIFETIMES = {"verify": 1800, "order": 7 * 86400, "download": 7 * 86400}
ISSUE = re.compile(r"[0-9a-f]{32}\Z")
PRODUCT = "transisi-zip-sk-2027"


def normalize_email(email):
    email = email.strip()
    local, _, domain = email.rpartition("@")
    if (len(email) > 254 or len(local) > 64 or not EMAIL.fullmatch(email)
            or local.startswith(".") or local.endswith(".") or ".." in local
            or any(part.startswith("-") or part.endswith("-") or len(part) > 63
                   for part in domain.split("."))):
        raise ValueError("Alamat e-mel tidak sah")
    return local + "@" + domain.lower()


def _tag(secret, purpose, order_id, revision, expiry):
    payload = f"guest/v1|{PRODUCT}|{purpose}|{order_id.hex}|{revision}|{expiry}".encode("ascii")
    digest = hmac.digest(secret, payload, "sha256")
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def signed_token(secret, purpose, order_id, revision, issued_at):
    if len(secret) < 32 or not ISSUE.fullmatch(revision):
        raise ValueError("Unsafe token settings")
    order_id = UUID(str(order_id))
    expiry = int(issued_at) + LIFETIMES[purpose]
    return f"{order_id.hex}.{revision}.{expiry}.{_tag(secret, purpose, order_id, revision, expiry)}"


def read_token(secret, purpose, token, *, now=None):
    if len(secret) < 32 or len(token) > 125:
        raise ValueError("Invalid token")
    match = re.fullmatch(r"([a-f0-9]{32})\.([a-f0-9]{32})\.([0-9]{1,11})\.([A-Za-z0-9_-]{43})", token)
    if not match:
        raise ValueError("Invalid token")
    order_id, revision, expiry, tag = match.groups()
    order_id, expiry = UUID(hex=order_id), int(expiry)
    now = int(time.time() if now is None else now)
    if (not now <= expiry <= now + LIFETIMES[purpose]
            or not hmac.compare_digest(tag, _tag(secret, purpose, order_id, revision, expiry))):
        raise ValueError("Expired or invalid token")
    return order_id, revision


def rate_key(secret, purpose, value):
    return hmac.digest(secret, f"rate/v1|{purpose}|{value}".encode(), "sha256").hex()


def deliver(app_password, sender, recipient, *, kind, order_id, revision, url, smtp_factory=None):
    sender, recipient = normalize_email(sender), normalize_email(recipient)
    if not sender.lower().endswith("@gmail.com") or not re.fullmatch(r"[A-Za-z0-9]{16}", app_password):
        raise ValueError("Dedicated Gmail account is not configured")
    if not re.fullmatch(r"[a-f0-9]{32}", revision) or kind not in ("verify", "download"):
        raise ValueError("Invalid mail intent")
    if not url.startswith("https://cikgulaju-web.onrender.com/transisi-tahun-1/beli/"):
        raise ValueError("Unexpected mail URL")
    subject = ("Sahkan e-mel untuk pesanan Transisi Tahun 1" if kind == "verify"
               else "Bayaran disahkan: Muat turun Modul Transisi Tahun 1")
    action = "Sahkan e-mel" if kind == "verify" else "Muat Turun ZIP"
    message = EmailMessage()
    message["From"] = formataddr(("CikguLaju", sender))
    message["To"] = recipient
    message["Subject"] = subject
    message["Message-ID"] = f"<transisi-{kind}.{UUID(str(order_id)).hex}.{revision}@gmail.com>"
    message.set_content(f"{subject}\n\n{action}: {url}\n\nAbaikan jika anda tidak membuat pesanan ini.")
    message.add_alternative(
        f'<p>{escape(subject)}</p><p><a href="{escape(url, quote=True)}">{action}</a></p>'
        '<p>Abaikan jika anda tidak membuat pesanan ini.</p>', subtype="html")
    # A successful DATA command confirms acceptance. Do not retry merely because
    # quitting the SMTP connection fails after that acknowledgement.
    factory = smtp_factory or smtplib.SMTP_SSL
    connection = None
    try:
        connection = factory(SMTP_HOST, SMTP_PORT, timeout=10, context=ssl.create_default_context())
        connection.login(sender, app_password)
        refused = connection.send_message(message, from_addr=sender, to_addrs=[recipient])
        if refused:
            raise OSError("Mail submission was not accepted")
    except smtplib.SMTPException:
        raise OSError("Gmail did not confirm mail submission") from None
    finally:
        if connection is not None:
            try:
                connection.close()
            except OSError:
                pass
