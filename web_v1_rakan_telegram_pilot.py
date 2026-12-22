"""Disabled-by-default, owner-only Telegram handoff to isolated Rakan pilot."""
import hmac
import json
import os
import re
import secrets
from urllib.request import Request, build_opener, HTTPRedirectHandler
from flask import Blueprint, jsonify, make_response, request
from web_v1_telegram_login import verify_telegram_login

bp = Blueprint("rakan_telegram_pilot", __name__)
ORIGIN = "https://cikgulaju-web.onrender.com"
CHECKOUT = "https://cikgulaju-rakan-zip-pilot.nurynayreen88-44f.workers.dev"
EXCHANGE = "https://cikgulaju-rakan-auth-pilot.nurynayreen88-44f.workers.dev/rakan-telegram-claim"
ROOT = "/transisi-rakan-telegram"
COOKIE = "__Host-cikgulaju-rakan-telegram-pilot-csrf"
HEX = re.compile(r"[a-f0-9]{64}\Z")
CSRF = re.compile(r"[A-Za-z0-9_-]{43}\Z")
BOT = re.compile(r"[A-Za-z0-9_]{5,64}\Z")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def config(env):
    key = env.get("CIKGULAJU_RAKAN_PILOT_TELEGRAM_ATTEST_KEY", "")
    username = env.get("CIKGULAJU_WEB_BOT_USERNAME", "").lstrip("@")
    bot = env.get("CIKGULAJU_WEB_BOT_TOKEN", "")
    enabled = env.get("CIKGULAJU_RAKAN_PILOT_BRIDGE_ENABLED") == "1"
    owner = env.get("CIKGULAJU_RAKAN_PILOT_OWNER_SUBJECT", "")
    other_keys = (env.get("CIKGULAJU_RAKAN_TELEGRAM_ATTEST_KEY"), env.get("CIKGULAJU_D1_AUTH_APP_SECRET"), env.get("CIKGULAJU_WEB_SESSION_SECRET"),
                  env.get("CIKGULAJU_PAID_BRIDGE_TOKEN"))
    if not enabled or not re.fullmatch(r"[1-9][0-9]{0,17}",owner) or not BOT.fullmatch(username) or not HEX.fullmatch(key) or not bot or key in other_keys:
        return None
    return key, username, bot, owner

def exchange(key, state, telegram_id, auth_date, signature):
    # Only server-verified identity is posted to the fixed broker. No redirects or user-supplied host.
    payload = dict(state=state, subject=str(telegram_id), auth_date=auth_date, proof=signature)
    req = Request(EXCHANGE, data=json.dumps(payload,separators=(",",":")).encode(), method="POST",
                  headers={"Authorization": "Bearer "+key, "Content-Type": "application/json",
                           "User-Agent": "CikguLaju-RakanBridge/1.0"})
    with build_opener(NoRedirect()).open(req, timeout=6) as rsp:
        if rsp.status != 200:
            return None
        raw = rsp.read(1025)
    if len(raw) > 1024:
        return None
    doc = json.loads(raw)
    proof = doc.get("proof") if isinstance(doc,dict) and set(doc)=={"proof"} else None
    return proof if isinstance(proof,str) and HEX.fullmatch(proof) else None

@bp.after_request
def private(resp):
    resp.headers.update({"Cache-Control":"no-store", "Referrer-Policy":"no-referrer",
                         "X-Robots-Tag":"noindex, nofollow", "X-Content-Type-Options":"nosniff"})
    return resp

@bp.get(ROOT)
def start():
    ct = config(os.environ)
    if not ct or request.query_string: return "", 404
    _, name, _, _ = ct
    nonce, browser_csrf = (secrets.token_urlsafe(32) for _ in range(2))
    html = f"""<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ujian Telegram Pemilik CikguLaju</title><h1>Ujian Telegram Pemilik CikguLaju</h1>
<p>Ujian terhad kepada pemilik CikguLaju. Tiada perubahan akses ahli sedia ada.</p>
<p id="state" role="status"></p>
<script nonce="{nonce}">
const s=location.hash.slice(1);history.replaceState(null,'',location.pathname);
async function onTelegramAuth(user){{
 const out=document.getElementById('state');
 if(!/^[a-f0-9]{{64}}$/.test(s)){{out.textContent='Sesi tidak sah. Kembali ke laman Rakan Pembangun.';return;}}
 out.textContent='Sedang menyemak…';
 try{{
  const r=await fetch('{ROOT}',{{method:'POST',credentials:'same-origin',headers:{{'Content-Type':'application/json','X-CikguLaju-Challenge':'{browser_csrf}'}},body:JSON.stringify({{state:s,telegram:user}})}});
  if(!r.ok)throw Error('denied');
  const d=await r.json();if(!/^[a-f0-9]{{64}}$/.test(d.proof))throw Error('denied');
  location.replace('{CHECKOUT}/transisi/rakan/telegram/sahkan#'+d.proof);
 }}catch{{out.textContent='Pengesahan belum berjaya. Cuba semula dari laman Rakan Pembangun.';}}
}}
</script>
<script async src="https://telegram.org/js/telegram-widget.js?22" data-telegram-login="{name}" data-size="large" data-onauth="onTelegramAuth(user)"></script>
<p><a href="{CHECKOUT}/transisi/rakan">Kembali ke Rakan Pembangun</a></p></html>"""
    rsp = make_response(html)
    # Scope the legacy Telegram widget's callback permission to this response only.
    rsp.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    rsp.headers["Content-Security-Policy"] = (f"default-src 'none'; script-src 'nonce-{nonce}' 'unsafe-eval' "
        "https://telegram.org https://oauth.telegram.org; frame-src https://oauth.telegram.org; "
        "connect-src 'self' https://oauth.telegram.org; img-src https://telegram.org; "
        "frame-ancestors 'none'; base-uri 'none'")
    rsp.set_cookie(COOKIE,browser_csrf,max_age=300,secure=True,httponly=True,samesite="Strict",path="/")
    return rsp

@bp.post(ROOT)
def finish():
    ct = config(os.environ)
    if not ct or request.query_string: return "", 404
    key, _, bot, owner = ct
    csrf, header = request.cookies.get(COOKIE,""), request.headers.get("X-CikguLaju-Challenge","")
    if (request.headers.get("Origin") != ORIGIN or not CSRF.fullmatch(csrf) or
        not hmac.compare_digest(csrf,header) or not request.is_json or
        not 1 <= (request.content_length or 0) <= 8192):
        return "", 403
    body=request.get_json(silent=True)
    if not isinstance(body,dict) or set(body)!={"state","telegram"}: return "", 400
    state,tg=body["state"],body["telegram"]
    if not isinstance(state,str) or not HEX.fullmatch(state) or not isinstance(tg,dict): return "",400
    user = verify_telegram_login(tg,bot,max_age_seconds=300)
    if user is None or not hmac.compare_digest(str(user),owner): return "",403
    try:
        proof=exchange(key,state,user,int(tg["auth_date"]),tg["hash"].lower())
    except Exception:
        return "",503
    if not proof:return "",403
    rsp=make_response(jsonify(proof=proof))
    rsp.delete_cookie(COOKIE,secure=True,httponly=True,samesite="Strict",path="/")
    return rsp
