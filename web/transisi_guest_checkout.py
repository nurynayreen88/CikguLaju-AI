"""Account-free, manually reviewed Transisi purchases; disabled by default."""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import re
from secrets import token_hex, token_urlsafe
from pathlib import Path
from time import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from uuid import uuid4

from flask import Blueprint, Response, abort, redirect, render_template_string, request, send_file, url_for

from web import transisi_zip_sales as legacy
from web.teacher_profile_routes import _config
from web.transisi_guest_protocol import deliver, normalize_email, rate_key, read_token, signed_token

bp = Blueprint("transisi_guest", __name__)
HOME = "/transisi-tahun-1/beli"
TABLE = "transisi_guest_orders"
COOKIE = "__Secure-transisi_guest"
NAV = "/menu/pusat-admin"
FIELDS = ("id,email,reference,revision,issued_at,status,receipt_path,receipt_mime,"
          "receipt_sha,approved_revision,approved_issued_at,sent_at,send_claimed_at")
ORIGIN = legacy.BASE


MAIL_FILE = Path("/etc/secrets/cikgulaju-transisi-gmail.conf")


def guest_config():
    """Render secret file avoids the service env-var limit. Never log its contents."""
    try:
        with MAIL_FILE.open("rb") as handle:
            raw = handle.read(1025)
        if len(raw) > 1024:
            return {}
        data = {}
        for line in raw.decode("utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            name, sep, value = line.partition("=")
            name = name.strip()
            if (not sep or name in data
                    or name not in {"GMAIL_ADDRESS", "GMAIL_APP_PASSWORD", "GUEST_OPEN"}):
                return {}
            data[name] = value.strip()
        return data
    except FileNotFoundError:
        return {
            "GMAIL_ADDRESS": os.environ.get("CIKGULAJU_TRANSISI_GMAIL_ADDRESS", ""),
            "GMAIL_APP_PASSWORD": os.environ.get("CIKGULAJU_TRANSISI_GMAIL_APP_PASSWORD", ""),
            "GUEST_OPEN": os.environ.get("CIKGULAJU_TRANSISI_GUEST_OPEN", ""),
        }
    except (OSError, UnicodeError):
        return {}


def mail_settings(data=None):
    data = guest_config() if data is None else data
    password = data.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    try:
        sender = normalize_email(data.get("GMAIL_ADDRESS", ""))
    except ValueError:
        return None
    custom = os.environ.get("CIKGULAJU_TRANSISI_GUEST_SIGNING_KEY", "")
    if custom and not re.fullmatch(r"[0-9a-f]{64}", custom):
        return None
    master = os.environ.get("CIKGULAJU_WEB_SESSION_SECRET", "").encode()
    if not custom and len(master) < 32:
        return None
    key = bytes.fromhex(custom) if custom else hmac.digest(
        master, b"CikguLaju / Transisi guest capability key / v1", "sha256")
    if not re.fullmatch(r"[A-Za-z0-9]{16}", password) or not sender.lower().endswith("@gmail.com"):
        return None
    return password, sender, key


def available():
    data = guest_config()
    return data.get("GUEST_OPEN") == "1" and bool(mail_settings(data)) and legacy.open_sales()


def require_open():
    if not available():
        abort(404)


def conf():
    result = _config()
    if not result or not result.get("supabase_url") or not result.get("supabase_key"):
        abort(503)
    return result


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def rest(config, resource, *, method="GET", where=None, data=None, limit=65536):
    try:
        full = "/rest/v1/" + resource
        if where:
            full += "?" + urlencode(where)
        data = None if data is None else json.dumps(data, separators=(",", ":")).encode()
        raw = legacy._http(config, method, full, payload=data, limit=limit,
                           headers={"Prefer": "return=representation"})
        return json.loads(raw)
    except HTTPError as error:
        abort(409 if error.code in (409, 412) else 503)
    except (legacy.ProfileUnavailable, OSError, ValueError, TypeError):
        abort(503)


def row(config, order_id):
    rows = rest(config, TABLE, where={"id": "eq." + str(order_id), "select": FIELDS, "limit": "1"})
    if len(rows) != 1:
        abort(404)
    return rows[0]


def change(config, item, expected, payload):
    filters = {"id": "eq." + item["id"], "status": "eq." + expected,
               "revision": "eq." + item["revision"], "select": FIELDS}
    result = rest(config, TABLE, method="PATCH", where=filters, data=payload)
    if len(result) != 1:
        abort(409)
    return result[0]


def send_message(item, kind):
    key, sender, secret = mail_settings()
    if kind == "verify":
        rev, issued, endpoint = item["revision"], item["issued_at"], "verify"
    else:
        rev, issued, endpoint = item["approved_revision"], item["approved_issued_at"], "download"
    token = signed_token(secret, kind, item["id"], rev, issued)
    path = url_for("transisi_guest." + endpoint)
    deliver(key, sender, item["email"], kind=kind, order_id=item["id"], revision=rev,
            url=ORIGIN + path + "#" + token)


def use_token(config, purpose, entry):
    _, _, secret = mail_settings()
    try:
        order_id, revision = read_token(secret, purpose, entry)
    except ValueError:
        abort(403)
    item = row(config, order_id)
    key = "approved_revision" if purpose == "download" else "revision"
    if not hmac.compare_digest(item.get(key) or "", revision):
        abort(403)
    return item


PAGE = r"""<!doctype html><html lang=ms><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>{{title}} · CikguLaju</title>
<style nonce="{{nonce}}">
body{font:16px/1.55 system-ui,sans-serif;max-width:660px;margin:auto;padding:16px;color:#173d37;background:#f5f9f6}
main{padding:clamp(16px,4vw,30px);background:white;border:1px solid #cce4dc;border-radius:16px}
label,details{display:block;margin:12px 0}img{display:block;max-width:min(100%,280px);margin:12px 0}
input:not([type=checkbox]){display:block;box-sizing:border-box;width:100%;max-width:100%;padding:10px;font:inherit}
button,a.action{display:inline-block;padding:10px 14px;border:none;border-radius:8px;background:#087568;color:white;font:inherit;font-weight:bold;text-decoration:none}a{color:#075349}
article{border-top:1px solid #cdede0;margin:12px 0;padding:12px 0}big{font-size:1.3rem;font-weight:bold}.warn{font-weight:bold;color:#8c3b12}
</style>
<main><a href="{{back}}">{{back_label}}</a><h1>{{title}}</h1>
{% if message %}<p role=status>{{message}}</p>{% endif %}
{% if mode=='start' %}
<p><b>RM10 sekali bayar</b> · RPH dan lembaran murid dalam ZIP. Tiada akaun diperlukan.</p>
<form method=post><label>E-mel untuk terima fail <input name=email type=email required maxlength=254 autocomplete=email></label>
<button>Teruskan dengan e-mel</button></form><p>Pautan pengesahan e-mel dihantar dahulu sebelum QR dipaparkan. E-mel digunakan untuk urusan pesanan ini.</p>
{% elif mode=='verify' or mode=='download' %}
<form method=post id=cap><input name=token type=hidden id=token>
<button disabled id=go>{{'Sahkan e-mel' if mode=='verify' else 'Muat Turun ZIP'}}</button></form>
<p id=help>Pautan ini mesti dibuka daripada e-mel pesanan.</p>
<script nonce="{{nonce}}">
const token=location.hash.slice(1);
if (/^[a-f0-9]{32}\.[a-f0-9]{32}\.[0-9]{1,11}\.[A-Za-z0-9_-]{43}$/.test(token)) {
  document.getElementById("token").value=token;
  document.getElementById("go").disabled=false;
  document.getElementById("help").textContent="Tekan butang untuk teruskan.";
  history.replaceState(null,"",location.pathname);
}
</script>
{% elif mode=='order' %}
{% if order.status=='open' %}
<p>1. Salin kod pesanan ini ke ruangan <b>Reference</b> dalam aplikasi bank.</p>
<label>Kod pesanan <input readonly id=ref value="{{order.reference}}"></label><button type=button id=copy>Salin Kod</button><p id=copied role=status></p>
<script nonce="{{nonce}}">
document.getElementById("copy").addEventListener("click",async()=>{
  const f=document.getElementById("ref");
  try { await navigator.clipboard.writeText(f.value); document.getElementById("copied").textContent="Kod disalin."; }
  catch { f.select(); document.getElementById("copied").textContent="Salin kod yang dipilih."; }
});
</script>
<p>2. Imbas kod QR dan bayar <b>RM10.00</b>.</p><img alt="Kod QR DuitNow untuk Modul Transisi" src="{{url_for('transisi_guest.qr')}}">
<form method=post action="{{url_for('transisi_guest.receipt')}}" enctype=multipart/form-data>
<label>3. Muat naik resit bayaran (PDF atau gambar, sehingga 4 MB) <input required type=file name=receipt accept="image/png,image/jpeg,image/webp,application/pdf"></label>
<button>Hantar Resit</button></form>
{% elif order.status=='review_pending' %}<p>Resit {{order.reference}} diterima. Tunggu semakan admin. Jangan bayar semula.</p>
{% elif order.status=='approved' %}<p>Bayaran {{order.reference}} disahkan. {% if order.sent_at %}Semak e-mel untuk pautan muat turun.{% else %}Pautan muat turun belum dihantar. Jangan bayar semula.{% endif %}</p>
{% else %}<p>Resit {{order.reference}} tidak diluluskan. Hubungi admin dengan kod pesanan dan resit asal. Jangan bayar semula.</p>{% endif %}
{% elif mode=='admin' %}
<p>Sahkan transaksi RM10 dan kod Reference di bank sebelum meluluskan.</p>
<p><a href="?status=review_pending">Menunggu</a> · <a href="?status=approved">Disahkan</a> · <a href="?status=rejected">Ditolak</a></p>
{% for entry in orders %}<article><h2>{{entry.reference}}</h2>
<p>RM10.00 · {{entry.email}}</p>
<a href="{{url_for('transisi_guest.admin_proof', order_id=entry.id)}}">Buka resit</a>
{% if entry.status=='review_pending' %}
<form method=post action="{{url_for('transisi_guest.admin_review', order_id=entry.id)}}">
<input type=hidden name=proof value="{{entry.receipt_sha}}">
<label>Nombor transaksi bank <input name=bank_ref maxlength=80></label>
<label><input type=checkbox name=confirm value=1> Saya semak amaun, kod pesanan dan transaksi sebenar.</label>
<button name=decision value=approved>Luluskan Bayaran dan Hantar E-mel</button>
<button name=decision value=rejected>Tolak Resit</button></form>
{% elif entry.status=='approved' %}
{% if entry.sent_at %}<p>Gmail menerima e-mel untuk dihantar.</p>{% elif entry.send_claimed_at %}<p class=warn>Bayaran sah. Semak folder Sent Gmail sebelum menghantar semula.</p>
{% else %}<p class=warn>Bayaran sah. Penghantaran e-mel belum disahkan.</p>
<form method=post action="{{url_for('transisi_guest.admin_deliver', order_id=entry.id)}}"><button>Cuba Hantar Semula</button></form>{% endif %}
{% endif %}</article>{% else %}<p>Tiada pesanan dalam senarai ini.</p>{% endfor %}
{% if more %}<p><a href="?status={{status_label}}&amp;page={{page+1}}">Halaman seterusnya</a></p>{% endif %}
{% endif %}</main></html>"""


def page(title, mode="", status=200, **context):
    nonce = token_urlsafe(24)
    back = legacy.HOME + "/admin" if mode == "admin" else "/contoh/transisi-tahun-1"
    body = render_template_string(PAGE, title=title, mode=mode, nonce=nonce, back=back,
                                  back_label="Kembali ke Bayaran ZIP Transisi" if mode == "admin"
                                  else "Lihat contoh Transisi", **context)
    out = Response(body, status, mimetype="text/html")
    out.headers["Content-Security-Policy"] = (f"default-src 'none'; style-src 'nonce-{nonce}'; "
        f"script-src 'nonce-{nonce}'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
    return out


@bp.after_request
def protect(response):
    response.headers.update({"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer",
                             "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex, nofollow"})
    return response


@bp.get(HOME)
def start():
    if not available():
        return redirect("/menu/transisi-tahun-1#transisi-zip-bottom", code=302)
    return page("Beli Modul Transisi Tahun 1", "start")


@bp.post(HOME)
def create():
    require_open()
    legacy.post_limit(4096)
    try:
        email = normalize_email(request.form.get("email", ""))
    except ValueError:
        return page("Beli Modul Transisi Tahun 1", "start", status=400, message="Sila semak alamat e-mel.")
    _, _, secret = mail_settings()
    # Render supplies a trusted client address only after an explicitly reviewed proxy configuration.
    ip = request.remote_addr or "unknown"
    item = dict(id=str(uuid4()), email=email, revision=token_hex(16),
                issued_at=int(time()), reference="TR-" + token_hex(8).upper())
    params = {"p_" + k: v for k,v in item.items()}
    params.update(p_ip_key=rate_key(secret, "ip", ip),
                  p_email_key=rate_key(secret, "email", email.casefold()))
    if rest(conf(), "rpc/start_transisi_guest_order", method="POST", data=params) is not True:
        return page("Cuba sebentar lagi", status=429, message="Anda boleh cuba semula kemudian. Jangan buat bayaran sebelum menerima kod pesanan.")
    try:
        send_message(item, "verify")
    except (OSError, ValueError):
        return page("E-mel belum dapat dihantar", status=503,
                    message="Jangan bayar lagi. Sila cuba semula kemudian.")
    return page("Semak e-mel anda", message="Buka pautan pengesahan dalam e-mel untuk melihat kod pesanan dan QR. Semak folder spam jika perlu.")


@bp.route(HOME + "/sahkan", methods=["GET", "POST"])
def verify():
    require_open()
    if request.method == "GET":
        return page("Sahkan e-mel pesanan", "verify")
    legacy.post_limit(4096)
    config = conf()
    item = use_token(config, "verify", request.form.get("token", ""))
    if item["status"] == "email_pending":
        item = change(config, item, "email_pending", {"status": "open"})
    if item["status"] not in {"open", "review_pending", "approved", "rejected"}:
        abort(409)
    secret = mail_settings()[2]
    cap = signed_token(secret, "order", item["id"], item["revision"], int(time()))
    output = redirect(url_for("transisi_guest.order"), code=303)
    output.set_cookie(COOKIE, cap, max_age=7 * 86400, secure=True, httponly=True,
                      samesite="Strict", path=HOME + "/")
    return output


def order_cookie(config):
    return use_token(config, "order", request.cookies.get(COOKIE, ""))


@bp.get(HOME + "/pesanan")
def order():
    require_open()
    item = order_cookie(conf())
    if item["status"] == "email_pending":
        abort(403)
    return page("Pesanan ZIP Transisi", "order", order=item)


@bp.get(HOME + "/qr")
def qr():
    require_open()
    if order_cookie(conf())["status"] != "open":
        abort(403)
    try:
        raw, mime = legacy._shared_qr()
        if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), legacy._current_qr_pin()):
            abort(503)
    except (OSError, ValueError, legacy.ProfileUnavailable):
        abort(503)
    return Response(raw, mimetype=mime)


