"""Account-free support isolated from Transisi orders and payment decisions."""
from collections import OrderedDict
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import hmac
import os
import re
from secrets import token_hex, token_urlsafe
from threading import Lock
from time import time, monotonic
from urllib.error import HTTPError
from uuid import UUID, uuid4

from flask import Blueprint, Response, abort, redirect, render_template_string, request
from werkzeug.exceptions import HTTPException

from web import transisi_zip_sales as legacy
from web.teacher_profile_routes import _config
from web.transisi_guest_protocol import SECONDS, rate_key, read_token, signed_token

bp = Blueprint("support", __name__)
HOME = "/transisi-tahun-1/bantuan"
ADMIN = HOME + "/admin"
COOKIE = "__Secure-cikgulaju-transisi-support"
THREADS = "transisi_support_threads"
MESSAGES = "transisi_support_messages"
THREAD_FIELDS = "id,revision,issued_at,order_ref,updated_at,waiting_admin"
REF = re.compile(r"TR-[A-F0-9]{16}\Z")
EMAIL = re.compile(
    r"[A-Za-z0-9_+!#$%&'*/=?^{}~.-]{1,64}@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z"
)
HASH = re.compile(r"[a-f0-9]{64}\Z")
LIMITS = OrderedDict()
LOCK = Lock()


def secret():
    master = os.environ.get("CIKGULAJU_WEB_SESSION_SECRET", "").encode()
    if len(master) < 32:
        abort(503)
    return hmac.digest(master, b"CikguLaju / standalone Transisi support capability / v1", "sha256")


