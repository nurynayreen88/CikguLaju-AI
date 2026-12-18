"""Standalone RM5 Word ZIP checkout, isolated from other CikguLaju products."""
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
import json
import os
import re
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from uuid import UUID, uuid4

from flask import Blueprint, abort, jsonify, render_template_string, request, Response

from web.transisi_zip_sales import (
    BASE, Conflict, ProfileUnavailable, buyer_gate, gate, post_limit,
    _http, _receipt, _rakan_receipt_exists, _shared_qr, _verify_bucket,
)
from web.web_payment_routes import CONTENT_TYPES, MAX_RECEIPT, _validate_receipt, notify_zip_receipt_saved

PREFIX = "/api/web/rph/zip-sale"
TABLE = "rph_zip_orders"
SALE_ENV = "CIKGULAJU_RPH_ZIP_SALE_OPEN"
QR_ENV = "CIKGULAJU_RPH_ZIP_STATIC_QR_SHA256"
PRICE = 500
HEX = re.compile(r"[0-9a-f]{64}\Z")
BANK_REF = re.compile(r"[A-Z0-9]{6,64}\Z")
FIELDS = "id,buyer_id,set_key,order_code,archive_sha,amount_sen,status,receipt_path,receipt_mime,receipt_sha"

def _now():
    return datetime.now(timezone.utc).isoformat()

@lru_cache(maxsize=8)
def _marker_pin(host, key, tick):
    bucket = "cikgulaju-materials"
    try:
        _verify_bucket(bucket, host, key)
        raw=_http({"supabase_url":host,"supabase_key":key},"GET",
                  "/storage/v1/object/authenticated/"+bucket+"/rph-zip-sales-rm5-open.json",limit=640)
        marker=json.loads(raw)
        if (type(marker) is dict and set(marker)=={"kind","amount_sen","qr_sha256"}
                and marker["kind"]=="rph-word-zip-rm5" and marker["amount_sen"]==PRICE):
            return marker["qr_sha256"]
    except (OSError,ValueError,TypeError,KeyError,ProfileUnavailable):
        pass
    return ""

