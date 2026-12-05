"""Private BM Year 2 draft review only. Never register as a teacher release."""
import os
from io import BytesIO
from flask import Blueprint, jsonify, request, send_file, Response
from secrets import token_urlsafe
from web.admin_usage_web import allowed_admin_ids
from web_v1_sessions import verify_session_ticket
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError
from web.kp2027_math_canary_web import ORIGIN

FLAG="CIKGULAJU_BM_Y2_ADMIN_REVIEW_ENABLED"
BASE="/api/web/admin/bm-y2-premium-review"
PKJR_FLAG="CIKGULAJU_BM_Y2_PKJR_ADMIN_REVIEW_ENABLED"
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
    @bp.get(BASE)
    def review_page():
        error=denied()
        if error is not None:return error
        nonce=token_urlsafe(24)
        html="""<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Semakan RPH BM Tahun 2 | CikguLaju</title>
<style nonce="__NONCE__">body{font:16px system-ui,sans-serif;max-width:760px;margin:36px auto;padding:0 18px;color:#182b42;background:#f6f8fb}main{background:white;padding:24px;border:1px solid #ccd7e3;border-radius:12px}h1{font-size:23px}label{display:block;margin-top:16px;font-weight:600}select,button{font:inherit;padding:10px;max-width:100%;border:1px solid #a7b5c4;border-radius:6px}select{width:100%;background:white}button{margin:12px 8px 0 0;background:#163d69;color:white}button:disabled{opacity:.5}#detail{white-space:pre-wrap}small{color:#526477}#status{min-height:24px}</style>
<main><a href="/">Kembali ke CikguLaju</a><h1>Semakan admin · BM KSSR SK Tahun 2</h1><p>Draf semakan akademik, bukan bahan edaran guru. Muat turun semakan tidak menolak kuota.</p><label for="theme">Tema</label><select id="theme" disabled></select><label for="unit">Unit</label><select id="unit" disabled></select><label for="lesson">PdP</label><select id="lesson" disabled></select><p id="detail"></p><label for="variant">Versi semakan</label><select id="variant" disabled><option value="bm">BM asal (draf)</option></select><p id="pkjr-note" hidden>Cadangan PKJR sahaja; agihan dan tempoh belum diluluskan.</p><button id="word" disabled>Muat turun Word</button><button id="pdf" disabled>Muat turun PDF</button><p id="status" role="status" aria-live="polite">Memuatkan katalog...</p><small>Bank guru sedia ada tidak berubah.</small></main>
<script nonce="__NONCE__">
const base="/api/web/admin/bm-y2-premium-review", el=id=>document.getElementById(id);
let rows=[],busy=false;
function options(id,values){const s=el(id);s.replaceChildren();for(const v of values){const o=document.createElement("option");o.value=String(v.value);o.textContent=v.label;s.append(o)}s.disabled=!values.length}
function unique(values){return [...new Set(values)].map(v=>({value:v,label:v}))}
function selected(){return rows.find(r=>String(r.pdp)===el("lesson").value)}
function show(){const r=selected();const pkjr=el("variant").value==="pkjr"&&r?.pkjr_proposed===true;el("detail").textContent=r?r.sp:"";el("pkjr-note").hidden=!pkjr;el("word").disabled=busy||!r;el("pdf").disabled=busy||!r;el("variant").disabled=busy||!r?.pkjr_proposed}
function lessons(){options("lesson",rows.filter(r=>r.theme===el("theme").value&&r.unit===el("unit").value).map(r=>({value:r.pdp,label:"PdP "+String(r.pdp).padStart(3,"0")+" — "+r.title})));variants()}
function variants(){const r=selected();const choices=[{value:"bm",label:"BM asal (draf)"}];if(r?.pkjr_proposed===true)choices.push({value:"pkjr",label:"BM + PKJR (cadangan draf)"});options("variant",choices);show()}
function units(){options("unit",unique(rows.filter(r=>r.theme===el("theme").value).map(r=>r.unit)));lessons()}
el("theme").addEventListener("change",units);el("unit").addEventListener("change",lessons);el("lesson").addEventListener("change",variants);el("variant").addEventListener("change",show);
async function download(format){const r=selected();if(!r||busy)return;busy=true;show();el("status").textContent="Menyediakan "+format.toUpperCase()+"...";try{const pkjr=el("variant").value==="pkjr";const response=await fetch(base+(pkjr?"/pkjr-download":"/download"),{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify({lesson:r.pdp,format})});if(!response.ok)throw Error("Muat turun gagal ("+response.status+").");const url=URL.createObjectURL(await response.blob());const a=document.createElement("a");a.href=url;a.download="CIKGULAJU_BM_T2_PDP"+String(r.pdp).padStart(3,"0")+(pkjr?"_PKJR_DRAF.":"_DRAF.")+(format==="word"?"docx":"pdf");document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);el("status").textContent="Fail semakan disediakan."}catch(e){el("status").textContent=e.message}finally{busy=false;show()}}
el("word").addEventListener("click",()=>download("word"));el("pdf").addEventListener("click",()=>download("pdf"));
(async()=>{try{const response=await fetch(base+"/catalogue",{credentials:"same-origin"});if(!response.ok)throw Error("Katalog tidak tersedia ("+response.status+").");const data=await response.json();if(data.public_release!==false||!Array.isArray(data.items)||data.items.length!==164)throw Error("Katalog tidak lengkap.");rows=data.items;options("theme",unique(rows.map(r=>r.theme)));units();el("status").textContent="164 PdP tersedia untuk semakan."}catch(e){el("status").textContent=e.message}})();
</script></html>"""
        response=Response(html.replace("__NONCE__",nonce),mimetype="text/html")
        response.headers["Content-Security-Policy"]="default-src 'none'; script-src 'nonce-"+nonce+"'; style-src 'nonce-"+nonce+"'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        return response
    @bp.get(BASE+"/catalogue")
    def catalogue():
        error=denied()
        if error is not None:return error
        try:
            from tools import bm_kssr_y2_premium_print_candidate_20261204 as master
            if master.render_numbers()!=list(range(1,165)):raise ValueError("Coverage")
            pkjr_slots=set()
            if os.environ.get(PKJR_FLAG)=="1":
                from tools.bm_kssr_y2_pkjr_print_candidate_20261205 import proposals
                pkjr_slots=set(proposals())
            rows=[]
            for n in master.render_numbers():
                row=master.print_record(n);ref=master.print_reference(n)
                rows.append(dict(pdp=n,theme=row["theme"],unit=row["unit"],title=row["title"],sp=ref["sp"],status="DRAFT_HOLD",pkjr_proposed=n in pkjr_slots))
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
    @bp.post(BASE+"/pkjr-download")
    def pkjr_download():
        error=denied()
        if error is not None:return error
        if os.environ.get(PKJR_FLAG)!="1":return jsonify(error="Semakan PKJR belum dibuka"),404
        if request.headers.get("Origin")!=ORIGIN:return jsonify(error="Origin tidak sah"),403
        if not request.is_json or not 0<(request.content_length or 0)<=2048:return jsonify(error="Permintaan tidak sah"),400
        payload=request.get_json(silent=True)
        if not isinstance(payload,dict) or set(payload)!={"lesson","format"}:return jsonify(error="Pilihan tidak sah"),400
        n,fmt=payload["lesson"],payload["format"]
        if type(n) is not int or fmt not in ("word","pdf"):return jsonify(error="Pilihan tidak sah"),400
        try:
            from tools.bm_kssr_y2_pkjr_print_candidate_20261205 import proposals,draft_integrated_word
            if n not in proposals():return jsonify(error="Tiada cadangan PKJR untuk PdP ini"),400
            raw=draft_integrated_word(n)
            if fmt=="pdf":
                from web.rpt_word_master_remote import convert
                raw=convert(raw,1,timeout=90)
            if not isinstance(raw,bytes) or not 8000<=len(raw)<=2000000 or not raw.startswith(b"PK" if fmt=="word" else b"%PDF-"):raise ValueError("Invalid document")
        except Exception:return jsonify(error="Dokumen semakan PKJR tidak tersedia; tiada kuota ditolak"),503
        ext,mime=("docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document") if fmt=="word" else ("pdf","application/pdf")
        response=send_file(BytesIO(raw),mimetype=mime,as_attachment=True,download_name=f"CIKGULAJU_BM_T2_PDP{n:03d}_PKJR_DRAF.{ext}",conditional=False)
        response.headers["X-RPH-QA-Status"]="DRAFT-HOLD"
        return response
    return bp
