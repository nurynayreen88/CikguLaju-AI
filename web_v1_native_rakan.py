"""Native CikguLaju membership proof exchange. No legacy login, admin or ZIP grant."""
import hashlib
import json
import re
import secrets
from urllib.request import Request, build_opener, HTTPRedirectHandler

MAIN_ORIGIN = "https://cikgulaju-web.onrender.com"
PORTAL_ORIGIN = "https://cikgulaju-rakan-zip-pilot.nurynayreen88-44f.workers.dev"
BROKER_ORIGIN = "https://cikgulaju-rakan-auth-pilot.nurynayreen88-44f.workers.dev"
HEX = re.compile(r"[a-f0-9]{64}\Z")
SUBJECT = re.compile(r"[1-9][0-9]{0,18}\Z")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def native_enabled(env):
    return env.get("CIKGULAJU_NATIVE_RAKAN_ENABLED") == "1" and bool(HEX.fullmatch(env.get("CIKGULAJU_NATIVE_RAKAN_APP_KEY", "")))

def create_challenge():
    verifier = secrets.token_hex(32)
    return verifier, hashlib.sha256(verifier.encode("ascii")).hexdigest()

def bridge_call(op, body, env):
    if not native_enabled(env) or op not in ("redeem", "authorize", "revoke"):
        raise RuntimeError("Native Rakan login disabled")
    key = env["CIKGULAJU_NATIVE_RAKAN_APP_KEY"]
    data = json.dumps(body, separators=(",", ":")).encode("ascii")
    if len(data) > 512:
        raise ValueError("invalid request")
    req = Request(BROKER_ORIGIN + "/native-web/" + op, data=data, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json",
        "User-Agent": "CikguLaju-NativeAuth/1.0 (+https://cikgulaju-web.onrender.com)"
    }, method="POST")
    with build_opener(NoRedirect()).open(req, timeout=6) as response:
        if response.status != 200:
            raise RuntimeError("Broker unavailable")
        raw = response.read(1025)
        if len(raw) > 1024:
            raise RuntimeError("Invalid broker response")
        return json.loads(raw)

def resolve_member(ticket, env, call=bridge_call):
    if not native_enabled(env) or not isinstance(ticket, str) or not HEX.fullmatch(ticket):
        return None
    response = call("authorize", {"ticket": ticket}, env)
    if not isinstance(response, dict) or set(response) != {"subject", "rakan_pembangun", "scope"}:
        return None
    if not isinstance(response["subject"], str) or not SUBJECT.fullmatch(response["subject"]):
        return None
    if response["rakan_pembangun"] is not True or response["scope"] != "native-read-only":
        return None
    return response

def redeem(code, verifier, env, call=bridge_call):
    if not native_enabled(env) or not all(isinstance(x, str) and HEX.fullmatch(x) for x in (code, verifier)):
        return None
    ticket = call("redeem", {"code": code, "verifier": verifier}, env)
    if not isinstance(ticket, str) or not HEX.fullmatch(ticket):
        return None
    if resolve_member(ticket, env, call) is None:
        call("revoke", {"ticket": ticket}, env)
        return None
    return ticket


"""Render genuine original-native layout for a verified member, not legacy admin."""
from html import escape
import re