@bp.post(HOME + "/resit")
def receipt():
    require_open()
    legacy.post_limit(legacy.MAX_RECEIPT + 16384)
    config = conf()
    item = order_cookie(config)
    if item["status"] != "open":
        abort(409)
    file = request.files.get("receipt")
    if not file:
        abort(400)
    raw, mime = file.read(legacy.MAX_RECEIPT + 1), file.mimetype
    try:
        ext = legacy._validate_receipt(raw, mime)
    except ValueError:
        return page("Resit belum diterima", status=400, message="Hantar PDF, JPG, PNG atau WEBP sehingga 4 MB. Jangan bayar semula.")
    mime = next(key for key, value in legacy.CONTENT_TYPES.items() if value == ext)
    digest = hashlib.sha256(raw).hexdigest()
    if legacy._rakan_receipt_exists(config, digest) or legacy._rest(config, "GET", {
            "select": "id", "receipt_sha": "eq." + digest, "limit": "1"}):
        abort(409)
    path = "transisi-guest/" + item["id"] + "/" + digest + ext
    try:
        legacy._receipt(config, "POST", path, raw, mime)
    except HTTPError as error:
        # Narrow recovery for a successful upload followed by a lost response.
        if error.code != 409:
            abort(503)
        try:
            saved = legacy._receipt(config, "GET", path)
            if hashlib.sha256(saved).hexdigest() != digest:
                abort(409)
        except (OSError, legacy.ProfileUnavailable):
            abort(503)
    except (OSError, legacy.ProfileUnavailable):
        abort(503)
    change(config, item, "open", {"status": "review_pending", "receipt_path": path,
        "receipt_mime": mime, "receipt_sha": digest})
    return redirect(url_for("transisi_guest.order"), code=303)


