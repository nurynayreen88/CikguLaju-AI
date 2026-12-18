"""Receive a saved Sejarah suggestion from the authenticated public Site."""
import hmac
import json
import os
import re
from urllib.error import URLError
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener

from flask import Blueprint, request

bp = Blueprint("history_suggestions_relay", __name__)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def send_to_transisi_admin(text):
    from web.admin_usage_web import allowed_admin_ids

    # Match the existing Transisi receipt/chat destination, without changing its code.
    admins = sorted(i for i in allowed_admin_ids() if type(i) is int and 0 < i < 10**18)
    token = os.environ.get("CIKGULAJU_WEB_BOT_TOKEN", "")
    if not admins or not re.fullmatch(r"[0-9]{5,15}:[A-Za-z0-9_-]{20,}", token):
        return False
    chat_id = str(admins[0])
    opener = build_opener(HTTPSHandler(), NoRedirect())

    def telegram(method, **data):
        req = Request(
            "https://api.telegram.org/bot" + token + "/" + method,
            data=json.dumps(data).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json"},
        )
        with opener.open(req, timeout=2.5) as response:
            if response.status != 200:
                return {}
            obj = json.loads(response.read(65536))
        if isinstance(obj, dict) and obj.get("ok") is True and isinstance(obj.get("result"), dict):
            return obj["result"]
        return {}

    try:
        chat = telegram("getChat", chat_id=chat_id)
        if chat.get("type") != "private" or str(chat.get("id")) != chat_id:
            return False
        sent = telegram("sendMessage", chat_id=chat_id, text=text,
                        link_preview_options={"is_disabled": True}, protect_content=True)
        return (type(sent.get("message_id")) is int
                and sent.get("chat", {}).get("type") == "private"
                and str(sent.get("chat", {}).get("id")) == chat_id)
    except (URLError, OSError, ValueError, TypeError, AttributeError):
        return False


@bp.post("/internal/nota-sejarah/cadangan")
def notify_history_suggestion():
    key = os.environ.get("CIKGULAJU_HISTORY_SUGGESTIONS_RELAY_SECRET", "")
    authorization = request.headers.get("Authorization", "")
    if not re.fullmatch(r"[a-f0-9]{64}", key) or not hmac.compare_digest(
        authorization.encode("utf-8"), ("Bearer " + key).encode("ascii")
    ):
        return "", 404
    if request.mimetype != "application/json" or (request.content_length or 0) > 4096:
        return "", 400
    try:
        raw = request.stream.read(4097)
        if len(raw) > 4096:
            return "", 400
        obj = json.loads(raw)
        if not isinstance(obj, dict) or set(obj) != {"message"}:
            return "", 400
        msg = obj["message"]
        if not isinstance(msg, str):
            return "", 400
        msg = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", msg).strip()
        if not 5 <= len(msg) <= 500:
            return "", 400
        msg.encode("utf-8")
    except (ValueError, UnicodeError):
        return "", 400
    if not send_to_transisi_admin("Cadangan baharu · Nota Ringkas Sejarah\n\n" + msg):
        return "", 502
    return "", 204
