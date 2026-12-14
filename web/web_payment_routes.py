"""CikguLaju Web payments backed by the SAME Telegram Supabase approval queue.

The server authenticates signed Telegram sessions, uses Telegram's configured
payment QR and plan catalog, and inserts a pending request ONLY AFTER receipt
bytes were accepted by Telegram. Admin review uses the shared Supabase payment transaction.

No anonymous user IDs, public Storage links, duplicate pending rows, automatic
approval, paywall bypass, or new database columns.
"""
import hashlib
import hmac
import json
import mimetypes
import os
import re
import uuid
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPSHandler
from flask import Blueprint, Response, jsonify, request, send_file

from web.teacher_profile_routes import _auth
from web.teacher_profile_store import ProfileUnavailable, NoRedirect

bp = Blueprint("cikgulaju_web_payments", __name__)
PRICE_SWITCH = datetime(2026, 12, 16, 16, tzinfo=timezone.utc)
LEGACY_PRICE = "20.00"
NEW_PRICE = "30.00"
EARLY_PROOF = "rakan_pembangun_rm20_sebelum"
NEW_PROOF = "rakan_pembangun_rm30"

def _web_price(now=None):
    return LEGACY_PRICE if (now or datetime.now(timezone.utc)) < PRICE_SWITCH else NEW_PRICE

def _price_payload(now=None):
    now = now or datetime.now(timezone.utc)
    return {"amount": _web_price(now), "switch_at": PRICE_SWITCH.isoformat(),
            "server_now": now.isoformat()}

@bp.get("/api/web/rakan-price")
def rakan_web_price():
    return jsonify(_price_payload())


@bp.get("/assets/rakan-countdown.js")
def rakan_web_countdown_asset():
    asset = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "rakan-countdown.js"
    return send_file(asset, mimetype="application/javascript", conditional=True)

MAX_RECEIPT = 4 * 1024 * 1024
MAX_REPLY = 32768
CONTENT_TYPES = {"application/pdf": ".pdf", "image/png": ".png",
                 "image/jpeg": ".jpg", "image/webp": ".webp"}
WEB_RECEIPT_BUCKET = "cikgulaju-payment-receipts"
WEB_RECEIPT_PATH = re.compile(r"receipts/[1-9][0-9]{0,18}/[0-9a-f]{32}\.(?:jpg|png|webp|pdf)\Z")


@bp.after_request
def private_response(resp):
    resp.headers["Cache-Control"] = "no-store, private"
    resp.headers["Vary"] = "Cookie"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _safe_host(value):
    parsed = urlsplit(value or "")
    if (parsed.scheme != "https" or not parsed.hostname or parsed.port is not None
            or parsed.username or parsed.password or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment):
        raise ProfileUnavailable("Sambungan bayaran tidak disahkan")
    return value.rstrip("/")