@bp.route(HOME + "/muat-turun", methods=["GET", "POST"])
def download():
    require_open()
    if request.method == "GET":
        return page("Muat turun ZIP Bahan Transisi", "download")
    legacy.post_limit(4096)
    config = conf()
    item = use_token(config, "download", request.form.get("token", ""))
    if item["status"] != "approved":
        abort(403)
    try:
        archive = legacy._download_file(config, legacy._delivery_pin())
    except (OSError, ValueError, legacy.ProfileUnavailable):
        abort(503)
    return send_file(archive, mimetype="application/zip",
                     as_attachment=True, download_name="CikguLaju-Modul-Transisi-Tahun-1.zip")


def guest_admin():
    account = legacy.gate(admin=True)
    if not available():
        abort(404)
    return account


@bp.get(HOME + "/admin")
def admin():
    config, _ = guest_admin()
    status = request.args.get("status", "review_pending")
    if status not in {"review_pending", "approved", "rejected"}:
        abort(400)
    n = request.args.get("page", 0, type=int)
    if not 0 <= n <= 100:
        abort(400)
    rows = rest(config, TABLE, where={"status": "eq." + status, "select": FIELDS,
        "order": "created_at.desc,id", "limit": "21", "offset": str(n * 20)})
    return page("Bayaran ZIP Transisi · Tanpa akaun", "admin", orders=rows[:20],
                more=len(rows)>20, status_label=status, page=n)


