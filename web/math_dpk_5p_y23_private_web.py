"""Unregistered DPK Y2/Y3 test-only delivery routes; no production access."""
from io import BytesIO
from flask import Blueprint, current_app, jsonify, request, send_file
from web.kp2027_math_canary_web import ORIGIN
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError
from web.rph_delivery_quota import has_active_paid_access
from web_v1_telegram_auth_routes import COOKIE
from web_v1_sessions import verify_session_ticket
from web.math_dpk_5p_y23_private_selection import select_private
from web.math_dpk_5p_y23_private import render_private, render_published
from web.math_dpk_5p_y23_release import is_released, FLAG
from web.kp2027_math_canary_web import debit_shared_trial
from web.rph_delivery_quota import authorize_rendered_document
from web_v1_telegram_auth_routes import _config, _lookup
import os

URL="/qa/math-dpk/y23/5p/download"
AVAILABILITY_URL="/qa/math-dpk/y23/5p/available"

def create_blueprint(*, account_config=None, account_lookup=None, authorize=None, published=False):
    if published:
        account_config=_config
        account_lookup=_lookup
        def authorize(account,uid,output):
            config=account_config()
            return authorize_rendered_document(account,uid,output,config['supabase_url'],config['supabase_key'],debit=debit_shared_trial)
    elif not all(callable(x) for x in (account_config,account_lookup,authorize)):
        raise ValueError('Missing private dependencies')
    bp=Blueprint("math_dpk_y23_release" if published else "math_dpk_y23_private",__name__)
    status="INTERNAL-REVIEWED" if published else "DRAFT-NOT-FOR-TEACHING"
    def route_enabled():
        return os.getenv(FLAG,"0")=="1" if published else current_app.testing and not os.getenv("RENDER_SERVICE_ID")
    def error(status,code):
        return jsonify(error=code,code=code),status
    @bp.after_request
    def private(resp):
        resp.headers["Cache-Control"]="no-store, private"
        resp.headers["X-Content-Type-Options"]="nosniff"
        resp.headers["Vary"]="Cookie"
        return resp
    def account_for_request():
        config=account_config()
        if not config or config.get("account_backend")!="supabase":
            return None,None,None,error(503,"LOGIN_BACKEND_UNAVAILABLE")
        uid=verify_session_ticket(request.cookies.get(COOKIE),config["CIKGULAJU_WEB_SESSION_SECRET"])
        if type(uid) is not int or uid<=0:
            return None,None,None,error(401,"AUTH_REQUIRED")
        try:
            account=account_lookup(config,uid)
        except Exception:
            return None,None,None,error(503,"ACCOUNT_LOOKUP_FAILED")
        if (not isinstance(account,dict) or account.get("authenticated") is not True
                or account.get("telegram_user_id")!=uid):
            return None,None,None,error(403,"ACCOUNT_NOT_VERIFIED")
        return config,uid,account,None

    @bp.get("/api/kssr/sk/math-dpk/5p/available" if published else AVAILABILITY_URL)
    def availability():
        if not route_enabled():
            return error(404,"MATH_DPK_5P_UNAVAILABLE")
        config,uid,account,denied=account_for_request()
        if denied is not None:
            return denied
        if set(request.args) != {"year","subject","unit","lesson"} or any(len(request.args.getlist(k))!=1 for k in request.args):
            return error(400,"INVALID_SELECTION")
        y=request.args.get("year")
        if y not in ("2","3") or request.args.get("subject")!="MATH_DPK3":
            return error(404,"UNSUPPORTED_SELECTION")
        if not has_active_paid_access(account):
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:
                return error(503,"TRIAL_UNVERIFIED")
            if remaining==0:
                return error(403,"FREE_TRIAL_EXHAUSTED")
        try:
            if published and not is_released(int(y),request.args["lesson"]):
                return error(404,"MATH_DPK_5P_UNAVAILABLE")
            select_private(int(y),"MATH_DPK3",request.args["unit"],request.args["lesson"])
        except Exception:
            return error(503,"RPH_SOURCE_UNAVAILABLE")
        return jsonify(available=True,formats=["word","pdf"],status=status)
    @bp.post("/api/kssr/sk/math-dpk/5p/download" if published else URL)
    def download():
        if not route_enabled():
            return error(404,"MATH_DPK_5P_UNAVAILABLE")
        if request.headers.get("Origin")!=ORIGIN:
            return error(403,"ORIGIN_REQUIRED")
        if not request.is_json or not 0<(request.content_length or 0)<=4096:
            return error(400,"INVALID_REQUEST")
        payload=request.get_json(silent=True)
        required={"year","subject","unit","lesson","format","rph_variant"}
        if (not isinstance(payload,dict) or not required.issubset(payload)
                or set(payload)-required-EXTRA_FIELDS):
            return error(400,"INVALID_REQUEST")
        year,fmt=payload["year"],payload["format"]
        if (type(year) is not int or year not in (2,3) or payload["subject"]!="MATH_DPK3"
                or payload["rph_variant"]!="5p" or fmt not in ("word","pdf")
                or not isinstance(payload["unit"],str) or not isinstance(payload["lesson"],str)):
            return error(404,"UNSUPPORTED_SELECTION")
        config,uid,account,denied=account_for_request()
        if denied is not None:
            return denied
        if not has_active_paid_access(account):
            balance=account.get("free_remaining")
            if type(balance) is not int or not 0<=balance<=10:
                return error(503,"TRIAL_UNVERIFIED")
            if balance==0:
                return error(403,"FREE_TRIAL_EXHAUSTED")
        try:
            if published and not is_released(year,payload["lesson"]):
                return error(404,"MATH_DPK_5P_UNAVAILABLE")
            row=select_private(year,"MATH_DPK3",payload["unit"],payload["lesson"])
            renderer=render_published if published else render_private
            output=renderer(row["lesson_id"],fmt,{k:payload[k] for k in EXTRA_FIELDS if k in payload})
            if not isinstance(output,bytes) or not 1000 <= len(output) <= 15*1024*1024 or not output.startswith(b"%PDF-" if fmt=="pdf" else b"PK\x03\x04"):
                raise ValueError("Empty document")
        except TeacherFieldError:
            return error(400,"INVALID_TEACHER_FIELDS")
        except Exception:
            return error(503,"RPH_RENDER_UNAVAILABLE")
        try:
            result=authorize(account,uid,output)
        except Exception:
            return error(503,"TRIAL_CHARGE_UNCONFIRMED")
        if not result["allowed"]:
            return error(403,"FREE_TRIAL_EXHAUSTED")
        ext,mime=("docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document") if fmt=="word" else ("pdf","application/pdf")
        resp=send_file(BytesIO(output),mimetype=mime,as_attachment=True,
                       download_name=f"CIKGULAJU_{row['lesson_id']}_5P{'' if published else '_DRAF_QA'}.{ext}",conditional=False)
        resp.headers["X-RPH-QA-Status"]=status
        if result["remaining"] is not None:
            resp.headers["X-RPH-Trial-Remaining"]=str(result["remaining"])
        return resp
    return bp
