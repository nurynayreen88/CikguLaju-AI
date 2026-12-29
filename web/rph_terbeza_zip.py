"""New complete-set Drive ZIP surface; same Rakan entitlement and reservation."""
import hashlib,hmac,json,re
from io import BytesIO
from flask import Blueprint,jsonify,request,send_file
from web.rph_terbeza_drive import RemoteRelay, ORIGIN, account_for_request
from web.rph_terbeza_contract import HEX
from web.rph_terbeza_zip_contract import MIME, MAX_ZIP, verify_public_zip, zip_selection
ROOT="/api/web/rph/terbeza-zip"
def reservation(uid):
    from web.rph_partner_zip import _config,_post
    config=_config()
    if not isinstance(config,dict) or config.get("account_backend")!="supabase": raise ValueError("ZIP quota unavailable")
    return _post(config,"/rest/v1/rpc/cikgulaju_reserve_partner_word_zip",{"p_uid":uid})
def make_zip_blueprint(*, relay_factory=RemoteRelay,get_account=account_for_request,reserve=reservation):
    bp=Blueprint("rph_terbeza_zip",__name__)
    @bp.after_request
    def private(resp):
        resp.headers.update({"Cache-Control":"private, no-store","Referrer-Policy":"no-referrer","X-Robots-Tag":"noindex, nofollow","X-Content-Type-Options":"nosniff"})
        resp.vary.add("Cookie")
        return resp
    def error(status):
        return jsonify(error="ZIP RPH belum tersedia." if status!=429 else "Had 5 muat turun ZIP hari ini sudah dicapai."),status
    def admit():
        account,denial=get_account()
        if denial is not None: return None,denial
        if not isinstance(account,dict) or account.get("rakan_pembangun") is not True or type(account.get("telegram_user_id")) is not int or account["telegram_user_id"]<1:
            return None,error(403)
        return account,None
    def entries(relay):
        response=relay.call("/zip/catalog",{})
        if response is None: return []
        with response as r:
            if r.status!=200 or r.headers.get("Content-Encoding","identity").lower()!="identity" or not r.headers.get("Content-Type","").startswith("application/json"):
                raise ValueError("ZIP catalogue")
            raw=r.read(16385)
            if len(raw)>16384: raise ValueError("ZIP catalogue bound")
            data=json.loads(raw)
        if not isinstance(data,dict) or set(data)!={"entries"} or not isinstance(data["entries"],list) or len(data["entries"])>4:
            raise ValueError("ZIP catalogue shape")
        items=[verify_public_zip(v) for v in data["entries"]]
        if len({i["release_id"] for i in items})!=len(items): raise ValueError("duplicate archive")
        return items
    @bp.get(ROOT+"/catalog")
    def catalog():
        if request.args: return error(400)
        account,denial=admit()
        if denial is not None: return denial
        try: return jsonify(entries=entries(relay_factory()))
        except Exception: return error(503)
    @bp.post(ROOT+"/download")
    def download():
        if request.headers.get("Origin")!=ORIGIN or request.args: return error(403)
        if not request.is_json or not 0<(request.content_length or 0)<=4096: return error(400)
        j=request.get_json(silent=True)
        if not isinstance(j,dict) or set(j)!={"selection","release_id"} or not isinstance(j["release_id"],str) or not HEX.fullmatch(j["release_id"]): return error(400)
        try: selected=zip_selection(j["selection"])
        except ValueError: return error(400)
        account,denial=admit()
        if denial is not None: return denial
        try:
            relay=relay_factory()
            # Re-check current independent ready pin before any reservation.
            match=[v for v in entries(relay) if v["release_id"]==j["release_id"] and v["selection"]==selected]
            if len(match)!=1: return error(404)
            expected=match[0]["archive"]
            response=relay.call("/zip/download",j)
            if response is None: return error(404)
            with response as r:
                if r.status!=200 or r.headers.get("Content-Encoding","identity").lower()!="identity" or r.headers.get("Content-Type","").split(";")[0]!=MIME or r.headers.get("X-RPH-Release")!=j["release_id"] or r.headers.get("Content-Length")!=str(expected["size"]) or r.headers.get("X-RPH-SHA256")!=expected["sha256"]:
                    raise ValueError("ZIP relay response")
                raw=r.read(expected["size"]+1)
            if len(raw)!=expected["size"] or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),expected["sha256"]): raise ValueError("ZIP integrity")
            ok=reserve(account["telegram_user_id"])
            if ok is False: return error(429)
            if ok is not True: raise ValueError("ZIP quota unconfirmed")
            name="CikguLaju-RPH-Biasa-dan-Terbeza-"+selected["curriculum"].upper()+"-T"+selected["year"]+"-"+selected["subject"]+".zip"
            return send_file(BytesIO(raw),mimetype=MIME,as_attachment=True,download_name=name,conditional=False,etag=False,max_age=0)
        except Exception: return error(503)
    return bp