def validated_proof(config, item):
    mime = item["receipt_mime"]
    ext = legacy.CONTENT_TYPES.get(mime)
    digest = item["receipt_sha"]
    if not ext or not re.fullmatch(r"[a-f0-9]{64}", digest or ""):
        abort(409)
    expected = "transisi-guest/" + item["id"] + "/" + digest + ext
    if item["receipt_path"] != expected:
        abort(409)
    try:
        raw = legacy._receipt(config, "GET", expected)
    except (OSError, legacy.ProfileUnavailable):
        abort(503)
    try:
        valid = legacy._validate_receipt(raw, mime) == ext
    except ValueError:
        valid = False
    if not valid or hashlib.sha256(raw).hexdigest() != digest:
        abort(409)
    return raw, mime, ext


@bp.get(HOME + "/admin/<uuid:order_id>/resit")
def admin_proof(order_id):
    config, _ = guest_admin()
    item = row(config, order_id)
    raw, mime, ext = validated_proof(config, item)
    response = Response(raw, mimetype=mime)
    response.headers["Content-Disposition"] = 'attachment; filename="resit-transisi' + ext + '"'
    response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


def send_approval(config, item):
    if item["sent_at"] or item.get("send_claimed_at"):
        return
    if int(time()) > item["approved_issued_at"] + 6 * 86400:
        abort(409)
    # Reserve before SMTP. An ambiguous transport error keeps the claim, rather
    # than risk a duplicate send; admin can reconcile in the Gmail Sent folder.
    claimed_at = now_iso()
    filters = {"id": "eq." + item["id"], "status": "eq.approved",
               "sent_at": "is.null", "send_claimed_at": "is.null", "select": FIELDS}
    claimed = rest(config, TABLE, method="PATCH", where=filters,
                   data={"send_claimed_at": claimed_at})
    if len(claimed) != 1:
        return
    try:
        send_message(item, "download")
    except (OSError, ValueError):
        return
    change(config, item, "approved", {"sent_at": now_iso()})