def _pin(conf):
    status=os.environ.get(SALE_ENV)
    if status=="0":
        return ""
    h=(os.environ.get(QR_ENV,"") if status=="1" else
       _marker_pin(conf["supabase_url"],conf["supabase_key"],int(monotonic()//30)))
    return h if isinstance(h,str) and HEX.fullmatch(h) else ""

def _verified_qr(conf):
    pin = _pin(conf)
    if not pin:
        abort(404)
    try:
        image, mime = _shared_qr()
    except (OSError, ValueError, TypeError, ProfileUnavailable) as exc:
        raise ProfileUnavailable("QR RM5 belum tersedia.") from exc
    if sha256(image).hexdigest() != pin:
        raise ProfileUnavailable("QR RM5 belum disahkan.")
    return image, mime

def _rest(conf, table, method, where, body=None):
    try:
        raw = _http(conf, method, "/rest/v1/" + table + "?" + urlencode(where),
                    payload=json.dumps(body, separators=(",", ":")).encode() if body is not None else None,
                    headers={"Prefer":"return=representation"} if method != "GET" else None)
        result = json.loads(raw)
        if not isinstance(result, list) or any(not isinstance(x, dict) for x in result):
            raise ValueError()
        return result
    except HTTPError as exc:
        if exc.code in (409,412):
            raise Conflict() from None
        raise ProfileUnavailable("Rekod pembelian tidak tersedia.") from None
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ProfileUnavailable("Rekod pembelian tidak tersedia.") from exc

def _latest(conf, uid, sku):
    found=_rest(conf,TABLE,"GET",{"select":FIELDS,"buyer_id":f"eq.{uid}",
        "set_key":"eq."+sku,"order":"created_at.desc","limit":"1"})
    return found[0] if found else None

def _one(conf, order, uid=None):
    check={"select":FIELDS,"id":f"eq.{order}","limit":"1"}
    if uid is not None:
        check["buyer_id"]=f"eq.{uid}"
    found=_rest(conf,TABLE,"GET",check)
    if not found:
        abort(404)
    return found[0]

def _public(row):
    if row is None:
        return {"status":"available"}
    if row.get("amount_sen") != PRICE:
        raise ProfileUnavailable("Amaun pesanan tidak sah.")
    return {"status":row["status"], "order_id":row["id"], "code":row["order_code"],
            "amount_sen":PRICE}

def _path(uid, order, h, ext):
    if (type(uid) is not int or not 0 < uid < 10**19 or not isinstance(order, UUID)
            or not HEX.fullmatch(h) or ext not in CONTENT_TYPES.values()):
        raise ValueError("Bukti tidak sah.")
    return f"rph-zip-receipts/{uid}/{order}/{h}{ext}"

def _transisi_used(conf, column, value):
    return bool(_rest(conf,"transisi_zip_orders","GET",{
        "select":"id",column:"eq."+value,"limit":"1"}))

ADMIN_PAGE="""<!doctype html><html lang="ms"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Semak Bayaran Set ZIP RPH</title>
<h1>Semak Bayaran Set ZIP RPH</h1><p><a href="/menu/pusat-admin">Kembali ke Pusat Admin</a></p>
<p>Buka resit dan semak bayaran RM5 dengan rekod bank. Jika sepadan, tekan Sahkan Bayaran. Kelulusan hanya membuka set yang dibayar.</p>
<p><a href="{{base}}/admin/preview">Pratonton Pembeli RM5</a> · Semak QR tanpa pesanan atau transaksi sebenar.</p>
{% for row in rows %}
<article><h2>{{row.order_code}} / {{row.set_key}}</h2>
<details data-rph-receipt="{{base}}/admin/{{row.id}}/receipt">
<summary>Buka Resit</summary>
<div data-rph-receipt-content></div>
<form method="post" action="{{base}}/admin/{{row.id}}/review">
<input type="hidden" name="proof" value="{{row.receipt_sha}}">
<button name="decision" value="approve_by_order_reference">Sahkan Bayaran</button>
</form>
<form method="post" action="{{base}}/admin/{{row.id}}/review">
<button name="decision" value="reject">Tolak Resit</button>
</form></details></article>
{% else %}<p>Tiada resit menunggu semakan.</p>{% endfor %}
<script src="/assets/partner-word-zip.js" defer></script>
</html>"""

RECEIPT_PAGE = """<!doctype html><html lang="ms">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Semak Resit Set ZIP RPH</title>
<style>
body{margin:0;background:#f4f8f5;color:#183831;font:1rem system-ui,sans-serif}
main{max-width:42rem;margin:auto;padding:16px} h1{font-size:1.5rem}
a{color:#126457} nav{margin:16px 0;display:flex;gap:14px;flex-wrap:wrap}
img{width:100%;height:auto;display:block;background:#fff;border-radius:10px}
form{margin:16px 0} button{border:0;border-radius:10px;padding:14px 18px;
background:#0d6d5d;color:#fff;font:700 1rem system-ui,sans-serif;cursor:pointer}
</style>
<main>
<a href="{{base}}/admin">Kembali ke senarai bayaran</a>
<h1>Semak Resit Set ZIP RPH</h1>
<p>Amaun pesanan: <strong>RM5</strong></p>
{% if pages > 1 %}
<nav aria-label="Halaman resit">
{% if page_no > 1 %}<a href="?page={{page_no-1}}">Sebelum</a>{% endif %}
<span>Halaman {{page_no}} daripada {{pages}}</span>
{% if page_no < pages %}<a href="?page={{page_no+1}}">Seterusnya</a>{% endif %}
</nav>
{% endif %}
<img src="{{base}}/admin/{{order_id}}/receipt/image?page={{page_no}}" width="100%" alt="Resit bayaran, halaman {{page_no}}">
{% if pending %}
<p>Semak resit dengan rekod bank. Jika sepadan, tekan butang di bawah.</p>
<form method="post" action="{{base}}/admin/{{order_id}}/review">
<input type="hidden" name="proof" value="{{digest}}">
<button name="decision" value="approve_by_order_reference">Sahkan Bayaran</button>
</form>
{% else %}<p>{{status_label}}</p>{% endif %}
</main></html>"""


def _receipt_pdf_preview(raw, page_no=None):
    import fitz
    from math import isfinite
    try:
        with fitz.open(stream=raw,filetype="pdf") as doc:
            count=doc.page_count
            if doc.needs_pass or not 1<=count<=100:
                raise ValueError("PDF tidak dapat dipratonton")
            if page_no is None:
                return count
            if not 1<=page_no<=count:
                abort(404)
            page=doc.load_page(page_no-1)
            dimension=max(page.rect.width,page.rect.height)
            if not isfinite(dimension) or dimension<1:
                raise ValueError("Saiz halaman tidak sah")
            scale=min(3.0,1500.0/dimension)
            return page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csRGB,
                                   alpha=False).tobytes("png")
    except (ValueError,RuntimeError):
        abort(422,description="PDF resit tidak dapat dipaparkan.")


PREVIEW_PAGE = """<!doctype html><html lang="ms"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Pratonton Pembeli Set ZIP RPH</title>
<main><h1>Pratonton Pembeli Set ZIP RPH</h1>
<p><a href="{{base}}/admin">Kembali ke Semakan Resit</a></p>
<p><strong>Pratonton admin sahaja. Jangan imbas atau buat bayaran dari pratonton ini.</strong></p>
<form method="get">
<label>Set ZIP RPH <select name="set" required>
<option value="">Pilih set</option>
{% for sku, label in options %}<option value="{{sku}}"{% if sku == selected %} selected{% endif %}>{{label}}</option>{% endfor %}
</select></label> <button>Semak paparan pembeli</button></form>
{% if state == 'available' %}
<section><h2>Bayar RM5</h2><p>{{word_count}} RPH Word dalam satu ZIP</p>
{% if layout == 'tahun-unit' %}<p>Disusun ikut tahun dan unit.</p>{% endif %}
<p>Masukkan kod pesanan dalam ruangan Reference bank, kemudian bayar RM5.</p>
<p><strong>KOD CONTOH</strong> · Salin Kod Pesanan</p>
<img alt="Kod QR DuitNow bayaran RM5 disahkan" width="230" height="230" src="{{qr_url}}">
<p>Hantar Resit · Muat Semula Status Bayaran</p></section>
{% elif state == 'closed' %}<p>QR atau set belum tersedia untuk pembelian. Jangan buat bayaran dahulu.</p>{% endif %}
</main></html>"""

def make_sales_blueprint(packs, pack_ready, sign, retired=frozenset(), layout_pack=None):
    bp = Blueprint("standalone_rph_zip_sale", __name__)
    def picked(values):
        if not hasattr(values, "get"):
            abort(400)
        key = tuple(values.get(k) for k in ("curriculum","year","subject"))
        if not all(isinstance(x,str) for x in key) or key not in packs:
            abort(404)
        return key
    def by_row(row):
        key=tuple(row["set_key"].split("/"))
        if key not in packs:
            abort(404)
        return key
    @bp.errorhandler(ProfileUnavailable)
    def failed(_):
        return jsonify(error="Bayaran Set ZIP RPH belum tersedia. Jangan buat bayaran dahulu."),503
    @bp.errorhandler(Conflict)
    def conflict(_):
        return jsonify(error="Pesanan berubah atau resit ini sudah digunakan. Muat semula status."),409
    @bp.after_request
    def private(response):
        response.headers.update({"Cache-Control":"private, no-store","Vary":"Cookie",
            "X-Content-Type-Options":"nosniff","X-Robots-Tag":"noindex, nofollow",
            "Referrer-Policy":"no-referrer"})
        return response

    def sale_open_for_set(conf, key):
        if not _pin(conf) or not pack_ready(conf, key):
            return False
        _verified_qr(conf)
        return True

    @bp.get(PREFIX)
    def status():
        key=picked(request.args)
        conf,uid,account=buyer_gate()
        if account.get("rakan_pembangun") is True:
            return jsonify(status="included")
        active=_pin(conf)
        try:
            row=_latest(conf,uid,"/".join(key))
        except ProfileUnavailable:
            if not active:
                return jsonify(status="closed")
            raise
        if row and row["status"] in ("approved","pending"):
            return jsonify(_public(row))
        if key in retired and (not row or row["status"] != "awaiting_receipt"):
            return jsonify(status="bundle_only")
        if row and row["status"]=="awaiting_receipt" and not active:
            return jsonify(_public(row)|{"accept_receipt_only":True})
        if not active or not sale_open_for_set(conf,key):
            return jsonify(status="closed")
        return jsonify(_public(row))

    @bp.post(PREFIX+"/order")
    def order():
        post_limit(512)
        key=picked(request.get_json(silent=True))
        conf,uid,account=buyer_gate()
        if account.get("rakan_pembangun") is True:
            return jsonify(status="included")
        if not sale_open_for_set(conf,key):
            abort(404)
        sku="/".join(key);row=_latest(conf,uid,sku)
        if row and row["status"] in ("awaiting_receipt","pending","approved"):
            return jsonify(_public(row))
        if key in retired:
            abort(404)
        oid=uuid4()
        try:
            row,=_rest(conf,TABLE,"POST",{"select":FIELDS},{
                "id":str(oid),"buyer_id":uid,"set_key":sku,"archive_sha":packs[key][4],
                "amount_sen":PRICE,"order_code":"RZ"+oid.hex[:12].upper()})
        except Conflict:
            row=_latest(conf,uid,sku)
            if not row or row["status"]=="rejected":
                raise
        return jsonify(_public(row))

    @bp.get(PREFIX+"/<uuid:oid>/qr")
    def qr(oid):
        conf,uid,account=buyer_gate()
        row=_one(conf,oid,uid)
        if account.get("rakan_pembangun") is True or row["status"]!="awaiting_receipt":
            abort(404)
        key=by_row(row)
        if not pack_ready(conf,key):
            abort(409)
        raw,mime=_verified_qr(conf)
        return Response(raw,mimetype=mime)

    @bp.post(PREFIX+"/<uuid:oid>/receipt")
    def receipt(oid):
        post_limit(MAX_RECEIPT+65536)
        conf,uid,_=buyer_gate()
        row=_one(conf,oid,uid)
        if row["status"]!="awaiting_receipt" or row.get("amount_sen")!=PRICE:
            abort(409)
        item=request.files.get("receipt")
        if item is None:
            abort(400)
        mime=item.mimetype
        raw=item.stream.read(MAX_RECEIPT+1)
        if not raw or len(raw)>MAX_RECEIPT:
            abort(413)
        try:
            ext=_validate_receipt(raw,mime)
        except ValueError:
            abort(400)
        if ext not in CONTENT_TYPES.values():
            abort(400)
        mime=next(k for k,v in CONTENT_TYPES.items() if v==ext)
        h=sha256(raw).hexdigest()
        if _rakan_receipt_exists(conf,h) or _transisi_used(conf,"receipt_sha",h):
            raise Conflict()
        path=_path(uid,oid,h,ext)
        try:
            _receipt(conf,"POST",path,raw,mime)
        except HTTPError as e:
            if e.code not in (400,409) or sha256(_receipt(conf,"GET",path,mime=mime)).hexdigest()!=h:
                raise ProfileUnavailable("Resit tidak dapat disimpan.") from e
        out=_rest(conf,TABLE,"PATCH",{"id":f"eq.{oid}","buyer_id":f"eq.{uid}",
                  "status":"eq.awaiting_receipt","select":FIELDS},
                  {"status":"pending","receipt_path":path,"receipt_mime":mime,
                   "receipt_sha":h,"submitted_at":_now()})
        if len(out)!=1:
            raise Conflict()
        notify_zip_receipt_saved("rph_zip")
        return jsonify(_public(out[0]))

    @bp.post(PREFIX+"/<uuid:oid>/download")
    def download(oid):
        post_limit(512)
        conf,uid,_=buyer_gate()
        row=_one(conf,oid,uid)
        if row["status"]!="approved" or row.get("amount_sen")!=PRICE:
            abort(403)
        key=by_row(row)
        if not pack_ready(conf,key):
            abort(503)
        params=request.get_json(silent=True)
        pick=params.get("layout") if isinstance(params,dict) else None
        pack, layout = layout_pack(conf,key,pick) if layout_pack is not None else (packs[key],"asal")
        path,filename,count,_,checksum=pack
        return jsonify(url=sign(conf,path,filename),word_count=count,sha256=checksum,layout=layout)

    @bp.get(PREFIX+"/admin/link")
    def admin_link():
        gate(admin=True)
        return jsonify(available=True)

    @bp.get(PREFIX+"/admin/pending-count")
    def admin_pending_count():
        conf,_=gate(admin=True)
        rows=_rest(conf,TABLE,"GET",{"select":"id","status":"eq.pending","limit":"100"})
        return jsonify(pending=len(rows))

    @bp.get(PREFIX+"/admin/queue")
    def admin_queue():
        conf,_=gate(admin=True)
        status=request.args.get("status","pending")
        page=request.args.get("page","0")
        if status not in ("pending","approved","rejected") or not re.fullmatch(r"[0-9]{1,4}",page):
            abort(400)
        fields=("id","set_key","order_code","receipt_sha") if status=="pending" else ("id","set_key","order_code")
        rows=_rest(conf,TABLE,"GET",{"select":",".join(fields),"status":"eq."+status,
              "order":"submitted_at."+("asc" if status=="pending" else "desc")+",id.asc",
              "offset":str(int(page)*20),"limit":"21"})
        return jsonify(entries=[{f:row[f] for f in fields} for row in rows[:20]],
                       more=len(rows)>20)

    @bp.get(PREFIX+"/admin")
    def admin():
        conf,_=gate(admin=True)
        rows=_rest(conf,TABLE,"GET",{"select":"id,set_key,order_code,receipt_sha",
                    "status":"eq.pending","order":"submitted_at.asc","limit":"50"})
        return render_template_string(ADMIN_PAGE,rows=rows,base=PREFIX)

    def preview_key(selected):
        key = tuple(selected.split("/"))
        if key not in packs or key in retired:
            abort(404)
        return key

    @bp.get(PREFIX+"/admin/preview")
    def admin_preview():
        conf,_=gate(admin=True)
        selected=request.args.get("set","")
        state="choose"
        word_count=0
        layout="asal"
        if selected:
            key=preview_key(selected)
            state="closed"
            try:
                # Check the same order store and QR/pack gates without creating a buyer record.
                _rest(conf,TABLE,"GET",{"select":"id","limit":"0"})
                if sale_open_for_set(conf,key):
                    state="available"
                    word_count=packs[key][2]
                    if layout_pack is not None:
                        _,layout=layout_pack(conf,key,"tahun-unit")
            except ProfileUnavailable:
                pass
        return render_template_string(PREVIEW_PAGE,base=PREFIX,selected=selected,state=state,
            word_count=word_count,layout=layout,qr_url=PREFIX+"/admin/preview/qr?"+urlencode({"set":selected}),
            options=[("/".join(key),pack[1].removesuffix(".zip").replace("-"," ").title())
                     for key,pack in packs.items() if key not in retired])

    @bp.get(PREFIX+"/admin/preview/qr")
    def admin_preview_qr():
        conf,_=gate(admin=True)
        key=preview_key(request.args.get("set",""))
        if not _pin(conf) or not pack_ready(conf,key):
            abort(404)
        raw,mime=_verified_qr(conf)
        return Response(raw,mimetype=mime)

    def read_review_receipt(conf,oid):
        row=_one(conf,oid)
        if row["status"] not in ("pending","approved","rejected"):
            abort(404)
        digest=row["receipt_sha"]
        mime=row["receipt_mime"]
        extension=CONTENT_TYPES.get(mime)
        if not extension or row["receipt_path"]!=_path(row["buyer_id"],oid,digest,extension):
            abort(409)
        raw=_receipt(conf,"GET",row["receipt_path"],mime=mime)
        if sha256(raw).hexdigest()!=digest or _validate_receipt(raw,mime)!=extension:
            abort(409)
        return row,raw,mime,extension

    def receipt_page_number():
        page_number=request.args.get("page","1")
        if not re.fullmatch(r"[1-9][0-9]{0,2}",page_number):
            abort(404)
        return int(page_number)

    @bp.get(PREFIX+"/admin/<uuid:oid>/receipt")
    def proof(oid):
        conf,_=gate(admin=True)
        _,raw,mime,extension=read_review_receipt(conf,oid)
        return Response(raw,mimetype=mime,headers={"Content-Disposition":"attachment; filename=resit"+extension})

    @bp.get(PREFIX+"/admin/<uuid:oid>/receipt/preview")
    def preview_receipt(oid):
        conf,_=gate(admin=True)
        page_no=receipt_page_number()
        row,raw,mime,_=read_review_receipt(conf,oid)
        pages=_receipt_pdf_preview(raw) if mime=="application/pdf" else 1
        if page_no>pages:
            abort(404)
        if request.headers.get("Accept")=="application/json":
            return jsonify(pages=pages)
        return render_template_string(RECEIPT_PAGE,base=PREFIX,order_id=oid,
            pages=pages,page_no=page_no,digest=row["receipt_sha"],pending=row["status"]=="pending",
            status_label={"approved":"Bayaran telah disahkan.","rejected":"Resit telah ditolak."}.get(row["status"],""))

    @bp.get(PREFIX+"/admin/<uuid:oid>/receipt/image")
    def receipt_image(oid):
        conf,_=gate(admin=True)
        page_no=receipt_page_number()
        _,raw,mime,_=read_review_receipt(conf,oid)
        if mime=="application/pdf":
            raw,mime=_receipt_pdf_preview(raw,page_no),"image/png"
        elif page_no!=1:
            abort(404)
        return Response(raw,mimetype=mime,headers={"Content-Disposition":"inline"})

    @bp.post(PREFIX+"/admin/<uuid:oid>/review")
    def review(oid):
        from flask import redirect
        post_limit(2048)
        conf,uid=gate(admin=True)
        row=_one(conf,oid)
        if row["status"]!="pending" or row["amount_sen"]!=PRICE:
            raise Conflict()
        action=request.form.get("decision")
        patch={"reviewer_id":uid,"reviewed_at":_now()}
        where={"id":f"eq.{oid}","status":"eq.pending","select":"id"}
        if action=="approve_by_order_reference":
            digest=request.form.get("proof","")
            if (set(request.form)!={"decision","proof"} or
                    any(len(request.form.getlist(k))!=1 for k in ("decision","proof")) or
                    not HEX.fullmatch(digest)):
                abort(400)
            if row["receipt_sha"]!=digest:
                raise Conflict()
            if _rakan_receipt_exists(conf,digest) or _transisi_used(conf,"receipt_sha",digest):
                raise Conflict()
            where.update(receipt_sha="eq."+digest,amount_sen="eq."+str(PRICE))
            patch.update(status="approved",review_method="bank_order_reference")
        elif action=="approve":
            bank=re.sub(r"[ -]","",request.form.get("bank_ref","").strip().upper())
            code=request.form.get("copied_code","").strip().upper()
            if (request.form.get("verified")!="1" or code!=row["order_code"]
                    or not BANK_REF.fullmatch(bank)):
                abort(400)
            if _rakan_receipt_exists(conf,row["receipt_sha"]) or _transisi_used(conf,"receipt_sha",row["receipt_sha"]) or _transisi_used(conf,"bank_ref",bank):
                raise Conflict()
            patch.update(status="approved",bank_ref=bank)
        elif action=="reject":
            patch["status"]="rejected"
        else:
            abort(400)
        if len(_rest(conf,TABLE,"PATCH",where,patch))!=1:
            raise Conflict()
        if request.headers.get("Accept") == "application/json":
            return jsonify(status=patch["status"])
        return redirect(PREFIX+"/admin",code=303)
    return bp
