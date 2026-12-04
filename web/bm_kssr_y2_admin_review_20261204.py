"""Private BM Year 2 draft review only. Never register as a teacher release."""
import os
from io import BytesIO
from flask import Blueprint, jsonify, request, send_file
from web.admin_usage_web import allowed_admin_ids
from web_v1_sessions import verify_session_ticket
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError
from web.kp2027_math_canary_web import ORIGIN

FLAG="CIKGULAJU_BM_Y2_ADMIN_REVIEW_ENABLED"
BASE="/api/web/admin/bm-y2-premium-review"
def create_blueprint():
    bp=Blueprint("bm_y2_premium_admin_review",__name__)
    @bp.after_request
    def private_headers(response):
        response.headers["Cache-Control"]="no-store, private"
        response.headers["Vary"]="Cookie"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response
    def denied():
        if os.environ.get(FLAG)!="1":return jsonify(error="Semakan belum dibuka"),404
        conf=_config()
        if not conf or conf.get("account_backend")!="supabase":return jsonify(error="Semakan akaun tidak tersedia"),503
        uid=verify_session_ticket(request.cookies.get(COOKIE),conf["CIKGULAJU_WEB_SESSION_SECRET"])
        if type(uid) is not int or uid<=0:return jsonify(error="Sila log masuk"),401
        if uid not in allowed_admin_ids():return jsonify(error="Akses admin diperlukan"),403
        try:account=_lookup(conf,uid)
        except Exception:return jsonify(error="Semakan akaun gagal"),503
        if not isinstance(account,dict) or account.get("authenticated") is not True or account.get("telegram_user_id")!=uid:
            return jsonify(error="Akaun tidak disahkan"),403
        return None
    @bp.get(BASE+"/catalogue")
    def catalogue():
        error=denied()
        if error is not None:return error
        try:
            from tools import bm_kssr_y2_premium_print_candidate_20261204 as master
            if master.render_numbers()!=list(range(1,165)):raise ValueError("Coverage")
            rows=[]
            for n in master.render_numbers():
                row=master.print_record(n);ref=master.print_reference(n)
                rows.append(dict(pdp=n,theme=row["theme"],unit=row["unit"],title=row["title"],sp=ref["sp"],status="DRAFT_HOLD"))
            return jsonify(items=rows,academic_status="DRAF SEMAKAN",public_release=False)
        except Exception:
            return jsonify(error="Katalog semakan tidak tersedia"),503
    @bp.post(BASE+"/download")
    def download():
        error=denied()
        if error is not None:return error
        if request.headers.get("Origin")!=ORIGIN:return jsonify(error="Origin tidak sah"),403
        if not request.is_json or not 0<(request.content_length or 0)<=2048:return jsonify(error="Permintaan tidak sah"),400
        payload=request.get_json(silent=True)
        if not isinstance(payload,dict) or not {"lesson","format"}<=set(payload) or set(payload)-{"lesson","format"}-EXTRA_FIELDS:return jsonify(error="Pilihan tidak sah"),400
        n,fmt=payload["lesson"],payload["format"]
        if type(n) is not int or not 1<=n<=164 or fmt not in ("word","pdf"):return jsonify(error="PdP atau format tidak sah"),400
        try:
            from tools import bm_kssr_y2_premium_print_candidate_20261204 as master
            raw=master.draft_word(n,{k:payload[k] for k in EXTRA_FIELDS if k in payload})
            if fmt=="pdf":
                from web.rpt_word_master_remote import convert
                raw=convert(raw,1,timeout=90)
            if not isinstance(raw,bytes) or not 8000<=len(raw)<=2000000 or not raw.startswith(b"PK" if fmt=="word" else b"%PDF-"):raise ValueError("Invalid document")
        except TeacherFieldError as exc:return jsonify(error=str(exc)),400
        except Exception:return jsonify(error="Dokumen semakan tidak tersedia; tiada kuota ditolak"),503
        ext,mime=("docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document") if fmt=="word" else ("pdf","application/pdf")
        response=send_file(BytesIO(raw),mimetype=mime,as_attachment=True,download_name=f"CIKGULAJU_BM_T2_PDP{n:03d}_DRAF.{ext}",conditional=False)
        response.headers["X-RPH-QA-Status"]="DRAFT-HOLD"
        return response
    return bp
