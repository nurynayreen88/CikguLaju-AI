"""Explicitly enabled, owner-only login smoke on the existing CikguLaju origin.

Uses the production bot's signed Telegram widget, not a copied bot credential.
No main application session cookie, paid access mutation or customer signup.
"""
import hashlib, hmac, os, re, secrets
from flask import Blueprint, jsonify, make_response, request
from web_v1_backup_owner_bridge import ORIGIN, authorize, login, broker_call

bp=Blueprint('cikgulaju_d1_owner',__name__)
COOKIE='__Host-cikgulaju-d1-owner'
CSRF='__Host-cikgulaju-d1-challenge'
ROOT='/log-masuk-semula'
def enabled():
    return (os.environ.get('CIKGULAJU_D1_OWNER_PILOT')=='1' and
            re.fullmatch(r'[1-9][0-9]{0,17}',os.environ.get('CIKGULAJU_WEB_ADMIN_IDS','').strip()) and
            re.fullmatch(r'[a-zA-Z0-9_]{5,64}',os.environ.get('CIKGULAJU_WEB_BOT_USERNAME','').lstrip('@')) and
            re.fullmatch(r'[a-f0-9]{64}',os.environ.get('CIKGULAJU_D1_AUTH_APP_SECRET','')))
def headers(r):
    r.headers['Cache-Control']='no-store'
    r.headers['X-Robots-Tag']='noindex, nofollow'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['Referrer-Policy']='same-origin'
    return r
@bp.get(ROOT)
def page():
    if not enabled(): return headers(make_response('Belum dibuka.',404))
    nonce=secrets.token_urlsafe(32)
    # Keep the CSP nonce independent of the cookie-bound challenge.
    script_nonce=secrets.token_urlsafe(32)
    username=os.environ['CIKGULAJU_WEB_BOT_USERNAME'].lstrip('@')
    body=f'''<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ujian log masuk CikguLaju</title>
<style>body{{font:1rem system-ui;background:#eaf6ef;color:#16382d;margin:0;padding:1rem}}main{{max-width:34rem;background:white;padding:1.5rem;border-radius:1rem;margin:5vh auto}}h1{{font-size:1.5rem}}a{{color:#17684e}}button{{font:inherit}}</style><main><strong>CIKGULAJU</strong><h1>Ujian log masuk pemilik</h1><p>Sahkan dengan akaun Telegram yang biasa cikgu gunakan. Tiada kata laluan CikguLaju diperlukan.</p>
<p>Ujian akses pemilik sahaja, bukan pembukaan akaun umum. Akaun pelanggan kekal terlindung.</p><p id="result" role="status"></p>
<script nonce="{script_nonce}">async function onTelegramAuth(user){{const out=document.getElementById('result');out.textContent='Sedang menyemak…';try{{const r=await fetch('/log-masuk-semula/telegram',{{method:'POST',credentials:'same-origin',headers:{{'Content-Type':'application/json','X-CikguLaju-Challenge':'{nonce}'}},body:JSON.stringify(user)}});out.textContent=r.ok?'Identiti disahkan. Buka semakan sesi di bawah.':'Pengesahan belum berjaya.';if(r.ok)location.href='/log-masuk-semula/status';}}catch{{out.textContent='Sambungan belum tersedia.';}}}}</script>
<script async src="https://telegram.org/js/telegram-widget.js?22" data-telegram-login="{username}" data-size="large" data-onauth="onTelegramAuth(user)"></script>
<p><a href="/log-masuk-semula/status">Semak sesi ujian</a></p><p><a href="/">Kembali ke laman utama</a></p></main></html>'''
    r=headers(make_response(body))
    r.set_cookie(CSRF,nonce,max_age=300,secure=True,httponly=True,samesite='Strict',path='/')
    # Telegram's legacy data-onauth widget compiles the fixed callback with
    # Function(), requiring unsafe-eval on this owner-only response. Keep
    # inline script execution restricted to this response's fresh CSP nonce.
    # Legacy widget callback uses popup; whitelist only provider origins.
    r.headers['Cross-Origin-Opener-Policy']='same-origin-allow-popups'
    r.headers['Content-Security-Policy']=f"default-src 'none'; script-src 'nonce-{script_nonce}' 'unsafe-eval' https://telegram.org https://oauth.telegram.org; style-src 'unsafe-inline'; frame-src https://oauth.telegram.org; connect-src 'self' https://oauth.telegram.org; img-src 'self' https://telegram.org; frame-ancestors 'none'; base-uri 'none'"
    return r
@bp.post(ROOT+'/telegram')
def callback():
    if not enabled(): return headers(make_response('',404))
    cookie=request.cookies.get(CSRF,'');provided=request.headers.get('X-CikguLaju-Challenge','')
    if (request.headers.get('Origin')!=ORIGIN or not re.fullmatch(r'[A-Za-z0-9_-]{43}',cookie)
        or not hmac.compare_digest(cookie,provided) or not request.is_json or request.content_length is None or request.content_length>8192):
        return headers(make_response('',403))
    try: session=login(request.get_json(silent=True),os.environ)
    except Exception: return headers(make_response('',503))
    if not session:return headers(make_response('',403))
    r=headers(make_response(jsonify(authenticated=True)))
    r.set_cookie(COOKIE,session,max_age=3600,secure=True,httponly=True,samesite='Strict',path='/')
    r.delete_cookie(CSRF,secure=True,httponly=True,samesite='Strict',path='/')
    return r
@bp.get(ROOT+'/status')
def status():
    if not enabled():return headers(make_response('',404))
    try: ok=authorize(request.cookies.get(COOKIE),os.environ)
    except Exception:return headers(make_response('Sambungan belum tersedia.',503))
    if not ok:return headers(make_response('Sesi ujian belum disahkan. Kembali ke /log-masuk-semula.',401))
    return headers(make_response('<!doctype html><meta name="viewport" content="width=device-width"><h1>Identiti Telegram pemilik disahkan</h1><p>Sesi sandaran aktif. Akses umum belum dibuka.</p><a href="/">Kembali ke laman CikguLaju</a>'))
