"""Unregistered Mathematics SK 5P QA routes. No production access until release approval."""
from io import BytesIO
from flask import Blueprint, current_app, jsonify, request, send_file
from web.kp2027_math_canary_web import ORIGIN, debit_shared_trial
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web_v1_sessions import verify_session_ticket
from web.math_sk_5p_candidate_selection import select_candidate
from web.math_sk_5p_release import is_released, FLAG
import os


def released(year,lesson):
    if year==4:
        return is_released(year,lesson)
    if year in (2,3):
        from web.math_sk_y23_5p_archive import is_released as y23_released
        return y23_released(year,lesson)
    from web.math_sk_5p_y56_release import is_released as y56_released
    return y56_released(year,lesson)

URL="/qa/math-sk/5p/download"
AVAILABILITY_URL="/qa/math-sk/5p/available"

def create_blueprint(*,published=False):
    bp=Blueprint("math_sk_5p_release" if published else "math_sk_5p_candidate",__name__)
    status="INTERNAL-REVIEWED" if published else "DRAFT-NOT-FOR-TEACHING"
    def route_enabled():
        return os.getenv(FLAG,"1")=="1" if published else current_app.testing and not os.getenv("RENDER_SERVICE_ID")
    def error(status,code):
        return jsonify(error=code,code=code),status
    @bp.after_request
    def private(resp):
        resp.headers["Cache-Control"]="no-store, private"
        resp.headers["X-Content-Type-Options"]="nosniff"
        resp.headers["Vary"]="Cookie"
        return resp
    def account_for_request():
        config=_config()
        if not config or config.get("account_backend")!="supabase":
            return None,None,None,error(503,"LOGIN_BACKEND_UNAVAILABLE")
        uid=verify_session_ticket(request.cookies.get(COOKIE),config["CIKGULAJU_WEB_SESSION_SECRET"])
        if type(uid) is not int or uid<=0:
            return None,None,None,error(401,"AUTH_REQUIRED")
        try:
            account=_lookup(config,uid)
        except Exception:
            return None,None,None,error(503,"ACCOUNT_LOOKUP_FAILED")
        if (not isinstance(account,dict) or account.get("authenticated") is not True
                or account.get("telegram_user_id")!=uid):
            return None,None,None,error(403,"ACCOUNT_NOT_VERIFIED")
        return config,uid,account,None

    @bp.get("/api/kssr/sk/math/5p/available" if published else AVAILABILITY_URL)
    def availability():
        if not route_enabled():
            return error(404,"MATH_SK_5P_UNAVAILABLE")
        config,uid,account,denied=account_for_request()
        if denied is not None:
            return denied
        if set(request.args) != {"year","subject","unit","lesson"} or any(len(request.args.getlist(k))!=1 for k in request.args):
            return error(400,"INVALID_SELECTION")
        y=request.args.get("year")
        if y not in (("2","3","4","5","6") if published else ("4",)) or request.args.get("subject")!="MATH":
            return error(404,"UNSUPPORTED_SELECTION")
        if not has_active_paid_access(account):
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:
                return error(503,"TRIAL_UNVERIFIED")
            if remaining==0:
                return error(403,"FREE_TRIAL_EXHAUSTED")
        try:
            if published and not released(int(y),request.args["lesson"]):
                return error(404,"MATH_SK_5P_UNAVAILABLE")
            if y in ("2","3"):
                from web.math_sk_y23_5p_archive import select_verified
                select_verified(int(y),request.args["unit"],request.args["lesson"])
            elif y=="4":
                row=select_candidate(int(y),"MATH",request.args["unit"],request.args["lesson"])
                from web.math_sk_5p_candidate_render import locked_source
                locked_source(row)
                if published:
                    from web import universal_upper_math_5p as upper
                    if upper.migrated(int(y),request.args["lesson"]) and not upper.available(int(y),request.args["lesson"]):
                        return error(404,"MATH_SK_5P_UNAVAILABLE")
            else:
                from web.math_sk_5p_y56_private_selection import select_private
                select_private(int(y),"MATH",request.args["unit"],request.args["lesson"])
        except Exception:
            return error(503,"RPH_SOURCE_UNAVAILABLE")
        return jsonify(available=True,formats=["word","pdf"],status=status)
    @bp.post("/api/kssr/sk/math/5p/download" if published else URL)
    def download():
        if not route_enabled():
            return error(404,"MATH_SK_5P_UNAVAILABLE")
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
        if (type(year) is not int or year not in ((2,3,4,5,6) if published else (4,)) or payload["subject"]!="MATH"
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
            if published and not released(year,payload["lesson"]):
                return error(404,"MATH_SK_5P_UNAVAILABLE")
            teacher={k:payload[k] for k in EXTRA_FIELDS if k in payload}
            if year in (2,3):
                from web.math_sk_y23_5p_archive import select_verified, render_published
                row=select_verified(year,payload["unit"],payload["lesson"])
                output=render_published(row,fmt,teacher)
            elif year==4:
                row=select_candidate(year,"MATH",payload["unit"],payload["lesson"])
                from web.math_sk_5p_candidate_render import render_selected
                from web import universal_upper_math_5p as upper
                if published and upper.migrated(year,payload["lesson"]):
                    output=upper.render(year,payload["lesson"],fmt,teacher,
                        authorize=lambda key: key in {upper.prefix(year,payload["lesson"])+"word",
                                                       upper.prefix(year,payload["lesson"])+"pdf"})
                else:
                    output=render_selected(row,fmt,teacher,published=published)
            else:
                from web.math_sk_5p_y56_private_selection import select_private
                from web.math_sk_5p_y56_private import render_published
                row=select_private(year,"MATH",payload["unit"],payload["lesson"])
                output=render_published(row["lesson_id"],fmt,teacher)
            if not isinstance(output,bytes) or not 1000 <= len(output) <= 15*1024*1024 or not output.startswith(b"%PDF-" if fmt=="pdf" else b"PK\x03\x04"):
                raise ValueError("Empty document")
        except TeacherFieldError:
            return error(400,"INVALID_TEACHER_FIELDS")
        except Exception:
            return error(503,"RPH_RENDER_UNAVAILABLE")
        try:
            result=authorize_rendered_document(account,uid,output,config["supabase_url"],
                       config["supabase_key"],debit=debit_shared_trial)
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