@bp.post(HOME + "/admin/<uuid:order_id>/semak")
def admin_review(order_id):
    config, uid = guest_admin()
    legacy.post_limit(4096)
    item = row(config, order_id)
    if item["status"] != "review_pending" or request.form.get("proof") != item["receipt_sha"]:
        abort(409)
    decision = request.form.get("decision")
    if decision not in {"approved", "rejected"}:
        abort(400)
    patch = {"status": decision, "reviewer_id": uid, "reviewed_at": now_iso()}
    if decision == "approved":
        raw = request.form.get("bank_ref", "").upper()
        if len(raw)>80 or re.search(r"[^A-Z0-9 ._/-]", raw) or request.form.get("confirm") != "1":
            abort(400)
        bank = re.sub(r"[ ._/-]", "", raw)
        if not legacy.REF.fullmatch(bank):
            abort(400)
        validated_proof(config, item)
        if legacy._rakan_receipt_exists(config, item["receipt_sha"]) or legacy._rest(config, "GET", {
           "select": "id", "or": "(bank_ref.eq." + bank + ",receipt_sha.eq." + item["receipt_sha"] + ")",
           "limit": "1"}):
            abort(409)
        patch.update(bank_ref=bank, approved_revision=token_hex(16), approved_issued_at=int(time()))
    item = change(config, item, "review_pending", patch)
    if decision == "approved":
        send_approval(config, item)
    return redirect(url_for("transisi_guest.admin", status=decision), code=303)


@bp.post(HOME + "/admin/<uuid:order_id>/hantar")
def admin_deliver(order_id):
    config, _ = guest_admin()
    legacy.post_limit(4096)
    item = row(config, order_id)
    if item["status"] != "approved":
        abort(409)
    send_approval(config, item)
    return redirect(url_for("transisi_guest.admin", status="approved"), code=303)