def render(page, context, path, csrf):
    if not isinstance(context,dict) or context.get("scope")!="native-read-only" or context.get("rakan_pembangun") is not True:
        raise ValueError("member proof required")
    head=page[page.index("<head>"):page.index("</head>")]
    styles=re.findall(r"<style>(.*?)</style>",head,re.S)
    if not styles or not any(".app-shell" in s for s in styles):raise ValueError("native layout unavailable")
    active=path=="/menu/profil"
    def nav(href,title,selected=False):
        return '<a class="sidebar-tab'+(' is-active" aria-current="page' if selected else '')+'" href="'+escape(href,quote=True)+'">'+escape(title)+'</a>'
    profile='<section class="app-view"><h2>Profil &amp; Akses</h2><p><strong>Rakan Pembangun: Disahkan</strong></p><p>Status langganan, baki percubaan dan profil terperinci belum disambungkan.</p></section>'
    guide='<section class="app-view"><h2>Selamat Datang, Cikgu</h2><p>Akaun Rakan Pembangun disahkan. Anda kini berada dalam web utama CikguLaju.</p><p>Buat masa ini, akses profil dan panduan boleh dibuka. Fungsi penyediaan RPH, jadual waktu dan pengurusan masih perlu disambungkan semula secara selamat.</p><p>Set ZIP kekal dalam portal sedia ada.</p><p><a href="https://cikgulaju-rakan-zip-pilot.nurynayreen88-44f.workers.dev/transisi/rakan">Buka portal ZIP Rakan Pembangun</a></p></section>'
    links=nav("/menu/panduan","Panduan",not active)+nav("/menu/profil","Profil & Akses",active)+nav("https://cikgulaju-rakan-zip-pilot.nurynayreen88-44f.workers.dev/transisi/rakan","Set ZIP RPH")
    links+=''.join('<button type="button" class="sidebar-tab" disabled aria-disabled="true">'+escape(x)+' <small>Belum tersedia</small></button>' for x in ["Sediakan RPH","RPH Pantas","RPT 2027","Profil penuh","Jadual Waktu","e-RPH Saya","Rekod PBD"])
    return ('<!doctype html><html lang="ms"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ruang Guru | CikguLaju</title>'+''.join("<style>"+s+"</style>" for s in styles)+'<style>.sidebar-tab:disabled{opacity:.55;cursor:not-allowed}.sidebar-tab small{display:block;font-size:.72rem}</style></head><body><div class="wrap"><div class="header"><img src="/assets/cikgulaju-logo.svg" width="40" height="40" alt="">CikguLaju</div><section id="workspace" class="panel"><div class="app-shell"><aside class="app-sidebar"><div class="sidebar-brand"><div class="sidebar-teacher"><strong>Cikgu</strong><span>Ruang Guru</span></div></div><nav class="sidebar-menu" aria-label="Menu utama">'+links+'</nav><form method="post" action="/log-masuk-rakan/keluar"><input type="hidden" name="csrf" value="'+escape(csrf,quote=True)+'"><button class="sidebar-logout" type="submit">Log keluar</button></form></aside><div class="app-main"><aside class="notice" role="status"><strong>Sesi Rakan Pembangun disahkan</strong><p>Akses sementara dalam web utama; belum semua fungsi tersedia.</p></aside>'+(profile if active else guide)+'</div></div></section></div></body></html>')


"""Staged native routes: do not install or enable until exact integration tests pass."""
import os
import secrets
import re
from functools import wraps
from flask import request,redirect,make_response,g

