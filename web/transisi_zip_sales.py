"""Isolated Transisi ZIP purchase. Never writes membership, quotas or Rakan payments."""
import hashlib
import io
import json
import os
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from secrets import token_urlsafe
from tempfile import SpooledTemporaryFile
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, HTTPSHandler, build_opener
from uuid import UUID, uuid4

from flask import Blueprint, abort, jsonify, redirect, render_template_string, request, send_file, url_for, Response
from web.admin_usage_web import allowed_admin_ids
from web.transisi_schedule_addon import append_schedules
from web.teacher_profile_routes import _auth
from web.teacher_profile_store import NoRedirect, ProfileUnavailable
from web.web_payment_routes import (CONTENT_TYPES, MAX_RECEIPT, WEB_RECEIPT_BUCKET,
                                    _payment_rest, _safe_host, _source, _validate_receipt,
                                    notify_zip_receipt_saved)

bp=Blueprint('transisi_zip_sales',__name__)
HOME='/transisi-tahun-1/zip'
BASE='https://cikgulaju-web.onrender.com'
SKU='transisi-zip-sk-2027'
AMOUNT=1000
ZIP_STATUS={"pending":"Menunggu","approved":"Disahkan","rejected":"Ditolak"}
ZIP_PAGE_SIZE=30
TABLE='transisi_zip_orders'
FIELDS=('id,buyer_id,sku,amount_sen,status,created_at,reviewed_at,receipt_path,receipt_sha,receipt_mime')
PIN=Path(__file__).resolve().parents[1]/'config'/'transisi_zip_product.json'
READY_ENV='CIKGULAJU_TRANSISI_ZIP_READY'
SALE_ENV='CIKGULAJU_TRANSISI_ZIP_SALE_OPEN'
QR_ENV='CIKGULAJU_TRANSISI_ZIP_QR_SHA256'
PARTNER_ENV='CIKGULAJU_TRANSISI_ZIP_PARTNER_INCLUDED'
REF=re.compile('[A-Z0-9]{6,64}\\Z')
MIME_INVERSE={v:k for k,v in CONTENT_TYPES.items()}

class Conflict(Exception):
    pass

@lru_cache(maxsize=8)
def _private_release(name,slot):
    try:
        from tools.import_materials_universal import BUCKET, PrivateStorage
        secret=os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
        raw=PrivateStorage(secret).request('/storage/v1/object/authenticated/'+BUCKET+'/'+name,limit=512)
        x=json.loads(raw)
        if not isinstance(x,dict) or x.get('sku')!=SKU or x.get('zip_sha256')!=_pin()['sha256']:
            return {}
        return x
    except Exception:
        return {}

