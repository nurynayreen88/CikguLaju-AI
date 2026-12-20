"""Account-free, manually reviewed Transisi purchases; disabled by default."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import re
from secrets import token_hex, token_urlsafe
from functools import lru_cache
from time import time, monotonic
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from uuid import uuid4

from flask import Blueprint, Response, abort, jsonify, redirect, render_template_string, request, send_file, url_for

from web import transisi_zip_sales as legacy
from web import transisi_paid_link as paid
from web.teacher_profile_routes import _config
from web.transisi_guest_protocol import SECONDS, rate_key, read_token, signed_token

bp = Blueprint("transisi_guest", __name__)
from web.transisi_guest_support import bp as support_blueprint
bp.register_blueprint(support_blueprint)
HOME = "/transisi-tahun-1/beli"
TABLE = "transisi_guest_orders"
COOKIE = "__Secure-transisi_guest"
NAV = "/menu/pusat-admin"
FIELDS = "id,reference,revision,issued_at,status,receipt_path,receipt_mime,receipt_sha,amount_sen"
ORIGIN = legacy.BASE


def signing_key():
    master = os.environ.get("CIKGULAJU_WEB_SESSION_SECRET", "").encode()
    if len(master) < 32:
        return None
    return hmac.digest(master, b"CikguLaju / Transisi guest order only / v2", "sha256")


@lru_cache(maxsize=4)
def release_settings(slot):
    # No configuration changes or secrets required in Render. Only service_role
    # can read the one row, and application code has no endpoint to update it.
    config = _config()
    if not config or not signing_key():
        return {"state": "off"}
    try:
        rows = rest(config, "transisi_guest_release", where={
            "select": "state,promo_starts_at,promo_ends_at,promo_amount_sen", "slug": "eq.guest-link", "limit": "1"})
        return rows[0] if len(rows) == 1 else {"state": "off"}
    except Exception:
        return {"state": "off"}


def available():
    return release_settings(int(monotonic() // 20))["state"] == "open" and legacy.open_sales()


def existing_available():
    return release_settings(int(monotonic() // 20))["state"] in {"open", "fulfil_only"} and legacy.ready()


def displayed_price(settings, *, now=None):
    try:
        start = datetime.fromisoformat(settings.get("promo_starts_at") or "")
        end = datetime.fromisoformat(settings.get("promo_ends_at") or "")
        if start <= (now or datetime.now(timezone.utc)) < end:
            return settings.get("promo_amount_sen", 500) if settings.get("promo_amount_sen", 500) in (500, 800) else 1000
    except (TypeError, ValueError):
        pass
    return 1000


def require_open():
    if not available():
        abort(404)


def require_existing():
    if not existing_available():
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


def row(config, order_id, *, include_contact=False):
    fields = FIELDS + ",contact_email" if include_contact else FIELDS
    rows = rest(config, TABLE, where={"id": "eq." + str(order_id), "select": fields, "limit": "1"})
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


def use_token(config, entry):
    try:
        paid_link = entry.startswith(paid.PREFIX)
        order_id, revision = (paid.decode(signing_key(), entry) if paid_link
                              else read_token(signing_key() or b"", entry))
    except ValueError:
        abort(403)
    item = row(config, order_id)
    if (paid_link and item.get("status") != "approved") or not hmac.compare_digest(item["revision"], revision):
        abort(403)
    return item


def order_link(item):
    cap = (paid.encode(signing_key(), item) if item.get("status") == "approved"
           else signed_token(signing_key(), item["id"], item["revision"], item["issued_at"]))
    return ORIGIN + url_for("transisi_guest.resume") + "#" + cap


def set_order_cookie(item, response):
    if item.get("status") == "approved":
        cap = paid.encode(signing_key(), item)
        remaining = 7 * 86400
    else:
        cap = signed_token(signing_key(), item["id"], item["revision"], item["issued_at"])
        remaining = min(SECONDS, item["issued_at"] + SECONDS - int(time()))
    if remaining < 1:
        abort(403)
    response.set_cookie(COOKIE, cap, max_age=remaining, secure=True, httponly=True,
                        samesite="Strict", path=HOME + "/")
    return response


PAGE = r"""<!doctype html><html lang=ms><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>{{title}} · CikguLaju</title>
<style nonce="{{nonce}}">
#receipt-preview{width:min(92vw,680px);max-height:88vh;padding:18px;border:1px solid #c5d8d0;border-radius:12px;overflow:auto}
#receipt-preview::backdrop{background:rgba(21,44,39,.48)}
#receipt-preview img{display:block;max-width:100%;max-height:54vh;object-fit:contain;margin:12px auto}
#receipt-preview [hidden]{display:none!important}
#receipt-preview form{margin-top:12px}
body{font:16px/1.55 system-ui,sans-serif;max-width:660px;margin:auto;padding:16px;color:#173d37;background:#f5f9f6}
main{padding:clamp(16px,4vw,30px);background:white;border:1px solid #cce4dc;border-radius:16px}
label,details{display:block;margin:12px 0}img{display:block;max-width:min(100%,280px);margin:12px 0}
input:not([type=checkbox]){display:block;box-sizing:border-box;width:100%;max-width:100%;padding:10px;font:inherit}
#buyerMessage{display:block;box-sizing:border-box;width:100%;min-height:15em;padding:12px;font:inherit;line-height:1.5;resize:vertical;border:1px solid #a8c9bf;border-radius:8px;background:#f5f9f6;color:inherit}
.buyer-actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
button,a.action{display:inline-block;padding:10px 14px;border:none;border-radius:8px;background:#087568;color:white;font:inherit;font-weight:bold;text-decoration:none}a{color:#075349}
article{border-top:1px solid #cdede0;margin:12px 0;padding:12px 0}big{font-size:1.3rem;font-weight:bold}.warn{font-weight:bold;color:#8c3b12}
.transisi-nav{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 16px}.transisi-nav a{padding:8px 14px;border-radius:8px;border:1px solid #a8c9bf;text-decoration:none;font-weight:700}.transisi-nav [aria-current="page"]{background:#087568;color:#fff}
</style>
<main><a href="{{back}}">{{back_label}}</a><h1>{{title}}</h1>
{% if mode in ('admin','admin-link') %}<nav class="transisi-nav" aria-label="Urus Transisi"><a href="/transisi-tahun-1/beli/admin" aria-current="page">Pesanan</a><a href="/transisi-tahun-1/bantuan/admin">Chat</a></nav>{% endif %}
{% if message %}<p role=status>{{message}}</p>{% endif %}
{% if mode in ('start','resume','order') %}<p><a href="/transisi-tahun-1/bantuan">Chat Admin tanpa log masuk</a></p>{% endif %}
{% if mode=='start' %}
<p><b>RM{{ price // 100 }} sekali bayar</b> · 133 RPH Word + 133 lembaran aktiviti murid untuk 4 minggu. Tak perlu daftar akaun. Sediakan alamat e-mel apabila menghantar resit.</p>
<p><a href="/contoh/transisi-tahun-1#contoh-rph">Lihat contoh RPH dan lembaran murid</a></p>
<form method=post><input type=hidden name=action value=start><button>Buat Pesanan</button></form>
<p>Selepas hantar resit, simpan pautan pesanan peribadi. Buka semula pautan itu untuk semak bayaran dan muat turun selepas admin luluskan. Pautan semakan awal sah 30 hari. Selepas bayaran disahkan, simpan pautan muat turun peribadi yang tidak luput.</p>
<p><a class="action" href="{{url_for('transisi_guest.resume')}}">Dah bayar? Sambung Pesanan</a></p>
{% elif mode=='resume' %}
<form method=post id=cap><input name=token type=hidden id=token>
<button disabled id=go>Buka Status Pesanan</button></form>
<p id=help>Buka pautan peribadi yang anda simpan semasa membuat pesanan. Jika anda masih menggunakan pelayar yang sama, cuba sambung di bawah. Jika pautan hilang, hubungi Chat Admin. Jangan bayar semula.</p>
{% if has_saved_order %}<p id="same-device"><a class="action" href="{{url_for('transisi_guest.order')}}">Sambung di Peranti Ini</a></p>{% endif %}
<script nonce="{{nonce}}">
const token=location.hash.slice(1);
if (/^[a-f0-9]{32}\.[a-f0-9]{32}\.[0-9]{1,11}\.[A-Za-z0-9_-]{43}$/.test(token) || /^paid1:[A-Za-z0-9_.-]{20,230}$/.test(token)) {
  document.getElementById("token").value=token;
  document.getElementById("go").disabled=false;
  document.getElementById("help").textContent="Tekan butang untuk semak status.";
  const sameDevice=document.getElementById("same-device");
  if (sameDevice) sameDevice.hidden=true;
  history.replaceState(null,"",location.pathname);
}
</script>
{% elif mode=='order' %}
<p><b>Kod pesanan: {{order.reference}}</b></p>
{% if order.status == "approved" %}<p>Simpan pautan muat turun ini. Ia tidak luput dan khusus untuk pesanan anda.</p>{% endif %}
<label>Pautan pesanan peribadi <input readonly id=orderLink value="{{saved_link}}" aria-label="Pautan pesanan peribadi"></label>
<button type=button id=copyLink>Salin Pautan Pesanan</button><p id=linkResult role=status></p>
<p class="warn">Jangan tutup halaman ini sebelum simpan pautan pesanan.</p>
<p>Tekan <b>Salin Pautan Pesanan</b> dan simpan pautan itu. Jangan kongsi pautan ini; sesiapa yang memilikinya boleh mengakses pesanan.</p>
<p>Cara paling cepat ialah buka semula pautan yang disimpan. Admin juga boleh menghantar pautan pesanan secara manual melalui e-mel selepas bayaran disahkan.</p>
<script nonce="{{nonce}}">
document.getElementById("copyLink").addEventListener("click",async()=>{
 const f=document.getElementById("orderLink");
 try { await navigator.clipboard.writeText(f.value); document.getElementById("linkResult").textContent="Pautan disalin."; }
 catch { f.select(); document.getElementById("linkResult").textContent="Salin pautan yang dipilih."; }
});
</script>
{% if order.status=='open' %}
<p><strong>Sudah bayar?</strong> Terus ke langkah 3 dan 4 untuk masukkan e-mel dan muat naik resit. Jangan bayar sekali lagi.</p>
<p>1. Salin kod pesanan ini ke ruangan <b>Reference / Payment Details</b> dalam aplikasi pembayaran. Jika ruangan itu tiada, imbas QR menggunakan aplikasi bank yang menyediakan ruangan rujukan.</p>
<label>Reference bayaran <input readonly id=ref value="{{order.reference}}"></label><button type=button id=copy>Salin Reference</button><p id=copied role=status></p>
<script nonce="{{nonce}}">
document.getElementById("copy").addEventListener("click",async()=>{
  const f=document.getElementById("ref");
  try { await navigator.clipboard.writeText(f.value); document.getElementById("copied").textContent="Kod disalin."; }
  catch { f.select(); document.getElementById("copied").textContent="Salin kod yang dipilih."; }
});
</script>
<p>2. Bayar <b>RM{{ order.amount_sen // 100 }}.00</b> melalui QR DuitNow atau pautan Touch ’n Go. Pilih satu cara sahaja.</p>
<img alt="Kod QR DuitNow untuk Modul Transisi" src="{{url_for('transisi_guest.qr')}}">
<p><a class="action" href="https://payment.tngdigital.com.my/sc/bDLocm2K1n" target="_blank" rel="noopener noreferrer external" referrerpolicy="no-referrer">Buka Pautan Bayaran Touch ’n Go</a></p>
<p>Selepas bayar, kembali ke halaman pesanan ini untuk menghantar resit.</p>
<form method=post action="{{url_for('transisi_guest.receipt')}}" enctype=multipart/form-data>
<label for="contactEmail">3. Alamat e-mel</label>
<input id="contactEmail" required type="email" name="contact_email" maxlength="254" autocomplete="email" aria-describedby="emailHelp">
<p id="emailHelp">Admin boleh gunakan e-mel ini untuk menghantar pautan pesanan secara manual selepas bayaran disahkan, atau membantu jika ada masalah dengan pesanan.</p>
<label>4. Muat naik resit bayaran (PDF atau gambar, sehingga 4 MB) <input required type=file name=receipt accept="image/png,image/jpeg,image/webp,application/pdf"></label>
<button>Hantar Resit</button></form>
{% elif order.status=='review_pending' %}
<p role="status"><strong>Resit diterima. Menunggu semakan admin.</strong></p>
<p>Tekan <b>Semak Status Bayaran</b> untuk kemas kini halaman ini, atau buka semula pautan pesanan nanti. Selepas bayaran diluluskan, butang <b>Muat Turun ZIP Bahan Transisi</b> akan muncul di sini. Tak perlu log masuk atau bayar semula.</p>
<p><a class="action" href="{{url_for('transisi_guest.order')}}">Semak Status Bayaran</a></p>
{% elif order.status=='approved' %}
<p>Bayaran {{order.reference}} disahkan.</p><form method=post action="{{url_for('transisi_guest.download')}}"><input type=hidden name=action value=download><button>Muat Turun ZIP Bahan Transisi</button></form>
{% else %}<p>Resit {{order.reference}} tidak diluluskan. Hubungi admin dengan kod pesanan dan resit asal. Jangan bayar semula.</p>{% endif %}
{% elif mode=='admin-link' %}
<p><strong>{{order.reference}}</strong> · {{order.status_text}}</p>
{% if buyer_message %}
<label for="buyerMessage"><strong>Mesej untuk pembeli</strong></label>
<textarea id="buyerMessage" readonly rows="10">{{buyer_message}}</textarea>
<div class="buyer-actions">
<button type=button id=adminCopyMessage>Salin Mesej dan Pautan</button>
{% if mailto %}<a class="action" id="openBuyerEmail" href="{{mailto}}">Buka E-mel</a>{% endif %}
</div>
<p id=adminCopyMessageResult role=status></p>
{% if mailto %}
<p><strong>E-mel pembeli:</strong> <span dir="ltr">{{order.contact_email}}</span>. Semak alamat dan mesej sebelum tekan Hantar.</p>
{% else %}<p>Tiada e-mel yang boleh digunakan pada pesanan ini. Salin mesej hanya jika anda sudah mengesahkan cara menghubungi pembeli.</p>{% endif %}
{% endif %}
<label>Pautan pesanan peribadi <input id=adminOrderLink readonly value="{{saved_link}}"></label>
<button type=button id=adminCopyLink>Salin Pautan Pesanan</button><p id=adminCopyResult role=status></p>
<p>Kongsi secara peribadi dengan pembeli yang sepadan. {% if expires_at %}Pautan ini tidak meluluskan bayaran dan tamat pada {{expires_at}}.{% else %}Pautan muat turun peribadi ini tidak luput.{% endif %}</p>
<p><a href="{{url_for('transisi_guest.admin')}}">Kembali ke senarai pesanan Transisi</a></p>
<script nonce="{{nonce}}">
document.getElementById("adminCopyLink").addEventListener("click",async()=>{
 const f=document.getElementById("adminOrderLink");
 const result=document.getElementById("adminCopyResult");
 try { await navigator.clipboard.writeText(f.value); result.textContent="Pautan pesanan disalin."; }
 catch { f.focus(); f.select(); result.textContent="Salin pautan yang dipilih."; }
});
const copyBuyer=document.getElementById("adminCopyMessage");
if(copyBuyer) copyBuyer.addEventListener("click",async()=>{
 const f=document.getElementById("buyerMessage");
 const result=document.getElementById("adminCopyMessageResult");
 try { await navigator.clipboard.writeText(f.value); result.textContent="Mesej dan pautan disalin."; }
 catch { f.focus(); f.select(); result.textContent="Salin mesej yang dipilih."; }
});
</script>
{% elif mode=='admin' %}
<p>Sahkan amaun yang tertera pada pesanan serta kod dalam Reference / Payment Details di bank sebelum meluluskan.</p>
<p><a href="?status=open">Belum hantar resit</a> · <a href="?status=review_pending">Menunggu</a> · <a href="?status=approved">Disahkan</a> · <a href="?status=rejected">Ditolak</a> · <a href="?status=all">Semua pesanan</a></p>
<form method=get action="{{url_for('transisi_guest.admin')}}">
<input type=hidden name=status value=all>
<label>Cari kod rujukan <input name=reference value="{{reference}}" maxlength=19 autocomplete=off placeholder="Kod pada transaksi bank"></label>
<button>Cari Pesanan</button></form>
{% for entry in orders %}<article><h2>{{entry.reference}}</h2>
<p>RM{{ entry.amount_sen // 100 }}.00 · {{entry.status_text}} · {{entry.created_local}}</p>
{% if entry.contact_email %}<p><strong>E-mel pembeli:</strong> {{entry.contact_email}}</p>{% endif %}
{% if entry.status=='open' %}<p>Belum hantar resit tidak bermakna belum bayar. Bandingkan rujukan transaksi bank dahulu.</p>{% endif %}
{% if entry.link_eligible %}
<form method=post action="{{url_for('transisi_guest.admin_order_link', order_id=entry.id)}}">
<input type=hidden name=action value=show_order_link><button type=submit>Dapatkan Pautan Pesanan</button></form>
{% elif entry.status!='rejected' %}<p>Pautan asal telah tamat.</p>{% endif %}
{% if entry.receipt_path %}
<a href="{{url_for('transisi_guest.admin_proof', order_id=entry.id)}}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer" class="action receipt-trigger"
 data-reference="{{entry.reference}}"
 data-kind="{{'image' if entry.receipt_mime in ('image/png','image/jpeg','image/webp') else 'pdf'}}">Lihat resit</a>
{% endif %}
{% if entry.status=='review_pending' %}
<form method=post data-receipt-review-form action="{{url_for('transisi_guest.admin_review', order_id=entry.id)}}">
<input type=hidden name=proof value="{{entry.receipt_sha}}">
<p>Semak pada rekod bank bahawa amaun dan Reference / Payment Details sepadan dengan pesanan {{entry.reference}}. Dengan menekan Sahkan Bayaran, anda mengesahkan semakan itu.</p>
<button type=submit name=decision value=approved_by_order_reference>Sahkan Bayaran</button>
<button name=decision value=rejected>Tolak Resit</button></form>
{% endif %}</article>{% else %}<p>Tiada pesanan dalam senarai ini.</p>{% endfor %}
{% if more %}<p><a href="{{url_for('transisi_guest.admin', status=status_label, page=page+1, reference=reference)}}">Halaman seterusnya</a></p>{% endif %}
<dialog id="receipt-preview" aria-labelledby="receipt-preview-title">
<h2 id="receipt-preview-title">Semak resit Transisi</h2>
<label>Reference bayaran (kod pesanan)
<input id="receipt-preview-ref" readonly></label>
<button type=button id="receipt-preview-copy">Salin Reference</button>
<p id="receipt-preview-status" role=status></p>
<img id="receipt-preview-image" alt="Gambar resit Transisi" referrerpolicy="no-referrer" hidden>
<p><a id="receipt-preview-open" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">Buka resit dalam tab baharu</a></p>
<section id="receipt-preview-review" aria-label="Tindakan semakan bayaran" hidden></section>
<form method=dialog><button type=submit>Tutup</button></form></dialog>
<script nonce="{{nonce}}">
const dialog=document.getElementById("receipt-preview");
const number=document.getElementById("receipt-preview-ref");
const picture=document.getElementById("receipt-preview-image");
const direct=document.getElementById("receipt-preview-open");
const copy=document.getElementById("receipt-preview-copy");
const status=document.getElementById("receipt-preview-status");
const reviewSlot=document.getElementById("receipt-preview-review");
let reviewForm=null, reviewAnchor=null;
if(typeof dialog.showModal==="function"){
 for(const link of document.querySelectorAll(".receipt-trigger"))link.addEventListener("click",event=>{
  if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  event.preventDefault();
  number.value=link.dataset.reference;
  status.textContent="";
  picture.hidden=link.dataset.kind!=="image";
  direct.textContent=picture.hidden?"Buka resit PDF dalam tab baharu":"Besarkan gambar resit dalam tab baharu";
  direct.href=link.href;
  if(!picture.hidden){status.textContent="Memuatkan gambar resit…";picture.src=link.href;}
  reviewForm=link.closest("article").querySelector("[data-receipt-review-form]");
  reviewSlot.hidden=!reviewForm;
  if(reviewForm){
   reviewAnchor=document.createComment("Tempat asal borang semakan");
   reviewForm.before(reviewAnchor);
   reviewSlot.append(reviewForm);
  }
  dialog.showModal();
 });
 picture.addEventListener("load",()=>{if(dialog.open&&!picture.hidden)status.textContent="";});
 picture.addEventListener("error",()=>{if(dialog.open&&!picture.hidden)status.textContent="Gambar belum dapat dipaparkan. Cuba buka dalam tab baharu.";});
 dialog.addEventListener("close",()=>{
  if(reviewAnchor&&reviewForm)reviewAnchor.replaceWith(reviewForm);
  reviewForm=null;reviewAnchor=null;reviewSlot.hidden=true;
  picture.hidden=true;picture.removeAttribute("src");direct.removeAttribute("href");number.value="";status.textContent="";
 });
 copy.addEventListener("click",async()=>{
   const value=number.value;
   try{await navigator.clipboard.writeText(value);if(dialog.open&&number.value===value)status.textContent="Reference disalin.";}
   catch{if(dialog.open&&number.value===value){number.select();status.textContent="Salin Reference yang dipilih.";}}
 });
}
</script>
{% endif %}</main></html>"""


def page(title, mode="", status=200, **context):
    nonce = token_urlsafe(24)
    back = legacy.HOME + "/admin" if mode in {"admin", "admin-link"} else "/contoh/transisi-tahun-1"
    body = render_template_string(PAGE, title=title, mode=mode, nonce=nonce, back=back,
                                  back_label="Kembali ke Bayaran ZIP Transisi" if mode in {"admin", "admin-link"}
                                  else "Lihat contoh Transisi", **context)
    out = Response(body, status, mimetype="text/html")
    out.headers["Content-Security-Policy"] = (f"default-src 'none'; style-src 'nonce-{nonce}'; "
        f"script-src 'nonce-{nonce}'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
    return out


@bp.after_request
def protect(response):
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.update({"Cache-Control": "private, no-store",
                             "X-Content-Type-Options": "nosniff", "X-Robots-Tag": "noindex, nofollow"})
    return response


@bp.get(HOME)
def start():
    if not available():
        return redirect("/menu/transisi-tahun-1#transisi-zip-bottom", code=302)
    return page("Beli Modul Transisi Tahun 1", "start", price=displayed_price(release_settings(int(monotonic() // 20))))


@bp.post(HOME)
def create():
    require_open()
    legacy.post_limit(4096)
    ip = request.remote_addr or "unknown"
    issued = int(time())
    item = dict(id=str(uuid4()), revision=token_hex(16), issued_at=issued,
                reference="TR-" + token_hex(8).upper())
    params = {"p_" + k: v for k,v in item.items()}
    params["p_ip_key"] = rate_key(signing_key(), ip, issued // 86400)
    if rest(conf(), "rpc/start_transisi_guest_order", method="POST", data=params) is not True:
        return page("Cuba sebentar lagi", status=429, message="Pesanan belum dibuat. Jangan bayar lagi.")
    return set_order_cookie(item, redirect(url_for("transisi_guest.order"), code=303))


@bp.route(HOME + "/status", methods=["GET", "POST"])
def resume():
    require_existing()
    if request.method == "GET":
        return page("Semak Status Pesanan", "resume", has_saved_order=bool(request.cookies.get(COOKIE)))
    legacy.post_limit(4096)
    item = use_token(conf(), request.form.get("token", ""))
    return set_order_cookie(item, redirect(url_for("transisi_guest.order"), code=303))


def order_cookie(config):
    return use_token(config, request.cookies.get(COOKIE, ""))


@bp.get(HOME + "/pesanan")
def order():
    require_existing()
    item = order_cookie(conf())
    return page("Pesanan ZIP Transisi", "order", order=item, saved_link=order_link(item))

@bp.get(HOME + "/qr")
def qr():
    require_existing()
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
    require_existing()
    legacy.post_limit(legacy.MAX_RECEIPT + 16384)
    config = conf()
    item = order_cookie(config)
    if item["status"] != "open":
        abort(409)
    contact_email = request.form.get("contact_email", "").strip()
    if (not 3 <= len(contact_email) <= 254
            or not re.fullmatch(r"[^\s@<>\x00-\x1f\x7f]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", contact_email)):
        return page("Pesanan ZIP Transisi", "order", status=400, order=item,
                    saved_link=order_link(item),
                    message="Masukkan alamat e-mel yang sah, pilih semula fail resit dan tekan Hantar Resit. Jangan bayar semula.")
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
    update = {"status": "review_pending", "receipt_path": path,
              "receipt_mime": mime, "receipt_sha": digest, "contact_email": contact_email}
    change(config, item, "open", update)
    legacy.notify_zip_receipt_saved("transisi_guest")
    return redirect(url_for("transisi_guest.order"), code=303)


@bp.post(HOME + "/muat-turun")
def download():
    require_existing()
    legacy.post_limit(4096)
    config = conf()
    item = order_cookie(config)
    if item["status"] != "approved":
        abort(403)
    try:
        pin = legacy._delivery_pin()
        archive = legacy._download_file(config, pin)
    except (OSError, ValueError, legacy.ProfileUnavailable):
        abort(503)
    archive, size = legacy.append_schedules(config, archive, pin["bytes"])
    response = send_file(archive, mimetype="application/zip", as_attachment=True,
                         download_name="CikguLaju-Modul-Transisi-Tahun-1.zip", conditional=False)
    response.content_length = size
    response.call_on_close(archive.close)
    return response

def guest_admin():
    account = legacy.gate(admin=True)
    require_existing()
    return account


@bp.get(HOME + "/admin/pending-count")
def admin_pending_count():
    config, _ = legacy.gate(admin=True)
    if request.args:
        abort(400)
    rows = rest(config, TABLE, where={
        "status": "eq.review_pending", "select": "id", "limit": "101",
    })
    if not isinstance(rows, list):
        abort(503)
    response = jsonify(pending=min(100, len(rows)), capped=len(rows) > 100)
    response.headers["Cache-Control"] = "private, no-store"
    return response


ADMIN_ORDER_STATUSES = {
    "open": "Belum hantar resit",
    "review_pending": "Resit menunggu semakan",
    "approved": "Bayaran disahkan",
    "rejected": "Resit ditolak",
}
MYT = timezone(timedelta(hours=8))


def _admin_order_display(item, now):
    expiry = int(item["issued_at"]) + SECONDS
    return {**item, "status_text": ADMIN_ORDER_STATUSES.get(item["status"], "Tidak diketahui"),
            "link_eligible": item["status"] == "approved" or (item["status"] in {"open", "review_pending"} and now < expiry),
            "created_local": datetime.fromtimestamp(int(item["issued_at"]), MYT).strftime("%d/%m/%Y %H:%M MYT")}


@bp.get(HOME + "/admin")
def admin():
    config, _ = guest_admin()
    status = request.args.get("status", "review_pending")
    if status not in {*ADMIN_ORDER_STATUSES, "all"}:
        abort(400)
    reference = request.args.get("reference", "").strip().upper()
    if reference and not re.fullmatch(r"TR-[A-F0-9]{16}", reference):
        abort(400, "Masukkan kod pesanan seperti dipaparkan pada urus niaga.")
    if reference:
        status = "all"
    n = request.args.get("page", 0, type=int)
    if not 0 <= n <= 100:
        abort(400)
    filters = {"select": FIELDS + ",contact_email", "order": "created_at.desc,id",
               "limit": "21", "offset": str(n * 20)}
    if status != "all":
        filters["status"] = "eq." + status
    if reference:
        filters["reference"] = "eq." + reference
    rows = rest(config, TABLE, where=filters)
    now = int(time())
    orders = [_admin_order_display(item, now) for item in rows[:20]]
    return page("Bayaran ZIP Transisi · Tanpa akaun", "admin", orders=orders,
                more=len(rows)>20, status_label=status, page=n, reference=reference)


@bp.post(HOME + "/admin/<uuid:order_id>/pautan")
def admin_order_link(order_id):
    config, _ = guest_admin()
    legacy.post_limit(4096)
    if request.form.get("action") != "show_order_link":
        abort(400)
    item = _admin_order_display(row(config, order_id, include_contact=True), int(time()))
    if not item["link_eligible"]:
        abort(410, "Pautan pesanan asal telah tamat atau pesanan ditolak.")
    expires_at = None if item["status"] == "approved" else datetime.fromtimestamp(
        int(item["issued_at"]) + SECONDS, MYT).strftime("%d/%m/%Y %H:%M MYT")
    saved_link = order_link(item)
    buyer_message = mailto = None
    if item["status"] == "approved":
        buyer_message = (
            "Terima kasih, cikgu, atas pembelian Modul Transisi Tahun 1 CikguLaju. "
            "Bayaran cikgu sudah disahkan.\n\n"
            "Buka pautan pesanan di bawah dan tekan Muat Turun ZIP Bahan Transisi "
            "untuk dapatkan RPH dan lembaran aktiviti.\n\n"
            + saved_link + "\n\nSimpan pautan ini untuk rujukan cikgu. Selamat menggunakan modul!"
        )
        email = item.get("contact_email")
        if isinstance(email, str) and 3 <= len(email) <= 254 and re.fullmatch(
            r"[^\s@<>\x00-\x1f\x7f]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", email
        ):
            mailto = ("mailto:" + quote(email, safe="@.+_-") + "?subject="
                      + quote("Pautan Modul Transisi Tahun 1 CikguLaju", safe="")
                      + "&body=" + quote(buyer_message.replace("\n", "\r\n"), safe=""))
    return page("Pautan Pesanan Transisi", "admin-link", order=item, saved_link=saved_link,
                expires_at=expires_at, mailto=mailto, buyer_message=buyer_message)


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
    response.headers.update({
        "Content-Disposition": 'inline; filename="resit-transisi' + ext + '"',
        "Content-Security-Policy": "default-src 'none'; sandbox; frame-ancestors 'none'",
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Referrer-Policy": "no-referrer",
        "X-Robots-Tag": "noindex, nofollow",
    })
    return response


@bp.post(HOME + "/admin/<uuid:order_id>/semak")
def admin_review(order_id):
    config, uid = guest_admin()
    legacy.post_limit(4096)
    item = row(config, order_id)
    if (item["status"] != "review_pending" or item["amount_sen"] not in (500, 800, 1000)
            or request.form.get("proof") != item["receipt_sha"]):
        abort(409)
    selection = request.form.get("decision")
    if selection not in {"approved_by_order_reference", "approved", "rejected"}:
        abort(400, "Pilihan semakan tidak sah. Buka semula pesanan.")
    decision = "rejected" if selection == "rejected" else "approved"
    patch = {"status": decision, "reviewer_id": uid, "reviewed_at": now_iso()}
    if decision == "approved":
        digest = item["receipt_sha"]
        validated_proof(config, item)
        if legacy._rakan_receipt_exists(config, digest):
            abort(409, "Resit ini sudah digunakan untuk bayaran lain.")
        other = legacy._rest(config, "GET", {"select": "id", "receipt_sha": "eq." + digest, "limit": "1"})
        if other:
            abort(409, "Resit ini sudah digunakan untuk bayaran lain.")
        if selection == "approved_by_order_reference":
            patch["review_method"] = "bank_order_reference"
        else:
            # Allow already-open legacy forms without changing how their bank reference is stored.
            raw = request.form.get("bank_ref", "").upper()
            if len(raw)>80 or re.search(r"[^A-Z0-9 ._/-]", raw) or request.form.get("confirm") != "1":
                abort(400, "Buka semula borang semakan dan semak rujukan bayaran.")
            bank = re.sub(r"[ ._/-]", "", raw)
            if not legacy.REF.fullmatch(bank):
                abort(400, "Buka semula borang semakan dan semak rujukan bayaran.")
            if legacy._rest(config, "GET", {"select": "id", "bank_ref": "eq." + bank, "limit": "1"}):
                abort(409, "Nombor transaksi ini sudah digunakan.")
            patch["bank_ref"] = bank
    change(config, item, "review_pending", patch)
    return redirect(url_for("transisi_guest.admin", status=decision), code=303)

