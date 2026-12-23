"""Private Word/PDF RPH download for BM SK KP2027 Year 1: 353 RPT-aligned PdP.

The source is SHA-pinned and labelled SEMAKAN PELAKSANAAN, not academic final.
Reuse existing session and atomic trial quota. Never expose server credentials.
"""
from __future__ import annotations

from io import BytesIO
import os
from flask import Blueprint, jsonify, request, send_file

from web import kp2027_bm_rpt_aligned as bm
from web import kp2027_bm_5p_release as release

# Ordinary thematic bank is a separately reviewed opt-in; legacy and 5P stay intact.
THEME_FLAG = "CIKGULAJU_KP2027_BM_THEME_V1_ENABLED"
LEGACY_ORDER_FLAG = "CIKGULAJU_RPH_ORDER_KP2027_BM_SK_LEGACY"
THEME_BANK = "bm-theme-v1"

def _thematic_word(number, fields):
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields
    from web import kp2027_bm_premium_candidate_20261204 as premium
    word = premium.draft_word(number, parse_teacher_fields(fields))
    if os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_BM_SK_THEME") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word)
    return word


def thematic_enabled():
    return os.environ.get(THEME_FLAG) == "1"


def five_p_enabled():
    return any(release.released_groups().values())
from web.kp2027_math_canary_web import ORIGIN, debit_shared_trial
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web_v1_sessions import verify_session_ticket