def _partner_marker():
    x=_private_release('transisi-zip-sk-2027-partner-included.json',int(monotonic()//30))
    return set(x)=={'sku','zip_sha256','included_rakan'} and x.get('included_rakan') is True

def _current_qr_pin():
    if os.environ.get(SALE_ENV)=='1':
        value=os.environ.get(QR_ENV,'')
    else:
        x=_private_release('transisi-zip-sk-2027-sales-open.json',int(monotonic()//30))
        value=x.get('qr_sha256','') if set(x)=={'sku','zip_sha256','amount_sen','qr_sha256'} and x.get('amount_sen')==AMOUNT else ''
    return value if isinstance(value,str) and re.fullmatch('[a-f0-9]{64}',value) else ''

def ready():
    return os.environ.get(READY_ENV)=='1' or _partner_marker()

def open_sales():
    return ready() and bool(_current_qr_pin())

def current_public_promo():
    # Apply the same checkout price and cutoff to new member orders.
    from web.transisi_guest_checkout import HOME as guest_home, displayed_price, release_settings
    settings = release_settings(int(monotonic() // 20))
    if settings.get("state") != "open":
        return None
    amount = displayed_price(settings)
    return (amount, guest_home) if amount < AMOUNT else None


@bp.after_request
def protect(response):
    response.headers.update({
        'Cache-Control':'private, no-store','Vary':'Cookie',
        'X-Content-Type-Options':'nosniff','X-Robots-Tag':'noindex, nofollow',
        'Referrer-Policy':'same-origin',
    })
    return response

def gate(admin=False):
    conf,uid,error=_auth()
    if error is not None:
        abort(error[1])
    if admin and uid not in allowed_admin_ids():
        abort(403)
    return conf,uid

def buyer_gate():
    conf,account,error=_auth(return_account=True)
    if error is not None:
        abort(error[1])
    uid=account.get('telegram_user_id')
    if type(uid) is not int or uid<=0:
        abort(403)
    return conf,uid,account

def partner_package_live():
    return (os.environ.get(READY_ENV)=='1' and os.environ.get(PARTNER_ENV)=='1') or _partner_marker()

def included_partner(account):
    return partner_package_live() and account.get('rakan_pembangun') is True

def post_limit(max_len):
    if request.headers.get('Origin')!=BASE:
        abort(403)
    if request.content_length is None or not 0<request.content_length<=max_len:
        abort(413)

def _http(conf,method,route,*,payload=None,mime='application/json',limit=65536,headers=None):
    host=_safe_host(conf['supabase_url'])
    token=conf['supabase_key']
    if not isinstance(token,str) or len(token)<20:
        raise ProfileUnavailable('Konfigurasi stor belum tersedia')
    send={'apikey':token,'Accept':'application/json','Content-Type':mime,'Cache-Control':'no-store'}
    if not token.startswith('sb_secret_'):
        send['Authorization']='Bearer '+token
    if headers:
        send.update(headers)
    req=Request(host+route, method=method,headers=send,data=payload)
    with build_opener(HTTPSHandler(),NoRedirect()).open(req,timeout=18) as resp:
        if resp.status not in (200,201,204):
            raise ProfileUnavailable('Respons tidak sah')
        out=resp.read(limit+1)
    if len(out)>limit:
        raise ProfileUnavailable('Respons melebihi had')
    return out

def _rest(conf,method,where,body=None):
    try:
        raw=_http(conf,method,'/rest/v1/'+TABLE+'?'+urlencode(where),
                  payload=json.dumps(body,separators=(',',':')).encode() if body is not None else None,
                  headers={'Prefer':'return=representation'} if method!='GET' else None)
        rows=json.loads(raw)
        if not isinstance(rows,list) or any(not isinstance(x,dict) for x in rows):
            raise ValueError()
        return rows
    except HTTPError as e:
        if e.code in (409,412):
            raise Conflict() from None
        raise ProfileUnavailable('Rekod Transisi belum tersedia') from None
    except (OSError,ValueError,TypeError,KeyError):
        raise ProfileUnavailable('Rekod Transisi belum tersedia') from None

def _buyer_order(conf,uid):
    rows=_rest(conf,'GET',{'select':FIELDS,'buyer_id':f'eq.{uid}','sku':'eq.'+SKU,
                            'order':'created_at.desc','limit':'1'})
    return rows[0] if rows else None

def _order(conf,order_id):
    rows=_rest(conf,'GET',{'select':FIELDS,'id':'eq.'+str(order_id),'sku':'eq.'+SKU,'limit':'1'})
    return rows[0] if rows else None

def _active(row):
    return row is not None and row.get('status') in ('pending','approved')

def _receipt_path(uid,order_id,ext):
    if type(uid) is not int or not 0<uid<10**19 or not isinstance(order_id,UUID) or ext not in MIME_INVERSE:
        raise ValueError()
    return f'transisi-zip-receipts/{uid}/{order_id}{ext}'

@lru_cache(maxsize=4)
def _verify_bucket(name,host,key):
    raw=_http({'supabase_url':host,'supabase_key':key},'GET','/storage/v1/bucket/'+name,limit=4096)
    x=json.loads(raw)
    if x.get('id')!=name or x.get('public') is not False:
        raise ProfileUnavailable('Storan resit bukan peribadi')

def _receipt(conf,method,path,raw=None,mime=None):
    _verify_bucket(WEB_RECEIPT_BUCKET,conf['supabase_url'],conf['supabase_key'])
    prefix='/storage/v1/object/' if method=='POST' else '/storage/v1/object/authenticated/'
    return _http(conf,method,prefix+WEB_RECEIPT_BUCKET+'/'+path,payload=raw,
                 mime=mime or 'application/json',limit=4096 if method=='POST' else MAX_RECEIPT,
                 headers={'x-upsert':'false'} if method=='POST' else None)

def _rakan_receipt_exists(conf,digest):
    # Read only an existence bit to prevent reuse of a Rakan receipt already on file.
    return bool(_payment_rest(conf,'GET',query=urlencode(
        {'select':'id','proof_web_sha256':'eq.'+digest,'limit':'1'})))

@lru_cache(maxsize=1)
def _pin():
    p=json.loads(PIN.read_text(encoding='utf-8'))
    if (p.get('sku')!=SKU or p.get('amount_sen')!=AMOUNT or
        p.get('object')!='transisi-zip-sk-2027-rm10-v1.zip' or
        not 1_000_000<=p.get('bytes',0)<=50_000_000 or
        not re.fullmatch('[a-f0-9]{64}',p.get('sha256',''))):
        raise ProfileUnavailable('Pakej ZIP belum dapat disahkan')
    return p

def _delivery_pin():
    from web.transisi_house_release import item
    return item('checkout') or {'name':_pin()['object'],'bytes':_pin()['bytes'],'sha256':_pin()['sha256']}

def _download_file(conf,pin=None):
    pin=pin or {'name':_pin()['object'],'bytes':_pin()['bytes'],'sha256':_pin()['sha256']}
    from tools.import_materials_universal import BUCKET
    _verify_bucket(BUCKET,conf['supabase_url'],conf['supabase_key'])
    key=conf['supabase_key']
    host=_safe_host(conf['supabase_url'])
    headers={'apikey':key,'Cache-Control':'no-store'}
    if not key.startswith('sb_secret_'):
        headers['Authorization']='Bearer '+key
    req=Request(host+'/storage/v1/object/authenticated/'+BUCKET+'/'+pin['name'],headers=headers)
    file=SpooledTemporaryFile(max_size=1024*1024,mode='w+b')
    try:
        sha=hashlib.sha256();nbytes=0
        with build_opener(HTTPSHandler(),NoRedirect()).open(req,timeout=30) as response:
            while True:
                chunk=response.read(min(262144,pin['bytes']-nbytes+1))
                if not chunk:break
                nbytes+=len(chunk)
                if nbytes>pin['bytes']:raise ValueError()
                sha.update(chunk);file.write(chunk)
        if nbytes!=pin['bytes'] or sha.hexdigest()!=pin['sha256']:raise ValueError()
        file.seek(0)
        return file
    except Exception:
        file.close()
        raise

def _shared_qr():
    raw,mime=_source('/internal/payment/v1/qr',expect='image')
    if (mime not in ('image/png','image/jpeg','image/webp') or
       not 700<=len(raw)<=1_000_000 or _validate_receipt(raw,mime) not in ('.png','.jpg','.webp')):
        raise ValueError()
    return raw,mime


BASE_PAGE='''<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{title}} · CikguLaju</title>
<style nonce="{{nonce}}">
:root{font:16px system-ui,sans-serif;color:#193c43;background:#f4f8f7}body{margin:0 auto;padding:22px;max-width:760px}a{color:#0c665b}h1{font-size:clamp(1.55rem,7vw,2.4rem)}
section,article{background:#fff;border:1px solid #cce7e0;border-radius:12px;margin:16px 0;padding:16px}label{display:block;margin:12px 0}img{display:block;max-width:min(100%,280px);margin:16px 0}
input:not([type=checkbox]){max-width:100%;box-sizing:border-box;padding:8px}button,.btn{background:#126959;color:#fff;font:inherit;font-weight:700;border:0;border-radius:8px;padding:10px 13px;display:inline-block;text-decoration:none;cursor:pointer}
.notice{background:#e4f4ee;padding:12px;border-radius:8px}.warn{background:#fff0de}.muted{color:#536e72}a:focus-visible,button:focus-visible{outline:3px solid #eab849;outline-offset:2px}
.material-download-row{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:13px;border:1px solid #dbe8e9;background:#fff;border-radius:12px}
.material-download-name{font-weight:700;min-width:0;overflow-wrap:anywhere}
.material-download-action{flex:none;background:#087568;border-radius:10px;padding:10px 15px;font-weight:750}
@media(max-width:420px){.material-download-row{gap:8px;padding:10px}.material-download-action{padding:9px 11px;font-size:.82rem}}
</style>
<main>{% if admin %}<a href="/menu/pusat-admin">Kembali ke Pusat Admin</a>{% else %}<a href="/menu/transisi-tahun-1">Kembali ke Transisi Tahun 1</a>{% endif %}<h1>{{title}}</h1>
{% if message %}<p class="notice warn" role="alert">{{message}}</p>{% endif %}
{% if admin %}
<p>Semakan ZIP Transisi sahaja. Kelulusan tidak mengaktifkan Rakan Pembangun. Padankan transaksi dengan amaun RM10.</p>
<p><a href="{{url_for('transisi_zip_sales.qr_preview')}}">Semak QR bersama (pratonton admin)</a></p>
<form method="get" action="{{url_for('transisi_zip_sales.admin_home')}}">
<label>Status bayaran ZIP Transisi
<select name="status">{% for key,label in zip_status_labels.items() %}<option value="{{key}}"{% if key==zip_status %} selected{% endif %}>{{label}}</option>{% endfor %}</select>
</label>
<button type="submit">Paparkan</button>
</form>
<section id="transisi-zip-review-list" aria-label="Resit ZIP Transisi {{zip_status_labels[zip_status]}}">
{% if guest_open %}<p><a href="{{url_for('transisi_guest.admin')}}">Semak pesanan Transisi tanpa akaun</a></p>{% endif %}
{% if not ready %}<p class="notice">Senarai semakan belum dibuka.</p>{% endif %}
{% for order in orders %}
<article><h2>Resit {{zip_status_labels[zip_status]}}</h2><p>Pesanan {{order.id}} · akaun {{order.buyer_id}} · RM10.00</p>
<p><a href="{{url_for('transisi_zip_sales.proof',order_id=order.id)}}">Buka resit Transisi</a></p>
{% if zip_status=="pending" %}<form method="post" action="{{url_for('transisi_zip_sales.review',order_id=order.id)}}">
<input type="hidden" name="proof" value="{{order.receipt_sha}}">
<label>Nombor rujukan transaksi disahkan
  <input name="bank_ref" maxlength="80" autocomplete="off"></label>
<label><input type="checkbox" name="confirm" value="1"> Saya sudah semak wang diterima, amaun RM10 dan transaksi ini belum digunakan untuk pembelian lain.</label>
<button name="decision" value="approved">Luluskan ZIP</button>
<button name="decision" value="rejected" type="submit">Tolak resit</button>
</form>{% endif %}</article>
{% else %}{% if ready %}<p>{% if zip_status=="pending" %}Tiada resit ZIP Transisi menunggu semakan.{% elif zip_status=="approved" %}Tiada resit ZIP Transisi yang disahkan.{% else %}Tiada resit ZIP Transisi yang ditolak.{% endif %}</p>{% endif %}{% endfor %}
{% if zip_page>0 or zip_more %}<nav aria-label="Halaman resit ZIP Transisi">
{% if zip_page>0 %}<a data-zip-page="{{zip_page-1}}" href="{{url_for('transisi_zip_sales.admin_home',status=zip_status,page=zip_page-1)}}">Halaman Sebelum</a>{% endif %}
{% if zip_more %}<a data-zip-page="{{zip_page+1}}" href="{{url_for('transisi_zip_sales.admin_home',status=zip_status,page=zip_page+1)}}">Halaman Seterusnya</a>{% endif %}
</nav>{% endif %}
</section>
{% else %}
<section id="transisi-zip-checkout"><h2>{% if partner %}Termasuk dalam akses Rakan Pembangun{% elif order and order.status in ('approved', 'pending') %}Status bayaran ZIP Transisi{% elif promo %}Promosi RM{{ promo[0] // 100 }} sekali bayar{% else %}RM10 sekali bayar{% endif %}</h2>
<p>Modul murid, 133 RPH, panduan guru, BBM cetak dan kertas kerja dalam satu fail ZIP.</p>
<p>ZIP tidak menukar akses PdP atau status Rakan Pembangun.</p>
{% if partner or (order and order.status == "approved") %}
<p class="notice" role="status">{% if partner %}Tiada caj tambahan atau resit diperlukan.{% else %}Bayaran ZIP disahkan.{% endif %}</p>
<form class="material-download-row" method="get" action="{{url_for('transisi_zip_sales.download')}}">
 <span class="material-download-name">ZIP Bahan Transisi</span>
 <button type="submit" class="material-download-action" aria-label="Muat Turun ZIP Bahan Transisi">Muat Turun</button>
</form>
{% elif order and order.status == "pending" %}<p class="notice" role="status">Resit Transisi sedang disemak. Jangan bayar sekali lagi.</p>
<a href="{{url_for('transisi_zip_sales.home')}}">Muat semula status</a>
{% elif selling %}
{% if order and order.status == "rejected" %}<p class="notice warn">Resit terdahulu tidak diluluskan. Semak transaksi asal atau hubungi Chat Admin sebelum bayar semula.</p>{% endif %}
{% if promo %}
<p class="notice">Ahli berdaftar juga boleh membeli pada harga promosi. Simpan pautan pesanan untuk menyemak status dan muat turun selepas bayaran disahkan.</p>
<p><a class="btn" href="{{ promo[1] }}">Beli Modul Transisi RM{{ promo[0] // 100 }}</a></p>
<details><summary>Sudah bayar melalui laluan lama?</summary>
<p>Jangan bayar sekali lagi. Hantar resit untuk transaksi yang sudah dibuat.</p>
{% else %}
<h3>Bayar RM10 dan hantar resit</h3>
<p>Gunakan QR DuitNow di bawah dan semak bahawa amaunnya RM10 sebelum menekan bayar.</p>
<img alt="QR DuitNow CikguLaju untuk pembayaran ZIP Transisi RM10" src="{{url_for('transisi_zip_sales.qr')}}">
{% endif %}
<form method="post" enctype="multipart/form-data" action="{{url_for('transisi_zip_sales.submit')}}">
<label>Resit ZIP Transisi (gambar atau PDF, maksimum 4 MB)
<input type="file" name="receipt" accept="image/jpeg,image/png,image/webp,application/pdf" required></label>
<button type="submit">Hantar resit ZIP Transisi</button>
</form>
{% if promo %}</details>{% endif %}
{% else %}<p class="notice" role="status">Jualan ZIP Transisi belum dibuka. Jangan buat bayaran lagi.</p>{% endif %}
</section>
{% endif %}</main></html>'''

def view(title,*,order=None,partner=False,admin=False,orders=(),message='',code=200,zip_status='pending',zip_page=0,zip_more=False):
    from web.transisi_guest_checkout import existing_available as guest_available
    nonce=token_urlsafe(24)
    selling=open_sales()
    promo=current_public_promo() if selling and not admin and not partner and not _active(order) else None
    html=render_template_string(BASE_PAGE,guest_open=admin and guest_available(),title=title,nonce=nonce,order=order,
      partner=partner,admin=admin,orders=orders,message=message,selling=selling,promo=promo,ready=ready(),zip_status=zip_status,
      zip_status_labels=ZIP_STATUS,zip_page=zip_page,zip_more=zip_more)
    ans=Response(html,code,mimetype='text/html')
    ans.headers['Content-Security-Policy']=f"default-src 'none'; style-src 'nonce-{nonce}'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    return ans

@bp.get(HOME)
def home():
    conf,uid,account=buyer_gate()
    order=None
    partner=included_partner(account)
    if ready() and not partner:
        try:order=_buyer_order(conf,uid)
        except ProfileUnavailable:
            return view('Bayaran ZIP Transisi',message='Status belum dapat disemak. Jangan buat bayaran dahulu.',code=503)
    return view('Bayaran ZIP Transisi',order=order,partner=partner)

@bp.get(HOME+'/qr')
def qr():
    conf,uid,account=buyer_gate()
    if included_partner(account):abort(409)
    if not open_sales() or current_public_promo():
        abort(404)
    try:
        if _active(_buyer_order(conf,uid)):abort(409)
        raw,mime=_shared_qr()
        if hashlib.sha256(raw).hexdigest()!=_current_qr_pin():
            raise ValueError()
    except (ProfileUnavailable,ValueError):
        abort(503)
    return Response(raw,mimetype=mime)

@bp.get(HOME+'/admin/qr-preview')
def qr_preview():
    gate(admin=True)
    try:
        raw,mime=_shared_qr()
    except (ProfileUnavailable,ValueError):
        abort(503)
    return send_file(io.BytesIO(raw),mimetype=mime,as_attachment=True,
                     download_name='QR-preview'+CONTENT_TYPES[mime],conditional=False)

@bp.post(HOME+'/resit')
def submit():
    conf,uid,account=buyer_gate()
    if included_partner(account):return redirect(url_for('transisi_zip_sales.home'),code=303)
    if not open_sales():abort(404)
    post_limit(MAX_RECEIPT+16384)
    order=None
    try:
        order=_buyer_order(conf,uid)
        if _active(order):
            return redirect(url_for('transisi_zip_sales.home'),code=303)
        files=request.files.getlist('receipt')
        if len(files)!=1 or set(request.files)!={'receipt'} or request.form:
            raise ValueError()
        raw=files[0].stream.read(MAX_RECEIPT+1)
        ext=_validate_receipt(raw,files[0].mimetype)
        mime=MIME_INVERSE[ext]
        digest=hashlib.sha256(raw).hexdigest()
        if _rakan_receipt_exists(conf,digest) or _rest(conf,'GET',{
            'select':'id','receipt_sha':'eq.'+digest,'limit':'1'}):
            raise Conflict()
        oid=uuid4()
        path=_receipt_path(uid,oid,ext)
        _receipt(conf,'POST',path,raw,mime)
        rows=_rest(conf,'POST',{},dict(id=str(oid),sku=SKU,buyer_id=uid,amount_sen=AMOUNT,
            status='pending',receipt_sha=digest,receipt_mime=mime,receipt_path=path))
        if len(rows)!=1 or rows[0].get('id')!=str(oid):
            raise ProfileUnavailable('Resit belum disahkan')
    except Conflict:
        return view('Bayaran ZIP Transisi',order=order,message='Resit sudah pernah dihantar atau sedang disemak. Jangan bayar lagi.',code=409)
    except ValueError:
        return view('Bayaran ZIP Transisi',order=order,message='Gunakan satu resit JPG, PNG, WEBP atau PDF berukuran maksimum 4 MB.',code=400)
    except (ProfileUnavailable,OSError):
        return view('Bayaran ZIP Transisi',order=order,message='Semak status atau hubungi Chat Admin. Jangan buat bayaran sekali lagi.',code=503)
    notify_zip_receipt_saved("transisi_member")
    return redirect(url_for('transisi_zip_sales.home'),code=303)

@bp.get(HOME+'/muat-turun')
def download():
    conf,uid,account=buyer_gate()
    if not ready():abort(404)
    try:
        if not included_partner(account):
            order=_buyer_order(conf,uid)
            if not order or order.get('status')!='approved' or order.get('amount_sen')!=AMOUNT:
                abort(403)
        pin=_delivery_pin()
        if pin['name']==_pin()['object']:
            file=_download_file(conf)
        else:
            file=_download_file(conf,pin)
    except (ProfileUnavailable,OSError,ValueError):
        abort(503)
    file,size=append_schedules(conf,file,pin['bytes'])
    response=send_file(file,mimetype='application/zip',as_attachment=True,
                       download_name='CikguLaju-ZIP-Transisi-Tahun-1-SK.zip',conditional=False)
    response.content_length=size
    response.call_on_close(file.close)
    return response

@bp.get(HOME+'/admin/pending-count')
def admin_pending_count():
    conf,_uid=gate(admin=True)
    if request.args:
        abort(400)
    if not ready():
        return jsonify(pending=0,capped=False)
    try:
        rows=_rest(conf,'GET',{'select':'id','sku':'eq.'+SKU,
                               'status':'eq.pending','limit':'101'})
    except ProfileUnavailable:
        return jsonify(error='Notifikasi ZIP Transisi belum tersedia.'),503
    return jsonify(pending=min(100,len(rows)),capped=len(rows)>100)

@bp.get(HOME+'/admin')
def admin_home():
    conf,_=gate(admin=True)
    if set(request.args)-{'status','page'} or any(
        len(request.args.getlist(k))!=1 for k in request.args
    ):
        abort(400)
    status=request.args.get('status','pending')
    page=request.args.get('page','0')
    if status not in ZIP_STATUS or not re.fullmatch(r'(0|[1-9][0-9]{0,2})',page):
        abort(400)
    page=int(page)
    view_args={'admin':True,'zip_status':status,'zip_page':page}
    if not ready():return view('Semakan Bayaran ZIP Transisi',**view_args)
    try:
        rows=_rest(conf,'GET',{'select':FIELDS,'sku':'eq.'+SKU,'status':'eq.'+status,
            'order':'created_at.asc,id.asc' if status=='pending' else 'reviewed_at.desc,id.asc',
            'offset':str(page*ZIP_PAGE_SIZE),'limit':str(ZIP_PAGE_SIZE+1)})
    except ProfileUnavailable:
        return view('Semakan Bayaran ZIP Transisi',message='Senarai resit belum dapat dibaca.',code=503,**view_args)
    return view('Semakan Bayaran ZIP Transisi',orders=rows[:ZIP_PAGE_SIZE],
                zip_more=len(rows)>ZIP_PAGE_SIZE,**view_args)

@bp.get(HOME+'/admin/<uuid:order_id>/resit')
def proof(order_id):
    conf,_=gate(admin=True)
    if not ready():abort(404)
    try:
        row=_order(conf,order_id)
        if not row:abort(404)
        mime=row['receipt_mime'];ext=CONTENT_TYPES[mime]
        path=_receipt_path(row['buyer_id'],order_id,ext)
        if path!=row['receipt_path']:abort(404)
        raw=_receipt(conf,'GET',path)
        if _validate_receipt(raw,mime)!=ext or hashlib.sha256(raw).hexdigest()!=row['receipt_sha']:
            abort(409)
    except (ProfileUnavailable,OSError,KeyError,ValueError):
        abort(503)
    return send_file(io.BytesIO(raw),mimetype=mime,as_attachment=True,
                     download_name='Resit-ZIP-Transisi-'+str(order_id)+ext,conditional=False)

@bp.post(HOME+'/admin/<uuid:order_id>/semak')
def review(order_id):
    conf,admin_uid=gate(admin=True)
    if not ready():abort(404)
    post_limit(4096)
    decision=request.form.get('decision')
    digest=request.form.get('proof','')
    if (decision not in ('approved','rejected') or not re.fullmatch('[a-f0-9]{64}',digest)
        or set(request.form)-{'decision','proof','bank_ref','confirm'}):abort(400)
    ref=None
    if decision=='approved':
        submitted=request.form.get('bank_ref','').upper()
        if len(submitted)>80 or re.search('[^A-Z0-9 ._/-]',submitted) or request.form.get('confirm')!='1':
            return view('Semakan Bayaran ZIP Transisi',admin=True,message='Sahkan transaksi RM10 dan nyatakan nombor rujukan.',code=400)
        ref=re.sub('[ ._/-]','',submitted)
        if not REF.fullmatch(ref):abort(400)
    try:
        row=_order(conf,order_id)
        if (not row or row['status']!='pending' or row['receipt_sha']!=digest or
            row['amount_sen']!=AMOUNT):abort(409)
        if decision=='approved':
            mime=row['receipt_mime'];ext=CONTENT_TYPES[mime]
            expected=_receipt_path(row['buyer_id'],order_id,ext)
            if row['receipt_path']!=expected or _rakan_receipt_exists(conf,digest):abort(409)
            raw=_receipt(conf,'GET',expected)
            if _validate_receipt(raw,mime)!=ext or hashlib.sha256(raw).hexdigest()!=digest:abort(409)
        result=_rest(conf,'PATCH',{'id':'eq.'+str(order_id),'sku':'eq.'+SKU,
                                   'status':'eq.pending','receipt_sha':'eq.'+digest,'amount_sen':'eq.'+str(AMOUNT)},
                     dict(status=decision,reviewer_id=admin_uid,
                          reviewed_at=datetime.now(timezone.utc).isoformat(),bank_ref=ref))
        if len(result)!=1:abort(409)
    except Conflict:
        return view('Semakan Bayaran ZIP Transisi',admin=True,message='Nombor rujukan sudah digunakan atau status resit telah berubah.',code=409)
    except (ProfileUnavailable,OSError,KeyError,ValueError):
        abort(503)
    return redirect(url_for('transisi_zip_sales.admin_home'),code=303)
