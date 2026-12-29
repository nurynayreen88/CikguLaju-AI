"""Reviewed RPH Terbeza download choice; original routes and storage untouched."""
from io import BytesIO
import json
import re
from urllib.error import HTTPError
from urllib.request import Request, HTTPSHandler, HTTPRedirectHandler, build_opener
from flask import Blueprint, jsonify, request, send_file
from web.rph_terbeza_contract import (
    FIELDS, FORMATS, HEX, MAX_FILE, checked_bytes, key_bytes, pin, selection, verify_public,
)
from web.rph_delivery_quota import has_active_paid_access

ORIGIN="https://cikgulaju-web.onrender.com"
BROKER="https://cikgulaju-web-v1-api-test.onrender.com/internal/rph-terbeza-drive"
ROOT="/api/web/rph/terbeza"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

class RemoteRelay:
    def __init__(self):
        self.key=key_bytes()
        self.opener=build_opener(HTTPSHandler(),NoRedirect())

    def call(self,route,payload):
        req=Request(BROKER+route,data=json.dumps(payload,separators=(",",":")).encode(),
                    method="POST",headers={"Authorization":"Bearer "+self.key,
                    "Content-Type":"application/json","Accept-Encoding":"identity"})
        try:
            return self.opener.open(req,timeout=19)
        except HTTPError as exc:
            if exc.code!=404:
                exc.close()
                raise
            exc.close()
            return None

    def available(self,selected):
        response=self.call("/availability",{"selection":selected})
        if response is None:
            return None
        with response as r:
            if (r.status!=200 or r.headers.get("Content-Encoding","identity").lower()!="identity"
                    or not r.headers.get("Content-Type","").startswith("application/json")):
                raise ValueError("relay response")
            raw=r.read(16385)
            if len(raw)>16384:
                raise ValueError("relay bound")
            return verify_public(json.loads(raw),selected)

    def download(self,selected,fmt,release_id):
        response=self.call("/download",{"selection":selected,"format":fmt,"release_id":release_id})
        if response is None:
            return None
        with response as r:
            if (r.status!=200 or r.headers.get("Content-Encoding","identity").lower()!="identity"
                    or r.headers.get("Content-Type","").split(";")[0]!=FORMATS[fmt]
                    or r.headers.get("X-RPH-Release")!=release_id):
                raise ValueError("relay response")
            reported=r.headers.get("Content-Length","")
            if not re.fullmatch(r"[1-9][0-9]{0,8}",reported):
                raise ValueError("relay size")
            expected=pin({"size":int(reported),"sha256":r.headers.get("X-RPH-SHA256")})
            return checked_bytes(r.read(expected["size"]+1),fmt,expected)

def account_for_request():
    # Identical trusted session/account resolver; no new login or payment path.
    from web.english_rpt_2027_http import _account
    return _account()

def authorize(account,raw):
    # Paid members keep their unlimited access. Original shared free-trial
    # accounting, not a second credit ledger; charge only verified bytes.
    if has_active_paid_access(account):
        return {"allowed":True,"remaining":None}
    from web_v1_telegram_auth_routes import _config
    from web.kp2027_math_canary_web import debit_shared_trial
    from web.rph_delivery_quota import authorize_rendered_document
    config=_config()
    if not config or config.get("account_backend")!="supabase":
        raise ValueError("trial backend")
    return authorize_rendered_document(account,account["telegram_user_id"],raw,
                config["supabase_url"],config["supabase_key"],debit=debit_shared_trial)