ROOT="/log-masuk-rakan"
NONCE="__Host-cl-native-rakan-verifier"
SESSION="__Host-cl-native-rakan-session"
CSRF="__Host-cl-native-rakan-csrf"
HEX=re.compile(r"[a-f0-9]{64}\Z")
def private(body,status=200):
    r=make_response(body,status) if not hasattr(body,"headers") else body
    r.headers["Cache-Control"]="private, no-store"
    r.headers["Referrer-Policy"]="same-origin"
    # The existing outer security middleware preserves this only for native forms.
    g.cikgulaju_native_rakan_response=True
    r.headers["X-Content-Type-Options"]="nosniff"
    r.headers["X-Robots-Tag"]="noindex, nofollow"
    r.headers["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    return r

def install(app):
    from native_original_access import install as install_original_access
    install_original_access(app,resolve_member,lambda ticket,env:bridge_call("revoke",{"ticket":ticket},env))
    @app.get(ROOT)
    def native_rakan_start():
        if not native_enabled(os.environ):return private("Laluan ini belum diaktifkan.",404)
        if request.args:return private("Permintaan tidak sah.",400)
        v,c=create_challenge()
        r=private(redirect(PORTAL_ORIGIN+"/transisi/rakan/web-asal/"+c,303))
        r.set_cookie(NONCE,v,max_age=900,secure=True,httponly=True,samesite="Lax",path="/")
        return r
    @app.get(ROOT+"/kembali")
    def native_rakan_return():
        if not native_enabled(os.environ) or not HEX.fullmatch(request.cookies.get(NONCE,"")) or request.args:
            return private("Sesi pengesahan tamat. Mulakan semula.",400)
        nonce=secrets.token_urlsafe(24)
        r=private('<!doctype html><html lang="ms"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CikguLaju</title><h1>Masuk ke web asal</h1><p id="msg">Sahkan sesi dalam pelayar ini.</p><form id="confirm" method="post"><input type="hidden" id="code" name="code"><button>Sahkan dan masuk</button></form><script nonce="'+nonce+'">const code=location.hash.slice(1);history.replaceState(null,"",location.pathname);if(/^[a-f0-9]{64}$/.test(code)){document.getElementById("code").value=code}else{document.getElementById("confirm").remove();document.getElementById("msg").textContent="Pautan tidak sah. Mulakan semula.";}</script></html>')
        r.headers["Content-Security-Policy"]+="; script-src 'nonce-"+nonce+"'"
        return r
    @app.post(ROOT+"/kembali")
    def native_rakan_redeem():
        if not native_enabled(os.environ) or request.headers.get("Origin")!=MAIN_ORIGIN or request.args or request.mimetype!="application/x-www-form-urlencoded" or request.content_length is None or not 1<=request.content_length<=256 or set(request.form)!={"code"} or len(request.form.getlist("code"))!=1:return private("Permintaan tidak sah.",400)
        try: ticket=redeem(request.form["code"],request.cookies.get(NONCE),os.environ)
        except Exception:return private("Pengesahan belum tersedia. Cuba semula.",503)
        if not ticket:return private("Sesi pengesahan tidak sah atau tamat.",403)
        r=private(redirect("/menu/panduan",303))
        r.set_cookie(SESSION,ticket,max_age=3600,secure=True,httponly=True,samesite="Lax",path="/")
        r.delete_cookie(NONCE,path="/",secure=True,httponly=True,samesite="Lax")
        return r
    @app.post(ROOT+"/keluar")
    def native_rakan_logout():
        csrf=request.cookies.get(CSRF,"")
        ticket=request.cookies.get(SESSION,"")
        if not native_enabled(os.environ) or request.headers.get("Origin")!=MAIN_ORIGIN or request.args or request.mimetype!="application/x-www-form-urlencoded" or request.content_length is None or not 1<=request.content_length<=256 or set(request.form)!={"csrf"} or len(request.form.getlist("csrf"))!=1 or not HEX.fullmatch(csrf) or not secrets.compare_digest(csrf,request.form["csrf"]) or not HEX.fullmatch(ticket):
            return private("Permintaan tidak sah.",403)
        try:
            if bridge_call("revoke",{"ticket":ticket},os.environ) is not True:return private("Log keluar belum disahkan.",503)
        except Exception:return private("Log keluar belum disahkan.",503)
        r=private(redirect("/",303))
        r.delete_cookie(SESSION,path="/",secure=True,httponly=True,samesite="Lax")
        r.delete_cookie(CSRF,path="/",secure=True,httponly=True,samesite="Strict")
        return r
    original=app.view_functions["preview"]
    @wraps(original)
    def native_preview(*args,**kwargs):
        ticket=request.cookies.get(SESSION,"")
        if not native_enabled(os.environ):return original(*args,**kwargs)
        if not HEX.fullmatch(ticket):
            response=app.make_response(original(*args,**kwargs))
            # Add a separate opt-in primary-site entry point; preserve ZIP button.
            if request.path=="/" and response.status_code==200 and response.mimetype=="text/html":
                response.direct_passthrough=False
                page=response.get_data(as_text=True)
                marker='<div class="landing-actions"><a class="landing-primary" href="'+PORTAL_ORIGIN+'/transisi/rakan"'
                if page.count(marker)==1:
                    button='<div class="landing-actions"><a class="landing-primary" href="'+ROOT+'">Log masuk web utama (Rakan Pembangun)</a><a class="landing-primary" href="'+PORTAL_ORIGIN+'/transisi/rakan"'
                    response.set_data(page.replace(marker,button,1))
                    response.headers.pop("ETag",None);response.headers.pop("Last-Modified",None)
            return response
        try:context=resolve_member(ticket,os.environ)
        except Exception:return private("Sesi Rakan belum dapat disemak. Cuba semula.",503)
        if context is None:return private(redirect(ROOT,303))
        from native_original_access import enabled as original_enabled,render_original_shell
        original_mode=original_enabled(os.environ)
        if not original_mode and (request.path.rstrip("/") not in ("/","/menu/panduan","/menu/profil") or request.args):
            return private(redirect("/menu/panduan",303))
        if original_mode and request.path.rstrip("/") in ("/menu/pusat-admin","/menu/affiliate"):
            return private(redirect("/menu/panduan",303))
        r=app.make_response(original(*args,**kwargs))
        if r.status_code!=200 or r.mimetype!="text/html":return r
        r.direct_passthrough=False
        if original_mode:
            # Original dashboard HTML and all pre-existing scripts are retained.
            # APIs remain explicitly checked by native-only middleware.
            try:r.set_data(render_original_shell(r.get_data(as_text=True)))
            except (ValueError,KeyError,TypeError):return private("Dashboard asal belum tersedia.",503)
            g.cikgulaju_native_rakan_response=True
            r.headers["Cache-Control"]="private, no-store"
            r.headers["X-Robots-Tag"]="noindex, nofollow"
            r.headers.pop("ETag",None);r.headers.pop("Last-Modified",None)
            r.vary.add("Cookie")
            return r
        csrf=secrets.token_hex(32)
        try:r.set_data(render(r.get_data(as_text=True),context,request.path.rstrip("/"),csrf))
        except (ValueError,KeyError,TypeError):return private("Ruang Guru belum tersedia.",503)
        r.headers.pop("ETag",None);r.headers.pop("Last-Modified",None)
        r.vary.add("Cookie")
        r.set_cookie(CSRF,csrf,max_age=300,secure=True,httponly=True,samesite="Strict",path="/")
        return private(r)
    app.view_functions["preview"]=native_preview