def create_blueprint():
    bp=Blueprint("kp2027_bm_sk_rpt_aligned",__name__)

    @bp.after_request
    def private_headers(resp):
        resp.headers["Cache-Control"]="no-store, private"
        resp.headers["X-Content-Type-Options"]="nosniff"
        resp.headers["Vary"]="Cookie"
        return resp

    def error(message,status,code):
        return jsonify({"error":message,"code":code}),status

    def account_for_request():
        from native_original_access import native_account_for_endpoint
        native = native_account_for_endpoint()
        if native is not None:
            if native.get("native_verified_member") is True and has_active_paid_access(native):
                return {}, native, None
            return None,None,error("Akaun belum disahkan.",403,"ACCOUNT_NOT_VERIFIED")
        config=_config()
        if not config or config.get("account_backend")!="supabase":
            return None,None,error("Semakan akses Web belum tersedia.",503,"LOGIN_BACKEND_UNAVAILABLE")
        uid=verify_session_ticket(request.cookies.get(COOKIE),config["CIKGULAJU_WEB_SESSION_SECRET"])
        if type(uid) is not int or uid<=0:
            return None,None,error("Sila log masuk terlebih dahulu.",401,"AUTH_REQUIRED")
        try:account=_lookup(config,uid)
        except Exception:
            return None,None,error("Semakan akaun belum tersedia.",503,"ACCOUNT_LOOKUP_FAILED")
        if (not isinstance(account,dict) or account.get("authenticated") is not True
                or account.get("telegram_user_id")!=uid):
            return None,None,error("Akaun belum disahkan.",403,"ACCOUNT_NOT_VERIFIED")
        return config,account,None

    @bp.get("/api/kp2027/sk/tahun-1/bahasa-melayu-sk/available")
    def available():
        _,account,denied=account_for_request()
        if denied is not None:return denied
        if not bm.ready():
            return error("Sumber RPH Bahasa Melayu SK masih dalam semakan.",503,"BM_SOURCE_UNAVAILABLE")
        if thematic_enabled() and request.args.get("bank") != "legacy":
            try:
                from web import kp2027_bm_theme_candidate_20261204 as candidate
                from web import kp2027_bm_premium_candidate_20261204 as premium
                items=candidate.candidate_catalogue()
                if [x["no"] for x in items]!=list(premium.expanded()):
                    raise bm.Unavailable("Bank premium tidak lengkap")
            except (bm.Unavailable,OSError,ValueError,TypeError,KeyError,ImportError):
                return error("Katalog tema Bahasa Melayu belum tersedia.",503,"BM_THEME_UNAVAILABLE")
            return jsonify({"groups":{"A":[x["no"] for x in items],"B":[]},"items":{"A":items,"B":[]},
                            "source":"kp2027-bm-theme-v1","catalog_mode":THEME_BANK,
                            "academic_status":"SEMAKAN PELAKSANAAN","rph_variants":["lengkap"],
                            "legacy_five_p_available":not account.get("native_verified_member") and bool(release.released_groups().get("A",[])),
                            "five_p_groups":{"A":[],"B":[]}})
        records=bm.approved_source()
        released_groups={} if account.get("native_verified_member") else release.released_groups()
        five_p_groups={"A":released_groups.get("A",[]),"B":[]}
        return jsonify({
            "groups":{"A":list(range(1,bm.COUNTS["A"]+1)),"B":[]},
            "items":{g:[
                {"no":n,"unit":records[g][str(n)]["unit"],
                 "tajuk":records[g][str(n)]["title"],
                 "sp":records[g][str(n)]["sp_code"]}
                for n in range(1,bm.COUNTS[g]+1) if g=="A"
            ] for g in ("A","B")},
            "source":"kp2027-bm-sk-rpt2027-353-verified",
            "academic_status":"SEMAKAN PELAKSANAAN",
            "rph_variants":["lengkap","5p"] if any(five_p_groups.values()) else ["lengkap"],
            "five_p_groups":five_p_groups,
        })

    @bp.post("/api/kp2027/sk/tahun-1/bahasa-melayu-sk/download")
    def download():
        if request.headers.get("Origin")!=ORIGIN:
            return error("Permintaan mesti daripada Web CikguLaju.",403,"ORIGIN_REQUIRED")
        if not request.is_json or not 0<(request.content_length or 0)<=1024:
            return error("Maklumat RPH tidak sah.",400,"INVALID_REQUEST")
        payload=request.get_json(silent=True)
        if (not isinstance(payload,dict) or not {"group","lesson","format"}.issubset(payload)
                or set(payload)-{"group","lesson","format","rph_variant","bank"}-EXTRA_FIELDS):
            return error("Pilihan PdP atau maklumat RPH tidak lengkap.",400,"INVALID_SELECTION")
        group,number,fmt=payload["group"],payload["lesson"],payload["format"]
        # Archived B IDs may refer to different lesson content; refresh the common bank.
        if group!="A":
            return error("Sila pilih semula PdP daripada bank tunggal.",404,"LESSON_NOT_AVAILABLE")
        variant=payload.get("rph_variant","lengkap")
        bank=payload.get("bank","legacy")
        if bank not in ("legacy",THEME_BANK) or (bank==THEME_BANK and (not thematic_enabled() or variant!="lengkap")):
            return error("Bank RPH ini belum tersedia.",404,"RPH_BANK_UNAVAILABLE")
        if variant not in ("lengkap","5p") or (variant=="5p" and not release.is_released(group,number)):
            return error("Pilihan format RPH belum tersedia.",404,"RPH_VARIANT_UNAVAILABLE")
        try:
            if fmt not in bm.FMTS:raise bm.Unavailable("Format tidak sah")
            if bank==THEME_BANK:
                from web import kp2027_bm_theme_candidate_20261204 as candidate
                candidate.candidate_lesson(number)
            else:
                bm.lesson(group,number)
        except (bm.Unavailable,TypeError,ValueError):
            return error("PdP yang dipilih belum tersedia.",404,"LESSON_NOT_AVAILABLE")
        config,account,denied=account_for_request()
        if denied is not None:return denied
        if account.get("native_verified_member") and variant=="5p":
            return error("Sumber RPH 5P belum disambungkan.",503,"NATIVE_FEATURE_NOT_READY")
        paid=has_active_paid_access(account)
        if not paid:
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:
                return error("Baki janaan tidak dapat disahkan.",503,"TRIAL_UNVERIFIED")
            if remaining==0:
                return error("10 janaan percuma telah habis. Aktifkan langganan.",403,"FREE_TRIAL_EXHAUSTED")
        try:
            fields={k:payload[k] for k in EXTRA_FIELDS if k in payload}
            if variant=="5p":
                from web import kp2027_bm_5p
                output=kp2027_bm_5p.render(group,number,fmt,fields,reviewed=True)
            elif bank==THEME_BANK:
                word=_thematic_word(number,fields)
                if fmt=="word":
                    output=word
                else:
                    from web import rpt_word_master_remote
                    output=rpt_word_master_remote.convert(word,1,timeout=90)
                if not 2000<=len(output)<=2000000:raise bm.Unavailable("Saiz RPH tidak sah")
            elif os.environ.get(LEGACY_ORDER_FLAG)=="1":
                from web.kp2027_bm_legacy_house_order import render
                output=render(bm.render(group,number,"word",fields),fmt)
            else:
                output=bm.render(group,number,fmt,fields)
        except TeacherFieldError as exc:
            return error(str(exc),400,"INVALID_TEACHER_FIELDS")
        except (bm.Unavailable,RuntimeError,OSError,ValueError,TypeError,KeyError,ImportError):
            return error("RPH belum berjaya disediakan. Kuota tidak ditolak.",503,"RPH_RENDER_UNAVAILABLE")
        trial_remaining=None
        if not paid:
            try:
                result=authorize_rendered_document(
                    account,account["telegram_user_id"],output,
                    config["supabase_url"],config["supabase_key"],debit=debit_shared_trial)
            except Exception:
                return error("Status kuota belum dapat disahkan. Sila semak baki akaun.",503,"TRIAL_CHARGE_UNCONFIRMED")
            if not result["allowed"]:
                return error("Baki janaan RPH telah habis.",403,"FREE_TRIAL_EXHAUSTED")
            trial_remaining=result["remaining"]
        ext,mime=bm.FMTS[fmt]
        resp=send_file(BytesIO(output),mimetype=mime,as_attachment=True,
            download_name=f"CIKGULAJU_RPH_BM_SK_KP2027_T1_{group}_PDP{number:03d}{'_5P' if variant=='5p' else ''}_SEMAKAN.{ext}",
            conditional=False)
        resp.headers["X-RPH-Curriculum"]="KP2027-Year1-BM-SK"
        resp.headers["X-RPH-QA-Status"]="SEMAKAN-PELAKSANAAN"
        resp.headers["X-RPH-Variant"]=variant
        resp.headers["X-RPH-Bank"]=bank
        if trial_remaining is not None:
            resp.headers["X-RPH-Trial-Remaining"]=str(trial_remaining)
        return resp
    return bp