def client_key():
    # Use only the application's trusted socket/proxy address, not user headers.
    return rate_key(secret(), request.remote_addr or "unknown", int(time() // 86400))


def throttle(kind, key, maximum):
    # Bounded per-process read/front-door protection; write and file quotas
    # remain globally enforced in PostgreSQL across workers.
    slot = int(monotonic() // 60)
    with LOCK:
        for k, v in list(LIMITS.items())[:32]:
            if v[0] < slot:
                LIMITS.pop(k)
        entry = (kind, key)
        bucket, count = LIMITS.get(entry, (slot, 0))
        if bucket != slot:
            count = 0
        if count >= maximum or (entry not in LIMITS and len(LIMITS) >= 4096):
            abort(429)
        LIMITS[entry] = (slot, count + 1)
        LIMITS.move_to_end(entry)


def storage_config():
    cfg = _config()
    if not cfg or not cfg.get("supabase_url") or not cfg.get("supabase_key"):
        abort(503)
    return cfg


def rest(cfg, resource, **kwargs):
    # Reuse the existing service-role REST transport, not any order lookup.
    from web.transisi_guest_checkout import rest as transport
    return transport(cfg, resource, **kwargs)


def thread(cfg, key, *, admin=False):
    rows = rest(cfg, THREADS, where={
        "id": "eq." + str(key), "first_sent": "eq.true", "select": THREAD_FIELDS + (",reply_email" if admin else ""), "limit": "1"
    })
    now = int(time())
    if not isinstance(rows, list) or len(rows) != 1 or not now - SECONDS < rows[0]["issued_at"] <= now:
        abort(404)
    return rows[0]


def ticket(cfg, token):
    try:
        key, revision = read_token(secret(), token)
    except (TypeError, ValueError):
        abort(404)
    throttle("ticket", key, 70)
    item = thread(cfg, key)
    if not hmac.compare_digest(item["revision"], revision):
        abort(404)
    return item


def cap(item):
    return signed_token(secret(), item["id"], item["revision"], item["issued_at"])


def set_ticket(item, response):
    remaining = min(SECONDS, item["issued_at"] + SECONDS - int(time()))
    if remaining <= 0:
        abort(404)
    response.set_cookie(COOKIE, cap(item), max_age=remaining, secure=True, httponly=True,
                        samesite="Strict", path=HOME + "/")
    return response


def messages(cfg, key):
    rows = rest(cfg, MESSAGES, where={"thread_id": "eq." + str(key), "state": "eq.sent",
        "select": "id,author,body,file_mime,created_at", "order": "created_at.asc,id.asc", "limit": "80"},
        limit=1_500_000)
    if not isinstance(rows, list):
        abort(503)
    return rows


PAGE = r"""<!doctype html><html lang=ms><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>{{title}} · CikguLaju</title>
<style nonce="{{nonce}}">
body{font:16px/1.55 system-ui,sans-serif;max-width:700px;margin:auto;padding:16px;color:#173d37;background:#f5f9f6}
main{padding:clamp(16px,4vw,30px);background:#fff;border:1px solid #cce4dc;border-radius:16px} label{display:block;margin:12px 0}
input,textarea{display:block;box-sizing:border-box;width:100%;padding:10px;font:inherit}textarea{min-height:85px}
button,a.action{padding:10px 14px;border:none;border-radius:8px;background:#087568;color:#fff;font:inherit;font-weight:700;text-decoration:none}
a{color:#075349}article{margin:12px 0;padding:10px 13px;background:#f4f8f6;border:1px solid #d6e7df;border-radius:12px}
article p{white-space:pre-wrap;overflow-wrap:anywhere}a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid #c16609;outline-offset:3px}
.transisi-nav{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 16px}.transisi-nav a{padding:8px 14px;border-radius:8px;border:1px solid #a8c9bf;text-decoration:none;font-weight:700}.transisi-nav [aria-current="page"]{background:#087568;color:#fff}
</style><main>
<a href="{{back}}">Kembali</a><h1>{{title}}</h1>
{% if mode=='inbox' or (mode=='chat' and admin) %}<nav class="transisi-nav" aria-label="Urus Transisi"><a href="/transisi-tahun-1/beli/admin">Pesanan</a><a href="/transisi-tahun-1/bantuan/admin" aria-current="page">Chat</a></nav>{% endif %}
{% if notice %}<p role=status>{{notice}}</p>{% endif %}
{% if mode=='start' %}
<p>Tak perlu log masuk. Beritahu admin jika pautan pesanan hilang atau ada masalah bayaran. Jika masih guna pelayar yang sama, cuba <a href="{{home}}/chat">Buka semula chat bantuan</a>.</p>
<p>Jangan kongsi kata laluan, PIN, OTP atau pautan pesanan peribadi. Kod pesanan tidak memberi akses kepada pesanan atau fail.</p>
<form method=post action="{{home}}" enctype=multipart/form-data>
<label>E-mel untuk balasan (pilihan) <input type=email name=reply_email maxlength=254 autocomplete=email aria-describedby=email-hint></label>
<p id=email-hint>Admin boleh hubungi anda melalui e-mel ini. Tiada akaun diperlukan. Simpan pautan chat untuk semak balasan.</p>
<label>Kod pesanan (jika masih ada) <input name=order_ref maxlength=19 placeholder="TR-..."></label>
{% elif mode=='resume' %}
<form id=resume method=post action="{{home}}/sambung"><input type=hidden id=token name=token></form>
<p id=resume-status role=status>Menyemak pautan chat…</p>
<noscript><p>Aktifkan JavaScript untuk membuka pautan chat.</p></noscript>
<script nonce="{{nonce}}">
const cap=location.hash.slice(1);
history.replaceState(null,"",location.pathname);
if(/^[a-zA-Z0-9_.-]{60,125}$/.test(cap)){
 document.getElementById("token").value=cap;document.getElementById("resume").submit();
}else document.getElementById("resume-status").textContent="Pautan chat tidak tersedia. Cuba buka chat pada pelayar asal.";
</script>
<p><a href="{{home}}/chat">Buka semula chat bantuan</a> · <a href="{{home}}">Mulakan chat baharu</a></p>
{% elif mode=='inbox' %}
<p>Inilah mesej bantuan Transisi tanpa akaun. Kod yang diberikan tetamu belum disahkan.</p>
{% for item in inbox %}<article><a href="{{home}}/admin/{{item.id}}">Buka chat {{item.id[:8]}}</a>
 · {% if item.waiting_admin %}Menunggu balasan{% else %}Sudah dibalas{% endif %}
{% if item.order_ref %}<br>Kod diberi tetamu: {{item.order_ref}}{% endif %}</article>
{% else %}<p>Tiada chat bantuan.</p>{% endfor %}
{% if next_page is not none %}<a href="?page={{next_page}}">Halaman seterusnya</a>{% endif %}
{% elif mode=='chat' %}
{% if saved %}
<label>Pautan chat peribadi <input id=secret-link readonly value="{{saved}}"></label>
<button type=button id=copy-link>Salin pautan chat</button><p id=copy-result role=status></p>
<script nonce="{{nonce}}">
document.getElementById("copy-link").addEventListener("click",async()=>{
 const field=document.getElementById("secret-link"), message=document.getElementById("copy-result");
 try{await navigator.clipboard.writeText(field.value);message.textContent="Pautan disalin.";}
 catch{field.select();message.textContent="Salin pautan yang dipilih.";}
});
</script>
<p>Simpan pautan ini dan jangan kongsi. Buka semula untuk baca balasan admin. Pautan sah sehingga 30 hari dan tidak membuka pesanan atau fail ZIP.</p>
{% endif %}
{% if admin and item.reply_email %}<p>E-mel untuk balasan (diberi tetamu, belum disahkan): <span dir=ltr>{{item.reply_email}}</span></p>{% endif %}
{% if item.order_ref %}<p>Kod pesanan diberi tetamu (belum disahkan): {{item.order_ref}}</p>{% endif %}
{% for msg in chat %}<article><strong>{{'Admin CikguLaju' if msg.author=='admin' else 'Tetamu'}}</strong>
<p dir=auto>{{msg.body}}</p>
{% if msg.file_mime %}<a href="{{address}}/fail/{{msg.id}}">Muat turun lampiran</a>{% endif %}
</article>{% endfor %}
<p><a href="{{address}}">Muat semula dan semak balasan</a></p>
<form method=post action="{{address}}" enctype=multipart/form-data>
{% endif %}
{% if mode in ('start','chat') %}
<label>{{'Mesej kepada admin' if mode=='start' else 'Balasan'}} <textarea required name=body maxlength=2000></textarea></label>
{% if not admin %}<label>Lampiran jika perlu (JPG, PNG, WEBP, PDF hingga 4 MB)
<input type=file name=attachment accept="image/jpeg,image/png,image/webp,application/pdf"></label>{% endif %}
<button>Hantar mesej</button></form>
{% endif %}</main></html>"""


def page(title, mode="", code=200, **kwargs):
    nonce = token_urlsafe(24)
    html = render_template_string(PAGE, title=title, mode=mode, home=HOME, nonce=nonce,
        back=kwargs.pop("back", "/transisi-tahun-1/beli"), **kwargs)
    response = Response(html, code, mimetype="text/html")
    response.headers["Content-Security-Policy"] = (f"default-src 'none'; script-src 'nonce-{nonce}'; "
         f"style-src 'nonce-{nonce}'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
    return response


@bp.after_request
def response_headers(response):
    response.headers.update({"Cache-Control":"private, no-store", "X-Content-Type-Options":"nosniff",
        "X-Robots-Tag":"noindex, nofollow", "Referrer-Policy":"same-origin",
        "Cross-Origin-Resource-Policy":"same-origin"})
    return response


@bp.errorhandler(HTTPException)
def generic(error):
    notices = {400:"Semak mesej, alamat e-mel atau lampiran dan cuba semula.",
               401:"Akses tidak tersedia.", 403:"Akses tidak tersedia.",
               404:"Chat atau pautan tidak tersedia.", 413:"Fail terlalu besar (had 4 MB).",
               429:"Terlalu banyak percubaan. Cuba lagi kemudian."}
    return page("Chat Admin Transisi", code=error.code,
                notice=notices.get(error.code,"Chat belum tersedia. Cuba sebentar lagi."))


def get_form(admin=False, start=False):
    legacy.post_limit(legacy.MAX_RECEIPT + 16384 if not admin else 16384)
    if any(len(request.form.getlist(k)) != 1 for k in request.form):
        abort(400)
    if set(request.form) - ({"body", "order_ref", "reply_email"} if start else {"body"}) or set(request.files) - {"attachment"}:
        abort(400)
    body = request.form.get("body","").strip()
    if not 1 <= len(body) <= 2000 or any(ord(c)<32 and c not in "\n\r\t" for c in body):
        abort(400)
    file = request.files.getlist("attachment")
    if len(file) > 1 or (admin and file):
        abort(400)
    if not file or not file[0].filename:
        return body, None, None, None
    raw = file[0].read(legacy.MAX_RECEIPT + 1)
    try:
        ext = legacy._validate_receipt(raw, file[0].mimetype)
    except ValueError:
        abort(400)
    mime = legacy.MIME_INVERSE[ext]
    return body, raw, mime, sha256(raw).hexdigest()


def path(thread_id, msg_id, mime):
    return "transisi-support/" + str(UUID(thread_id)) + "/" + str(UUID(msg_id)) + legacy.CONTENT_TYPES[mime]


def reply_email():
    email = request.form.get("reply_email", "").strip()
    if not email:
        return None
    local = email.split("@", 1)[0]
    if len(email) > 254 or not EMAIL.fullmatch(email) or ".." in local or local.startswith(".") or local.endswith("."):
        abort(400)
    return email


def send_admin_notice(message):
    from web.web_payment_routes import _send_optional_admin_receipt_notice
    return _send_optional_admin_receipt_notice(message)


def notify_admin_of_guest_chat(key):
    # Use the same verified destination as receipts. Do not send customer data,
    # a guest capability, or a receipt; the admin URL still requires sign-in.
    url = legacy.BASE + ADMIN + "/" + str(UUID(key))
    return send_admin_notice(
        "Mesej baharu di Chat Admin Transisi. Buka chat untuk balas: " + url
    )


def write(cfg, item, data, new=False, role="guest"):
    body, raw, mime, digest = data
    key, msg_id = item["id"], str(uuid4())
    args = {"p_thread":key,"p_id":msg_id,"p_author":role,"p_body":body,
            "p_ip":client_key(),"p_mime":mime,"p_sha":digest,
            "p_revision":item["revision"] if new else None,"p_issued":item["issued_at"] if new else None,
            "p_ref":item.get("order_ref") if new else None}
    rpc = "rpc/reserve_transisi_support"
    if new and item.get("reply_email"):
        rpc += "_with_email"
        args["p_email"] = item["reply_email"]
    if rest(cfg,rpc,method="POST",data=args) is not True:
        abort(429)
    if raw is None:
        if role == "guest":
            notify_admin_of_guest_chat(key)
        return
    finish = {"p_thread":key,"p_id":msg_id,"p_ok":True}
    try:
        legacy._receipt(cfg, "POST", path(key, msg_id, mime), raw, mime)
    except (HTTPError, OSError, ValueError, legacy.ProfileUnavailable):
        finish["p_ok"] = False
        rest(cfg,"rpc/finish_transisi_support",method="POST",data=finish)
        # No user-facing link exists for a failed/ambiguous upload. Never
        # delete on ambiguous provider results: a later receipt reference
        # must not be broken by client retries.
        abort(503)
    if rest(cfg,"rpc/finish_transisi_support",method="POST",data=finish) is not True:
        abort(503)
    if role == "guest":
        notify_admin_of_guest_chat(key)


@bp.route(HOME, methods=["GET", "POST"])
def start():
    if request.method == "GET":
        return page("Chat Admin Transisi", "start", admin=False)
    throttle("create", client_key(), 5)
    throttle("create", "all", 45)
    data = get_form(start=True)
    ref = request.form.get("order_ref","").strip().upper()
    if ref and not REF.fullmatch(ref):
        abort(400)
    cfg = storage_config()
    item = {"id":str(uuid4()),"revision":token_hex(16),"issued_at":int(time()),"order_ref":ref or None,"reply_email":reply_email()}
    write(cfg,item,data,new=True)
    return set_ticket(item, redirect(HOME+"/chat", code=303))


@bp.route(HOME+"/sambung", methods=["GET", "POST"])
def resume():
    if request.method == "GET":
        return page("Sambung Chat Admin", "resume")
    throttle("resume", client_key(), 15)
    legacy.post_limit(4096)
    if set(request.form) != {"token"} or len(request.form.getlist("token")) != 1:
        abort(400)
    return set_ticket(ticket(storage_config(),request.form.get("token","")),
                      redirect(HOME+"/chat",code=303))


@bp.route(HOME+"/chat", methods=["GET","POST"])
def chat():
    throttle("read", client_key(), 80)
    cfg = storage_config()
    item = ticket(cfg,request.cookies.get(COOKIE,""))
    if request.method == "POST":
        write(cfg,item,get_form())
        return redirect(HOME+"/chat",code=303)
    return page("Chat Admin Transisi","chat",item=item,chat=messages(cfg,item["id"]),admin=False,
                address=HOME+"/chat",saved=legacy.BASE+HOME+"/sambung#"+cap(item))


def attachment(cfg, key, msg_id):
    rows = rest(cfg,MESSAGES,where={"id":"eq."+str(msg_id),"thread_id":"eq."+key,
        "state":"eq.sent","select":"file_mime,file_sha","limit":"1"})
    mime = rows[0]["file_mime"] if len(rows)==1 else None
    if mime not in legacy.CONTENT_TYPES or not HASH.fullmatch(rows[0]["file_sha"] or ""):
        abort(404)
    extension = legacy.CONTENT_TYPES[mime]
    try:
        raw = legacy._receipt(cfg,"GET",path(key,str(msg_id),mime))
        valid = legacy._validate_receipt(raw,mime)==extension
    except (HTTPError, OSError, ValueError, legacy.ProfileUnavailable):
        abort(404)
    if not valid or not hmac.compare_digest(sha256(raw).hexdigest(),rows[0]["file_sha"]):
        abort(404)
    response = Response(raw,mimetype=mime)
    response.headers.update({"Content-Disposition":'attachment; filename="lampiran-transisi'+extension+'"',
                             "Content-Security-Policy":"default-src 'none'; sandbox; frame-ancestors 'none'"})
    return response


@bp.get(HOME+"/chat/fail/<uuid:msg_id>")
def guest_attachment(msg_id):
    throttle("file",client_key(),10)
    cfg = storage_config()
    return attachment(cfg,ticket(cfg,request.cookies.get(COOKIE,""))["id"],msg_id)


@bp.get(ADMIN)
def inbox():
    cfg, _ = legacy.gate(admin=True)
    p = request.args.get("page",0,type=int)
    if not 0 <= p <= 20:
        abort(400)
    since = (datetime.now(timezone.utc)-timedelta(days=30)).isoformat()
    rows = rest(cfg,THREADS,where={"first_sent":"eq.true","created_at":"gt."+since,
        "select":"id,order_ref,waiting_admin","order":"waiting_admin.desc,updated_at.desc,id",
        "offset":str(p*20),"limit":"21"})
    return page("Chat Transisi Tanpa Akaun","inbox",back="/menu/pusat-admin",
                inbox=rows[:20],next_page=p+1 if len(rows)>20 and p<20 else None)


@bp.route(ADMIN+"/<uuid:key>", methods=["GET","POST"])
def admin_chat(key):
    cfg, _ = legacy.gate(admin=True)
    item = thread(cfg,key,admin=True)
    address = ADMIN+"/"+str(key)
    if request.method == "POST":
        write(cfg,item,get_form(admin=True),role="admin")
        return redirect(address,code=303)
    return page("Balas Chat Transisi","chat",back=ADMIN,item=item,
                chat=messages(cfg,item["id"]),admin=True,address=address)


@bp.get(ADMIN+"/<uuid:key>/fail/<uuid:msg_id>")
def admin_attachment(key,msg_id):
    cfg, _ = legacy.gate(admin=True)
    return attachment(cfg,thread(cfg,key)["id"],msg_id)