def _source(path, *, expect="json", opener=None):
    base = _safe_host(os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL", ""))
    token = os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN", "")
    if len(token) < 32:
        raise ProfileUnavailable("Sumber bayaran belum disambungkan")
    req = Request(base + path,
        headers={"Authorization": "Bearer " + token,
                 "Accept": "application/json" if expect == "json" else "image/*"},
        method="GET")
    try:
        with (opener or build_opener(HTTPSHandler(), NoRedirect())).open(req, timeout=12) as resp:
            if resp.status != 200:
                raise ProfileUnavailable("Sumber bayaran tidak tersedia")
            mime = resp.headers.get("Content-Type", "").split(";")[0].lower()
            length = 16384 if expect == "json" else 2 * 1024 * 1024
            data = resp.read(length + 1)
            if len(data) > length:
                raise ProfileUnavailable("Respons bayaran terlalu besar")
            if expect == "json":
                if mime != "application/json":
                    raise ProfileUnavailable("Jenis katalog bayaran tidak sah")
                return json.loads(data)
            if mime not in ("image/png", "image/jpeg"):
                raise ProfileUnavailable("Format QR tidak sah")
            if not data.startswith(b"\x89PNG\r\n\x1a\n") and not data.startswith(b"\xff\xd8\xff"):
                raise ProfileUnavailable("Fail QR tidak sah")
            return data, mime
    except (HTTPError, URLError, OSError, ValueError, TypeError):
        raise ProfileUnavailable("Sumber bayaran Telegram belum tersedia") from None


def validated_plans(catalog):
    if not isinstance(catalog, dict) or catalog.get("mode") != "manual_receipt_review":
        raise ProfileUnavailable("Katalog bayaran tidak disahkan")
    # A proof file_id is only readable by the bot that originally uploaded
    # the file. Refuse any Web payment if the widget bot is not the real
    # Telegram production bot that owns the QR/admin payment queue.
    web_token=os.environ.get("CIKGULAJU_WEB_BOT_TOKEN","")
    match=re.fullmatch(r"([0-9]{5,15}):[A-Za-z0-9_-]{20,}",web_token)
    if not match or catalog.get("telegram_bot_id") != match.group(1):
        raise ProfileUnavailable("Bot Web dan Telegram tidak sepadan")
    items = catalog.get("plans")
    if not isinstance(items, list) or len(items) != 1:
        raise ProfileUnavailable("Hanya satu pakej Rakan Pembangun ditawarkan")
    expected = {"rakan_pembangun": "20.00"}
    result = {}
    for entry in items:
        if (not isinstance(entry, dict) or entry.get("code") not in expected
                or entry.get("amount") != expected[entry.get("code")]
                or entry.get("code") in result):
            raise ProfileUnavailable("Pakej bayaran tidak sepadan dengan Telegram")
        result[entry["code"]] = {"code":entry["code"], "amount":entry["amount"],
                                  "label":str(entry.get("label") or "")[:90],
                                  "description":str(entry.get("description") or "")[:160]}
    if set(result) != set(expected):
        raise ProfileUnavailable("Pakej bayaran tidak lengkap")
    return result


def validated_rakan_status(catalog):
    """Only expose Telegram's verified one-decimal percentage, not capacity."""
    percent = catalog.get("progress_percentage") if isinstance(catalog, dict) else None
    open_enrollment = catalog.get("rakan_open") if isinstance(catalog, dict) else None
    if (not isinstance(percent, str) or not re.fullmatch(r"(?:[0-9]{1,2}\.[0-9]|100\.0)%", percent)
            or type(open_enrollment) is not bool):
        raise ProfileUnavailable("Peratus Rakan Pembangun belum dapat disahkan")
    value = float(percent[:-1])
    if (value < 0 or value > 100
            or (value == 100.0 and open_enrollment)):
        raise ProfileUnavailable("Status penyertaan tidak sepadan")
    return percent, open_enrollment


def _is_member(conf, uid):
    """Recheck the authenticated, paid lifetime entitlement before charging."""
    from web_v1_telegram_auth_routes import _lookup
    try:
        account = _lookup(conf, uid)
    except Exception:
        raise ProfileUnavailable("Status keahlian tidak dapat disemak") from None
    if not isinstance(account, dict) or account.get("telegram_user_id") != uid:
        raise ProfileUnavailable("Akaun berdaftar tidak dapat disahkan")
    return account.get("rakan_pembangun") is True


def _payment_rest(conf, method, *, query="", body=None, opener=None):
    base = _safe_host(conf["supabase_url"])
    token = conf["supabase_key"]
    if not isinstance(token, str) or len(token) < 20:
        raise ProfileUnavailable("Sambungan rekod bayaran tidak sah")
    url = base + "/rest/v1/bot_payment_requests"
    if query:
        url += "?" + query
    headers = {"apikey":token, "Accept":"application/json",
               "Content-Type":"application/json"}
    # Supabase sb_secret_ is an API key, not a JWT Bearer token.
    if not token.startswith("sb_secret_"):
        headers["Authorization"]="Bearer "+token
    if method == "POST":
        headers["Prefer"]="return=representation"
    payload=json.dumps(body,separators=(",",":"),ensure_ascii=False).encode("utf-8") if body is not None else None
    req=Request(url,data=payload,method=method,headers=headers)
    try:
        with (opener or build_opener(HTTPSHandler(),NoRedirect())).open(req,timeout=12) as resp:
            raw=resp.read(MAX_REPLY+1)
            if len(raw)>MAX_REPLY or resp.status not in (200,201):
                raise ProfileUnavailable("Rekod pembayaran tidak tersedia")
            rows=json.loads(raw)
            if not isinstance(rows,list):
                raise ProfileUnavailable("Rekod pembayaran tidak sah")
            return rows
    except HTTPError as exc:
        if exc.code in (409,412):
            raise PaymentConflict("Permohonan bayaran lain masih Pending") from None
        raise ProfileUnavailable("Rekod pembayaran tidak dapat dikemaskini") from None
    except (OSError,ValueError,TypeError):
        raise ProfileUnavailable("Sambungan rekod pembayaran tidak tersedia") from None



def _audit_payment(conf, uid, event_type):
    """Best-effort private payment funnel audit; never affects checkout."""
    if type(uid) is not int or uid <= 0 or event_type not in (
        "payment_opened", "qr_viewed", "receipt_started",
        "receipt_failed", "receipt_saved"):
        return
    try:
        base = _safe_host(conf["supabase_url"])
        token = conf["supabase_key"]
        body = json.dumps({"telegram_user_id": uid,
                           "event_type": event_type}).encode("utf-8")
        headers = {"apikey": token, "Content-Type": "application/json",
                   "Prefer": "return=minimal"}
        # Supabase sb_secret_ keys must be sent as apikey, not as JWT bearer.
        if not token.startswith("sb_secret_"):
            headers["Authorization"] = "Bearer " + token
        req = Request(base + "/rest/v1/web_payment_activity",
                      method="POST", data=body, headers=headers)
        with build_opener(HTTPSHandler(), NoRedirect()).open(req, timeout=3) as resp:
            if resp.status not in (200, 201, 204):
                raise ValueError("audit response")
    except (HTTPError, URLError, OSError, ValueError, KeyError, TypeError):
        print("WEB PAYMENT ACTIVITY audit write unavailable", flush=True)


class PaymentConflict(Exception):
    pass


def _existing(conf, uid, *, opener=None):
    if type(uid) is not int or uid < 1:
        raise ProfileUnavailable("Akaun tidak sah")
    # The partial unique DB index guarantees at most one Pending per user;
    # read it directly, never miss an old Pending behind newer history rows.
    query=urlencode({
        "select":"id,chat_id,amount,status,submitted_at,proof_received_at",
        "chat_id":"eq."+str(uid),
        "status":"eq.pending","order":"id.desc", "limit":"2"})
    rows=_payment_rest(conf,"GET",query=query,opener=opener)
    if any(not isinstance(r,dict) or r.get("chat_id") != str(uid) for r in rows):
        raise ProfileUnavailable("Padanan rekod pembayaran tidak sah")
    return rows


def _validate_receipt(content, mime):
    """Check actual file signatures; tolerate Android's missing MIME metadata."""
    if not isinstance(content,bytes) or not 700<=len(content)<=MAX_RECEIPT:
        raise ValueError("Resit mestilah gambar atau PDF berukuran maksimum 4 MB")
    if content.startswith(b"%PDF-"):
        actual_mime, ext = "application/pdf", ".pdf"
    elif content.startswith(b"\xff\xd8\xff"):
        actual_mime, ext = "image/jpeg", ".jpg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        actual_mime, ext = "image/png", ".png"
    elif content.startswith(b"RIFF") and content[8:12]==b"WEBP":
        actual_mime, ext = "image/webp", ".webp"
    else:
        raise ValueError("Format resit tidak sah. Hantar JPG, PNG, WEBP atau PDF.")
    if mime not in (actual_mime, "", None, "application/octet-stream"):
        raise ValueError("Format resit dan kandungan fail tidak sepadan")
    return ext


def _private_receipt_storage(conf, method, path, *, data=None, mime=None):
    """Store and retrieve receipts server-side in a private Supabase bucket.

    No browser-facing storage path, public URL or signed storage URL.
    Files are created once (no upsert) and reviewed only after admin auth.
    """
    if method not in ("POST", "GET") or not WEB_RECEIPT_PATH.fullmatch(path):
        raise ProfileUnavailable("Laluan resit peribadi tidak sah")
    base = _safe_host(conf["supabase_url"])
    token = conf.get("supabase_key", "")
    if not isinstance(token, str) or len(token) < 20:
        raise ProfileUnavailable("Akses simpanan resit tidak sah")
    path_prefix = ("/storage/v1/object/" if method == "POST"
                   else "/storage/v1/object/authenticated/")
    url = base + path_prefix + WEB_RECEIPT_BUCKET + "/" + path
    headers = {"apikey": token, "Cache-Control": "no-store"}
    if not token.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + token
    if method == "POST":
        if not isinstance(data, bytes) or not 700 <= len(data) <= MAX_RECEIPT:
            raise ProfileUnavailable("Saiz resit tidak sah")
        if mime not in CONTENT_TYPES:
            raise ProfileUnavailable("Jenis resit tidak sah")
        headers.update({"Content-Type": mime, "x-upsert": "false"})
    try:
        req = Request(url, method=method,
                      data=data if method == "POST" else None, headers=headers)
        with build_opener(HTTPSHandler(), NoRedirect()).open(req, timeout=18) as resp:
            if resp.status not in (200, 201):
                raise ProfileUnavailable("Simpanan resit belum disahkan")
            raw = resp.read((4096 if method == "POST" else MAX_RECEIPT) + 1)
        if len(raw) > (4096 if method == "POST" else MAX_RECEIPT):
            raise ProfileUnavailable("Respons simpanan resit tidak sah")
        if method == "POST":
            receipt_reply = json.loads(raw)
            if not isinstance(receipt_reply, dict):
                raise ProfileUnavailable("Simpanan resit belum disahkan")
            confirmed_path = receipt_reply.get("Key")
            if confirmed_path not in (None, WEB_RECEIPT_BUCKET + "/" + path):
                raise ProfileUnavailable("Laluan simpanan resit tidak sepadan")
            return True
        return raw
    except (HTTPError, URLError, OSError, ValueError, TypeError, KeyError):
        raise ProfileUnavailable("Simpanan resit Web belum tersedia") from None


def _optional_web_receipt_notice(uid, request_id):
    """Telegram is notification-only; neither the receipt nor Pending depends on it."""
    try:
        from web.admin_usage_web import allowed_admin_ids
        admins = sorted(i for i in allowed_admin_ids()
                        if type(i) is int and 0 < i < 10**18)
        token = os.environ.get("CIKGULAJU_WEB_BOT_TOKEN", "")
        if not admins or not re.fullmatch(r"[0-9]{5,15}:[A-Za-z0-9_-]{20,}", token):
            return False
        payload = json.dumps({
            "chat_id": str(admins[0]),
            "text": ("Resit Web CikguLaju telah disimpan secara peribadi. "
                     "Permohonan Pending #" + str(request_id) +
                     " untuk akaun " + str(uid) +
                     ". Buka Pusat Admin → Bayaran untuk menyemak resit dan transaksi.")
        }, separators=(",", ":")).encode("utf-8")
        req = Request("https://api.telegram.org/bot" + token + "/sendMessage",
                      data=payload, method="POST",
                      headers={"Content-Type": "application/json"})
        with build_opener(HTTPSHandler(), NoRedirect()).open(req, timeout=2) as resp:
            if resp.status != 200:
                return False
            result = json.loads(resp.read(4096))
        return isinstance(result, dict) and result.get("ok") is True
    except (HTTPError, URLError, OSError, ValueError, TypeError, KeyError):
        # No Telegram failure may affect payment submission success.
        return False


def _receipt_destinations(uid):
    """Real Telegram IDs are below 10^18; the email-only ID sequence is above.

    The email identity RPC rejects real linked Telegram IDs >= 10^18.
    Deliver synthetic-account receipts only to explicit Web admin chat IDs.
    """
    if type(uid) is not int or not 0 < uid < 2**63:
        raise ProfileUnavailable("Akaun tidak sah")
    from web.admin_usage_web import allowed_admin_ids
    admins = sorted(i for i in allowed_admin_ids()
                    if type(i) is int and 0 < i < 10**18)
    if not admins:
        raise ProfileUnavailable("Penerima resit admin belum dikonfigurasi")
    # Admin is the reliable recipient for manual verification. Telegram-login
    # users may never have started the bot: trying their chat first caused an
    # avoidable 400 and delayed the only important delivery (to admin).
    destinations=admins[:2]
    if uid < 10**18 and uid not in destinations:
        destinations.append(uid)  # last-resort fallback for legacy bot users
    return destinations


def _telegram_document(conf, uid, raw, ext, *, opener=None):
    """Save proof using the production bot, never into a synthetic email chat."""
    token=os.environ.get("CIKGULAJU_WEB_BOT_TOKEN","")
    if not isinstance(token,str) or not re.fullmatch(r"[0-9]{5,15}:[A-Za-z0-9_-]{20,}",token):
        raise ProfileUnavailable("Sambungan resit ke bot tidak disahkan")
    destinations=_receipt_destinations(uid)
    boundary="cikgulajuweb"+uuid.uuid4().hex
    filename="CikguLaju_Resit_Web"+ext
    mime=next(k for k,v in CONTENT_TYPES.items() if v==ext)
    def field(name,value):
        return (("--"+boundary+"\r\nContent-Disposition: form-data; name=\""+
            name+"\"\r\n\r\n"+value+"\r\n").encode("utf-8"))
    header=(("--"+boundary+"\r\nContent-Disposition: form-data; name=\"document\"; filename=\""+
        filename+"\"\r\nContent-Type: "+mime+"\r\n\r\n").encode("utf-8"))
    url="https://api.telegram.org/bot"+token+"/sendDocument"
    client=opener or build_opener(HTTPSHandler(),NoRedirect())
    for destination in destinations:
        caption=("Resit Web CikguLaju untuk akaun "+str(uid)+
                 ". Belum diluluskan; tunggu rekod Pending di Panel Admin."
                 if uid >= 10**18 else
                 "Resit bayaran melalui Web CikguLaju. Permohonan masih perlu pengesahan admin.")
        data=(field("chat_id",str(destination))+field("caption",caption)
              +header+raw+b"\r\n"+("--"+boundary+"--\r\n").encode())
        req=Request(url,method="POST",data=data,headers={
            "Content-Type":"multipart/form-data; boundary="+boundary,
            "Content-Length":str(len(data)), "Accept":"application/json"})
        # Two short attempts only for transport errors / Telegram 429 or 5xx.
        # Invalid chat 400/403 is permanent; try the next confirmed destination.
        for attempt in range(2):
            try:
                with client.open(req,timeout=12) as resp:
                    if resp.status != 200:
                        raise ValueError("Unexpected Telegram response")
                    reply=json.loads(resp.read(MAX_REPLY+1))
                item=reply.get("result") if isinstance(reply,dict) and reply.get("ok") is True else None
                document=item.get("document") if isinstance(item,dict) else None
                if (not isinstance(document,dict) or not document.get("file_id")
                        or type(item.get("message_id")) is not int
                        or item.get("chat",{}).get("id") != destination):
                    raise ValueError("Unconfirmed Telegram receipt")
                return {
                    "file_id":str(document["file_id"]),
                    "unique_id":str(document.get("file_unique_id") or ""),
                    "message_id":item["message_id"],
                    "mime":str(document.get("mime_type") or mime)[:100],
                    "admin_chat_id":destination if destination != uid else None,
                }
            except (HTTPError,URLError,OSError,ValueError,TypeError) as exc:
                transient=(not isinstance(exc,HTTPError)
                           or exc.code==429 or 500<=exc.code<=599)
                # Log category only. Never log receipt, URL, token, or user ID.
                category=("http_"+str(exc.code) if isinstance(exc,HTTPError)
                          else type(exc).__name__)
                print("WEB PAYMENT RECEIPT DELIVERY unavailable: "+category,flush=True)
                if attempt==0 and transient:
                    time.sleep(0.5)
                    continue
                break
    raise ProfileUnavailable(
        "Resit belum dapat disimpan. Jangan bayar lagi; hubungi admin dengan resit asal.")


def _notify_email_admin_review(uid, request_id, proof, *, opener=None):
    """Reply to the admin receipt with Pending ID; never auto-approve a payment."""
    from web.admin_usage_web import allowed_admin_ids
    admin_id=proof.get("admin_chat_id") if isinstance(proof,dict) else None
    receipt_message_id=proof.get("message_id") if isinstance(proof,dict) else None
    if (type(uid) is not int or not 10**18 <= uid < 2**63
            or type(request_id) is not int or not 0 < request_id < 10**18
            or type(admin_id) is not int or admin_id not in allowed_admin_ids()
            or type(receipt_message_id) is not int or receipt_message_id <= 0):
        raise ProfileUnavailable("Makluman resit admin tidak sah")
    token=os.environ.get("CIKGULAJU_WEB_BOT_TOKEN","")
    if not isinstance(token,str) or not re.fullmatch(r"[0-9]{5,15}:[A-Za-z0-9_-]{20,}",token):
        raise ProfileUnavailable("Sambungan Telegram admin belum tersedia")
    body=json.dumps({
        "chat_id":str(admin_id),
        "reply_to_message_id":receipt_message_id,
        "text":("Resit Web CikguLaju direkod sebagai Pending #"+
                str(request_id)+".\nID akaun: "+str(uid)+
                "\nBuka Panel Admin > Pending Bayaran. Semak transaksi sebenar sebelum meluluskan."),
    },separators=(",",":")).encode("utf-8")
    req=Request("https://api.telegram.org/bot"+token+"/sendMessage",
                method="POST",data=body,
                headers={"Content-Type":"application/json","Accept":"application/json"})
    try:
        with (opener or build_opener(HTTPSHandler(),NoRedirect())).open(req,timeout=9) as resp:
            if resp.status != 200:
                raise ProfileUnavailable("Telegram belum menerima makluman admin")
            reply=json.loads(resp.read(MAX_REPLY+1))
    except (HTTPError,URLError,OSError,TypeError,ValueError):
        raise ProfileUnavailable("Makluman admin belum disahkan") from None
    result=reply.get("result") if isinstance(reply,dict) and reply.get("ok") is True else None
    if (not isinstance(result,dict) or result.get("chat",{}).get("id") != admin_id
            or type(result.get("message_id")) is not int):
        raise ProfileUnavailable("Makluman admin belum disahkan")
    return True


def _notify_telegram_admin_review(uid, request_id, *, opener=None):
    """Notify admin only *after* the durable Web proof and Pending row exist.

    Telegram independently reloads and verifies the precise payment, user,
    receipt file_id and Pending status. No approval or entitlement mutation.
    This private API uses the same token as the already-protected catalog API.
    """
    if (type(uid) is not int or not 0 < uid < 10**18
            or type(request_id) is not int or not 0 < request_id < 10**18):
        raise ProfileUnavailable("Identiti bayaran belum disahkan")
    base = _safe_host(os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL", ""))
    token = os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN", "")
    if not isinstance(token, str) or len(token) < 32:
        raise ProfileUnavailable("Sambungan notifikasi admin belum tersedia")
    body = json.dumps({"request_id": request_id, "telegram_user_id": uid},
                      separators=(",", ":")).encode("utf-8")
    req = Request(base + "/internal/payment/v1/admin-review-notify",
                  method="POST", data=body,
                  headers={"Authorization": "Bearer " + token,
                           "Content-Type": "application/json",
                           "Accept": "application/json"})
    try:
        with (opener or build_opener(HTTPSHandler(), NoRedirect())).open(req, timeout=25) as resp:
            if resp.status != 200 or resp.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                raise ProfileUnavailable("Telegram tidak mengesahkan penghantaran notifikasi")
            raw = resp.read(4097)
        if len(raw) > 4096:
            raise ProfileUnavailable("Respons notifikasi terlalu besar")
        data = json.loads(raw)
        if (not isinstance(data, dict) or data.get("notified") is not True
                or data.get("request_id") != request_id
                or data.get("review") != "admin_only"):
            raise ProfileUnavailable("Telegram tidak mengesahkan notifikasi admin")
        return True
    except (HTTPError, URLError, OSError, TypeError, ValueError):
        raise ProfileUnavailable("Makluman Telegram admin belum dihantar") from None


def _status_rows(rows):
    for item in rows:
        if item.get("status") == "pending":
            return {"pending": True, "id": item["id"],
                    "amount": str(item["amount"]),
                    "submitted_at": item.get("submitted_at"),
                    "proof_received_at":item.get("proof_received_at")}
    return {"pending": False}


@bp.get("/api/web/payment/catalog")
def payment_catalog():
    conf,uid,err=_auth()
    if err is not None:
        return err
    try:
        catalog=_source("/internal/payment/v1/catalog")
        plans=validated_plans(catalog)
        percentage,rakan_open=validated_rakan_status(catalog)
        rows=_existing(conf,uid)
        member=_is_member(conf,uid)
    except (ProfileUnavailable,PaymentConflict):
        return jsonify({"error":"Sumber atau status Rakan Pembangun belum tersedia"}),503
    price = _price_payload()
    offer = plans["rakan_pembangun"]
    offer.update(amount=price["amount"], description="Akses Rakan Pembangun seumur hidup.")
    _audit_payment(conf,uid,"payment_opened")
    return jsonify({"plans":[offer], "price":price,"status":_status_rows(rows),
                    "progress_percentage":percentage,"rakan_open":rakan_open,
                    "already_member":member,
                    "qr_available":rakan_open and not member and not _status_rows(rows)["pending"],
                    "note":"Pending hanya selepas resit sebenar. Kelulusan admin diperlukan."})


@bp.get("/api/web/payment/status")
def payment_own_status():
    """Fail-safe: show existing Pending receipt even if the Telegram catalog is down.

    Authenticated user's own payment only. No QR, price or ability to pay is exposed.
    """
    conf,uid,err=_auth()
    if err is not None:return err
    try:
        status=_status_rows(_existing(conf,uid))
        if status["pending"]:
            # The receipt has already been accepted: never make this
            # fail-safe status depend on a separate membership lookup.
            return jsonify({"status":status,"already_member":False,
                            "receipt_upload_available":False})
        member=_is_member(conf,uid)
        return jsonify({"status":status,"already_member":member,
                        "receipt_upload_available":not member,
                        "receipt_plan":{"code":"rakan_pembangun","amount":_web_price()}})
    except (ProfileUnavailable,PaymentConflict,ValueError,TypeError,KeyError,OSError):
        return jsonify({"error":"Status resit belum dapat disemak"}),503


@bp.get("/api/web/payment/qr")
def payment_qr():
    conf,uid,err=_auth()
    if err is not None:
        return err
    try:
        rows=_existing(conf,uid)
        if _status_rows(rows)["pending"]:
            return jsonify({"error":"Resit sedang disemak. Jangan bayar lagi."}),409
        if _is_member(conf,uid):
            return jsonify({"error":"Rakan Pembangun sudah aktif. Jangan bayar lagi."}),409
        catalog=_source("/internal/payment/v1/catalog")
        validated_plans(catalog)
        percentage,rakan_open=validated_rakan_status(catalog)
        if not rakan_open:
            return jsonify({"error":"Pendaftaran Rakan Pembangun telah penuh"}),409
        image,mime=_source("/internal/payment/v1/qr",expect="image")
    except (ProfileUnavailable,PaymentConflict):
        return jsonify({"error":"QR pembayaran belum tersedia"}),503
    _audit_payment(conf,uid,"qr_viewed")
    return Response(image,mimetype=mime,headers={"X-Rakan-Web-Price":_web_price()})


@bp.post("/api/web/payment/receipt")
def payment_submit():
    conf,uid,err=_auth()
    if err is not None:
        return err
    if request.headers.get("Origin") != "https://"+request.host:
        return jsonify({"error":"Asal permintaan tidak sah"}),400
    if (request.content_length is None or request.content_length>MAX_RECEIPT+12000
            or request.mimetype!="multipart/form-data" or
            set(request.form)!={"plan"} or set(request.files)!={"receipt"}):
        return jsonify({"error":"Permintaan resit tidak sah atau terlalu besar"}),400
    code=request.form.get("plan")
    upload=request.files.get("receipt")
    mime=upload.mimetype if upload is not None else None
    raw=upload.stream.read(MAX_RECEIPT+1) if upload is not None else b""
    _audit_payment(conf,uid,"receipt_started")
    try:
        ext=_validate_receipt(raw,mime)
        # Check the durable ledger BEFORE dependent catalog/network calls.
        # Even during a temporary outage, a saved Pending proof remains visible.
        if _status_rows(_existing(conf,uid))["pending"]:
            return jsonify({"error":"Resit telah diterima dan sedang disemak. Jangan bayar lagi."}),409
        now = datetime.now(timezone.utc)
        current_amount = _web_price(now)
        if code not in ("rakan_pembangun", EARLY_PROOF, NEW_PROOF):
            raise ValueError("Hanya resit pakej Rakan Pembangun diterima")
        allowed = {"rakan_pembangun"} if current_amount == LEGACY_PRICE else {NEW_PROOF, EARLY_PROOF}
        if code not in allowed:
            return jsonify({"error":"Harga telah bertukar. Muat semula sebelum menghantar resit. Jangan bayar sekali lagi."}),409
        if _is_member(conf,uid):
            return jsonify({"error":"Rakan Pembangun sudah aktif. Jangan bayar sekali lagi."}),409
        # This is evidence submission, NOT a new-payment authorization.
        # New offers/QRs still require the live verified catalog. Accept a
        # previously-paid proof in Web without any Telegram/API round trip.
        # Admin verifies the actual amount, date and time against the transfer.
        legacy_proof = code == EARLY_PROOF
        actual_mime=next(k for k,v in CONTENT_TYPES.items() if v==ext)
        path="receipts/"+str(uid)+"/"+uuid.uuid4().hex+ext
        _private_receipt_storage(conf,"POST",path,data=raw,mime=actual_mime)
        receipt_hash=hashlib.sha256(raw).hexdigest()
        data={
            "chat_id":str(uid), "amount":LEGACY_PRICE if legacy_proof else current_amount, "status":"pending",
            "proof_web_path":path,
            "proof_web_sha256":receipt_hash,
            "proof_mime_type":actual_mime,
            "proof_received_at":now.isoformat(),
            "notes":"proof_received_web_private_rm20_before_switch" if legacy_proof else "proof_received_web_private",
        }
        saved=_payment_rest(conf,"POST",body=data)
        if (len(saved)!=1 or saved[0].get("chat_id")!=str(uid)
                or saved[0].get("status")!="pending"
                or saved[0].get("proof_web_path")!=path
                or saved[0].get("proof_web_sha256")!=receipt_hash
                or type(saved[0].get("id")) is not int or saved[0]["id"]<=0):
            raise ProfileUnavailable("Resit Web belum disahkan dalam rekod bayaran")
        rid=saved[0]["id"]
        _audit_payment(conf,uid,"receipt_saved")
        # Optional side channel: Telegram failures can never turn 201 into 503.
        notified=_optional_web_receipt_notice(uid,rid)
        return jsonify({
            "submitted":True,"id":rid,"status":"pending",
            "source":"web","admin_notification":"sent" if notified else "web_only",
            "message":"Resit berjaya disimpan di Web dan menunggu semakan admin. Jangan bayar sekali lagi."
        }),201
    except PaymentConflict:
        _audit_payment(conf,uid,"receipt_failed")
        return jsonify({"error":"Permohonan Pending sudah wujud. Jangan bayar dua kali."}),409
    except ValueError as exc:
        return jsonify({"error":str(exc)}),400
    except ProfileUnavailable as exc:
        _audit_payment(conf,uid,"receipt_failed")
        # A network timeout after database INSERT may lose its HTTP response.
        # Recheck the immutable account's Pending row before reporting failure,
        # so an accepted proof is never mistaken for a lost payment.
        try:
            pending=_status_rows(_existing(conf,uid))
            if pending["pending"] and pending.get("proof_received_at"):
                return jsonify({
                    "submitted":True,"id":pending["id"],"status":"pending",
                    "admin_notification":"unconfirmed",
                    "message":"Resit telah direkod sebagai Pending. Admin akan semak. Jangan bayar sekali lagi."
                }),201
        except (ProfileUnavailable,PaymentConflict,KeyError,TypeError,ValueError,OSError):
            pass
        # No identifiers, tokens or receipt content in logs; report stage only.
        print("WEB PAYMENT RECEIPT PROCESS unavailable:",
              str(exc)[:120], flush=True)
        return jsonify({"error":"Resit belum dapat disahkan. Semak status pembayaran dan gunakan Chat Admin jika masih gagal. Jangan bayar sekali lagi."}),503


def _admin_payment_auth():
    from web.admin_usage_web import allowed_admin_ids

    conf, uid, error = _auth()
    if error is None and uid not in allowed_admin_ids():
        error = jsonify({"error": "Akses admin diperlukan"}), 403
    return conf, uid, error


def _admin_payment_rows(conf, **filters):
    columns = ("id,chat_id,amount,status,submitted_at,reviewed_at,"
               "proof_received_at,proof_telegram_file_id,proof_mime_type,"
               "proof_web_path,proof_web_sha256")
    return _payment_rest(conf, "GET", query=urlencode({"select": columns, **filters}))


def _proof_available(row):
    if not row.get("proof_received_at"):
        return False
    return bool(
        str(row.get("proof_telegram_file_id") or "").strip()
        or (row.get("proof_web_path") and row.get("proof_web_sha256"))
    )


def _email_payer_names(conf, payer_ids, *, opener=None):
    """Resolve email-only payment labels privately through Supabase Auth Admin.

    Called only by the authenticated Web admin inbox. The mapping/credentials
    never reach the browser. DB payment review continues to bind to immutable
    numeric account IDs, not mutable email addresses.
    """
    from web.admin_usage_web import _api_config

    synthetic = sorted({str(int(uid)) for uid in payer_ids
                        if str(uid).isdigit() and 10**18 <= int(uid) < 2**63})
    if not synthetic:
        return {}
    base, headers = _api_config(conf)
    client = opener or build_opener(HTTPSHandler(), NoRedirect())
    query = urlencode({
        "select": "telegram_user_id,auth_user_id",
        "telegram_user_id": "in.(" + ",".join(synthetic) + ")",
        "limit": str(min(len(synthetic), 20)),
    })
    req = Request(base + "/rest/v1/web_email_identities?" + query,
                  headers=dict(headers), method="GET")
    with client.open(req, timeout=6) as resp:
        if resp.status != 200:
            raise ProfileUnavailable("Padanan e-mel admin belum tersedia")
        raw = resp.read(MAX_REPLY+1)
    if len(raw)>MAX_REPLY:
        raise ProfileUnavailable("Senarai identiti e-mel terlalu besar")
    mapping = json.loads(raw)
    if not isinstance(mapping,list):
        raise ProfileUnavailable("Senarai identiti e-mel tidak sah")

    labels = {}
    for item in mapping[:20]:
        if not isinstance(item,dict) or str(item.get("telegram_user_id")) not in synthetic:
            continue
        try:
            auth_uid = str(uuid.UUID(str(item.get("auth_user_id"))))
        except (ValueError, TypeError, AttributeError):
            continue
        # The Auth admin endpoint is server-only. Never send its credentials
        # or unfiltered user responses to the caller.
        user_request = Request(
            base + "/auth/v1/admin/users/" + auth_uid,
            headers=dict(headers), method="GET")
        try:
            with client.open(user_request, timeout=5) as user_response:
                if user_response.status != 200:
                    continue
                body=user_response.read(4097)
            if len(body)>4096:
                continue
            identity=json.loads(body)
        except (HTTPError,URLError,OSError,ValueError,TypeError):
            continue
        if not isinstance(identity,dict):
            continue
        user = identity.get("user") if isinstance(identity.get("user"),dict) else identity
        email=user.get("email")
        if (str(user.get("id")) != auth_uid or not isinstance(email,str)
                or len(email)>254 or any(char.isspace() for char in email)
                or not re.fullmatch(r"[^@]{1,64}@[^@]{1,189}",email)):
            continue
        labels[str(item["telegram_user_id"])] = email
    return labels


def _payer_names(conf, rows):
    from web.admin_usage_web import _fetch

    ids = sorted({str(int(row["chat_id"])) for row in rows})
    if not ids:
        return {}
    users = _fetch(conf, "cikgulaju_users", {
        "select": "telegram_user_id,first_name,last_name,username",
        "telegram_user_id": "in.(" + ",".join(ids) + ")",
    })
    names = {str(user["telegram_user_id"]): (
        " ".join(str(user.get(key) or "").strip() for key in ("first_name", "last_name")).strip()
        or user.get("username") or "Pengguna"
    ) for user in users}
    synthetic = [uid for uid in ids if int(uid) >= 10**18]
    for uid in synthetic:
        names[uid] = "Akaun e-mel"
    if synthetic:
        try:
            names.update(_email_payer_names(conf, synthetic))
        except (ProfileUnavailable, RuntimeError, ValueError, OSError, TypeError,
                KeyError, AttributeError):
            # Keep the admin payment inbox usable if Auth is unavailable.
            # Never expose synthetic numeric IDs as customer-visible names.
            pass
    return names


@bp.get("/api/web/admin/payments")
def admin_payment_inbox():
    conf, _, error = _admin_payment_auth()
    if error is not None:
        return error
    status = request.args.get("status", "pending")
    page = request.args.get("page", "0")
    if status not in ("pending", "approved", "rejected") or not re.fullmatch(r"[0-9]{1,5}", page):
        return jsonify({"error": "Penapis bayaran tidak sah"}), 400
    try:
        size = 20
        order = "submitted_at.asc,id.asc" if status == "pending" else "reviewed_at.desc.nullslast,id.desc"
        rows = _admin_payment_rows(conf, status="eq." + status, order=order,
                                   offset=int(page) * size, limit=size + 1)
        names = _payer_names(conf, rows[:size])
        items = []
        for row in rows[:size]:
            rakan = float(row["amount"]) in (10, 20) or (
                float(row["amount"]) == 30 and bool(row.get("proof_web_path")))
            legacy = float(row["amount"]) == 20 and bool(row.get("proof_web_path")) and (
                datetime.fromisoformat((row.get("proof_received_at") or "1970-01-01T00:00:00Z").replace("Z", "+00:00")) >= PRICE_SWITCH
            )
            uid = row["chat_id"]
            items.append({
                "id": str(row["id"]), "user_id": uid, "name": names.get(uid, "Pengguna"),
                "package": "Rakan Pembangun" if rakan else "Langganan",
                "verify_transfer_before_cutoff": legacy,
                "amount": f'{float(row["amount"]):.2f}', "status": row["status"],
                "received": row.get("proof_received_at"), "submitted": row.get("submitted_at"),
                "reviewed": row.get("reviewed_at"), "has_receipt": _proof_available(row),
                "can_review": rakan and row["status"] == "pending" and _proof_available(row),
            })
        return jsonify({"items": items, "more": len(rows) > size})
    except (ProfileUnavailable, PaymentConflict, RuntimeError, ValueError, TypeError, KeyError, OSError):
        return jsonify({"error": "Senarai bayaran belum dapat dimuatkan. Cuba semula."}), 503


def _telegram_receipt_bytes(conf, row, *, opener=None):
    token = conf["CIKGULAJU_WEB_BOT_TOKEN"]
    if not re.fullmatch(r"[0-9]{5,15}:[A-Za-z0-9_-]{20,}", token):
        raise ProfileUnavailable("Bot resit belum tersedia")
    base = "https://api.telegram.org"
    client = opener or build_opener(HTTPSHandler(), NoRedirect())
    try:
        url = base + "/bot" + token + "/getFile?" + urlencode({"file_id": row["proof_telegram_file_id"]})
        with client.open(Request(url), timeout=12) as response:
            reply = json.loads(response.read(MAX_REPLY + 1))
        path = reply.get("result", {}).get("file_path") if reply.get("ok") is True else None
        if not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.[A-Za-z0-9]+", path):
            raise ValueError("Invalid Telegram receipt path")
        with client.open(Request(base + "/file/bot" + token + "/" + path), timeout=20) as response:
            raw = response.read(MAX_RECEIPT + 1)
        guessed = mimetypes.guess_type(path)[0]
        mime = guessed if guessed in CONTENT_TYPES else row.get("proof_mime_type")
        extension = _validate_receipt(raw, mime)
        return raw, mime, extension
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise ProfileUnavailable("Fail resit belum dapat dibuka") from None


def _private_web_receipt_bytes(conf,row):
    """Recheck the private storage object and SHA-256 for an authorized admin."""
    path=row.get("proof_web_path")
    expected=row.get("proof_web_sha256")
    if (not isinstance(path,str) or not WEB_RECEIPT_PATH.fullmatch(path)
            or not isinstance(expected,str) or not re.fullmatch(r"[a-f0-9]{64}",expected)):
        raise ProfileUnavailable("Rujukan resit peribadi tidak sah")
    raw=_private_receipt_storage(conf,"GET",path)
    mime=row.get("proof_mime_type")
    ext=_validate_receipt(raw,mime)
    if not path.endswith(ext):
        raise ProfileUnavailable("Jenis resit tersimpan tidak sepadan")
    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected):
        raise ProfileUnavailable("Integriti resit tersimpan tidak sepadan")
    return raw,mime,ext


@bp.get("/api/web/admin/payments/<int:payment_id>/receipt")
def admin_payment_receipt(payment_id):
    conf, _, error = _admin_payment_auth()
    if error is not None:
        return error
    if not 0 < payment_id < 10**18:
        return jsonify({"error": "ID bayaran tidak sah"}), 400
    try:
        rows = _admin_payment_rows(conf, id=f"eq.{payment_id}", limit=1)
        if not rows or not _proof_available(rows[0]):
            return jsonify({"error": "Resit tersimpan tidak dijumpai"}), 404
        row=rows[0]
        if row.get("proof_web_path"):
            raw,mime,extension=_private_web_receipt_bytes(conf,row)
        else:
            raw,mime,extension=_telegram_receipt_bytes(conf,row)
        response = Response(raw, mimetype=mime)
        response.headers["Content-Disposition"] = f'inline; filename="Resit-{payment_id}{extension}"'
        response.headers["Content-Security-Policy"] = "sandbox; default-src 'none'"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        return response
    except (ProfileUnavailable, PaymentConflict):
        return jsonify({"error": "Resit belum dapat dibuka. Cuba semula."}), 503


def _review_rakan(conf, payment_id, payer, admin, proof_received, decision):
    from web.admin_usage_web import _api_config

    base, headers = _api_config(conf)
    payload = {"p_payment_id": payment_id, "p_payer": payer, "p_admin": admin,
               "p_proof_received_at": proof_received, "p_decision": decision}
    req = Request(base + "/rest/v1/rpc/review_rakan_payment", method="POST",
                  headers={**headers, "Content-Type": "application/json"},
                  data=json.dumps(payload).encode())
    with build_opener(HTTPSHandler(), NoRedirect()).open(req, timeout=12) as response:
        result = json.loads(response.read(MAX_REPLY + 1))
    if not isinstance(result, dict):
        raise ValueError("Invalid payment review response")
    return result


@bp.post("/api/web/admin/payments/<int:payment_id>/review")
def admin_payment_review(payment_id):
    conf, uid, error = _admin_payment_auth()
    if error is not None:
        return error
    if request.headers.get("Origin") != "https://" + request.host:
        return jsonify({"error": "Asal permintaan tidak sah"}), 403
    if not request.is_json or not request.content_length or request.content_length > 1024:
        return jsonify({"error": "Keputusan semakan tidak sah"}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not ({"payer", "receipt_at", "decision"} <= set(data) <= {"payer", "receipt_at", "decision", "verified_early_transfer"}):
        return jsonify({"error": "Keputusan semakan tidak sah"}), 400
    payer, received, decision = data["payer"], data["receipt_at"], data["decision"]
    # Email-only accounts use 19-digit synthetic CikguLaju IDs. They must
    # remain valid Postgres BIGINT values; ownership is rechecked by the
    # review_rakan_payment RPC against the exact Pending payment row.
    if (not 0 < payment_id < 10**18 or not isinstance(payer, str)
            or not re.fullmatch(r"[1-9][0-9]{0,18}", payer)
            or int(payer) >= 2**63
            or decision not in ("approved", "rejected")
            or not isinstance(received, str) or len(received) > 48):
        return jsonify({"error": "Keputusan semakan tidak sah"}), 400
    try:
        stamp = datetime.fromisoformat(received.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("Missing receipt time zone")
    except ValueError:
        return jsonify({"error": "Masa resit tidak sah"}), 400
    try:
        if decision == "approved" and stamp >= PRICE_SWITCH:
            rows = _admin_payment_rows(conf, id=f"eq.{payment_id}", chat_id=f"eq.{payer}", limit=1)
            if rows and float(rows[0]["amount"]) == 20 and rows[0].get("proof_web_path"):
                if data.get("verified_early_transfer") is not True:
                    return jsonify({"error": "Sahkan bahawa transaksi RM20 berlaku sebelum 17 Disember 2026, 12.00 tengah malam waktu Malaysia."}),409
        result = _review_rakan(conf, payment_id, int(payer), uid, received, decision)
    except (RuntimeError, ProfileUnavailable, PaymentConflict, ValueError, OSError, TypeError, KeyError):
        return jsonify({"error": "Keputusan belum dapat disahkan. Muat semula senarai dahulu."}), 503
    if result.get("status") == decision:
        return jsonify({"status": decision})
    messages = {
        "already_active": "Akses Rakan Pembangun sudah aktif. Semak transaksi asal sebelum memutuskan bayaran ini.",
        "reviewed": "Bayaran ini sudah disemak. Muat semula senarai.",
        "proof_changed": "Resit sudah berubah atau belum tersedia. Buka semula resit.",
    }
    return jsonify({"error": messages.get(result.get("error"), "Rekod bayaran tidak lagi sepadan.")}), 409