def make_blueprint(*,relay_factory=RemoteRelay,get_account=account_for_request,
                   charge=authorize):
    bp=Blueprint("rph_terbeza_drive",__name__)
    def error(status,code):
        return jsonify(error=code,code=code),status
    @bp.after_request
    def private(resp):
        resp.headers.update({"Cache-Control":"private, no-store","Referrer-Policy":"no-referrer",
                             "X-Robots-Tag":"noindex, nofollow","X-Content-Type-Options":"nosniff"})
        resp.vary.add("Cookie")
        return resp

    def allowed():
        account,denial=get_account()
        if denial is not None:
            return None,denial
        if (not isinstance(account,dict) or account.get("authenticated") is not True
                or type(account.get("telegram_user_id")) is not int or account["telegram_user_id"]<=0):
            return None,error(403,"ACCOUNT_NOT_VERIFIED")
        if not has_active_paid_access(account):
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:
                return None,error(503,"TRIAL_UNVERIFIED")
            if remaining==0:
                return None,error(403,"FREE_TRIAL_EXHAUSTED")
        return account,None

    @bp.get(ROOT+"/availability")
    def availability():
        if set(request.args)!=set(FIELDS) or any(len(request.args.getlist(k))!=1 for k in FIELDS):
            return error(400,"INVALID_SELECTION")
        try:
            selected=selection(request.args.to_dict())
        except ValueError:
            return error(400,"INVALID_SELECTION")
        try:
            relay=relay_factory()
        except Exception:
            return error(404,"RPH_TERBEZA_UNAVAILABLE")
        account,denial=allowed()
        if denial is not None:
            return denial
        try:
            data=relay.available(selected)
            if not data:
                return error(404,"RPH_TERBEZA_UNAVAILABLE")
            data=verify_public(data,selected)
        except Exception:
            return error(503,"RPH_TERBEZA_UNAVAILABLE")
        return jsonify(available=True,status="READY",formats=list(FORMATS),release_id=data["release_id"])

    @bp.post(ROOT+"/download")
    def download():
        if request.headers.get("Origin")!=ORIGIN or request.args:
            return error(403,"ORIGIN_REQUIRED")
        if not request.is_json or not 0<(request.content_length or 0)<=8192:
            return error(400,"INVALID_REQUEST")
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or set(data)!={"selection","format","release_id"}:
            return error(400,"INVALID_REQUEST")
        fmt,rid=data["format"],data["release_id"]
        if not isinstance(fmt,str) or fmt not in FORMATS or not isinstance(rid,str) or not HEX.fullmatch(rid):
            return error(400,"INVALID_REQUEST")
        try:
            selected=selection(data["selection"])
        except ValueError:
            return error(400,"INVALID_SELECTION")
        try:
            relay=relay_factory()
        except Exception:
            return error(404,"RPH_TERBEZA_UNAVAILABLE")
        account,denial=allowed()
        if denial is not None:
            return denial
        try:
            raw=relay.download(selected,fmt,rid)
            if raw is None:
                return error(404,"RPH_TERBEZA_UNAVAILABLE")
            if not isinstance(raw,bytes) or not 1000<=len(raw)<=MAX_FILE:
                raise ValueError("bad document")
        except Exception:
            return error(503,"RPH_TERBEZA_UNAVAILABLE")
        try:
            result=charge(account,raw)
        except Exception:
            return error(503,"TRIAL_CHARGE_UNCONFIRMED")
        if not result["allowed"]:
            return error(403,"FREE_TRIAL_EXHAUSTED")
        token=lambda s: re.sub(r"[^A-Za-z0-9_-]","_",s)[:120]
        ext="docx" if fmt=="word" else "pdf"
        name=f"CikguLaju-RPH-Terbeza-T{selected['year']}-{token(selected['subject'])}-{token(selected['lesson'])}.{ext}"
        resp=send_file(BytesIO(raw),mimetype=FORMATS[fmt],as_attachment=True,
                       download_name=name,conditional=False,max_age=0)
        resp.headers["X-RPH-QA-Status"]="READY"
        resp.headers["X-RPH-Release"]=rid
        if result["remaining"] is not None:
            resp.headers["X-RPH-Access-Mode"]="trial"
            resp.headers["X-RPH-Trial-Remaining"]=str(result["remaining"])
        return resp
    return bp
