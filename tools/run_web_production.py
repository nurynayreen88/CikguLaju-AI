"""CikguLaju dedicated Web WSGI entrypoint (independent of Telegram runtime).

Start: gunicorn --bind 0.0.0.0:$PORT tools.run_web_production:app
Server secrets remain in Render environment variables, never source control.
"""
import os

# Import the Word renderer on the main thread before background preflights
# can contend for the same Python import lock as a teacher download.
# Preserve web boot if the optional dependency is unavailable.
try:
    import docx as _startup_word_renderer
except ImportError:
    _startup_word_renderer = None

# The PDF validator can be imported by both a startup probe and a served
# request. Finish importing it before Gunicorn forks or any probes start.
try:
    import fitz as _startup_pdf_validator
except ImportError:
    _startup_pdf_validator = None

from flask import jsonify
from tools.run_web_v1_preview import app
from web_v1_telegram_auth_routes import _config
from web.teacher_profile_routes import bp as teacher_profile_bp
app.register_blueprint(teacher_profile_bp)
from web.pwa_routes import bp as pwa_bp
app.register_blueprint(pwa_bp)
from web.teacher_workspace import install as install_teacher_workspace
install_teacher_workspace(app)

# Read-only capability probe; does not enable Word-master downloads.
import shutil as _rpt_shutil
import logging as _rpt_logging
_rpt_logging.getLogger("gunicorn.error").info("RPT_WORD_MASTER_RUNTIME converter_present=%s", bool(_rpt_shutil.which("libreoffice") or _rpt_shutil.which("soffice")))
# Probe only when configured; do not send teacher information. Keep startup
# healthy if the free converter is sleeping or temporarily unavailable.
if os.environ.get("CIKGULAJU_WORD_MASTER_REMOTE_PROBE")=="1":
    from web import rpt_word_master_remote as _rpt_remote
    import threading as _rpt_threading
    def _rpt_synthetic_probe():
        try:
            _rpt_remote.smoke()
            _rpt_logging.getLogger("gunicorn.error").info("RPT_WORD_MASTER_HTTPS_SMOKE_OK")
        except Exception as exc:
            _rpt_logging.getLogger("gunicorn.error").warning("RPT_WORD_MASTER_HTTPS_SMOKE_FAILED %s",type(exc).__name__)
# Converter probes are scheduled by the serial coordinator below.


from web.rph_hari_ini_web import bp as rph_hari_ini_bp
app.register_blueprint(rph_hari_ini_bp)
from web.rph_partner_zip import make_blueprint as make_partner_word_zip
app.register_blueprint(make_partner_word_zip())
# Private Drive RPH Terbeza; no release without dedicated relay key + READY manifest.
from web.rph_terbeza_drive import make_blueprint as make_terbeza_drive
from web.rph_terbeza_zip import make_zip_blueprint as make_terbeza_zip
app.register_blueprint(make_terbeza_drive())
app.register_blueprint(make_terbeza_zip())
from web.erph_records_web import bp as erph_records_bp
app.register_blueprint(erph_records_bp)
from web.pbd_routes import bp as pbd_bp
app.register_blueprint(pbd_bp)
from web.web_payment_routes import bp as web_payment_bp
app.register_blueprint(web_payment_bp)

# Opt-in, read-only production paid-status API. Requires a separate, long
# dedicated private bearer token and explicit production feature flag.
# Never change payment approval, subscription or generation logic here.
from web.telegram_prod_paid_status_bridge import bp as read_only_paid_status_bp
app.register_blueprint(read_only_paid_status_bp)
from web.web_referral_routes import install as install_web_referral
install_web_referral(app)

from web.special_activities_web import bp as special_activities_bp
app.register_blueprint(special_activities_bp)

# Opt-in private review. Release materials stay outside source control.
from web.transisi_review_web import install as install_transisi_review
install_transisi_review(app)
from web.transisi_zip_sales import bp as transisi_zip_sales_bp
app.register_blueprint(transisi_zip_sales_bp)
from web.transisi_guest_checkout import bp as transisi_guest_bp
app.register_blueprint(transisi_guest_bp)
from web.admin_usage_web import bp as admin_usage_bp
app.register_blueprint(admin_usage_bp)
from web.admin_users_web import bp as admin_users_bp
app.register_blueprint(admin_users_bp)
from web.admin_rpt_review_export import bp as admin_rpt_review_bp
app.register_blueprint(admin_rpt_review_bp)
# Draft BM Year 2: closed by default, explicit verified admin access only.
from web.bm_kssr_y2_admin_review_20261204 import create_blueprint as create_bm_y2_review
app.register_blueprint(create_bm_y2_review())
from web.matematik_sjkt_t2_review_web import bp as matematik_sjkt_t2_review_bp
app.register_blueprint(matematik_sjkt_t2_review_bp)
from web.web_feedback_routes import bp as web_feedback_bp
app.register_blueprint(web_feedback_bp)
from web.web_admin_chat_routes import bp as web_admin_chat_bp
app.register_blueprint(web_admin_chat_bp)
from web_v1_email_auth_routes import bp as web_email_auth_bp
app.register_blueprint(web_email_auth_bp)
from web_v1_email_auth_ui import install as install_email_auth_ui
install_email_auth_ui(app)

# Disabled by default; separate owner-only Telegram backup proof test.
from web_v1_backup_owner_routes import bp as backup_owner_bp
app.register_blueprint(backup_owner_bp)

# Separate owner-only Rakan Telegram pilot, disabled unless explicitly configured.
from web_v1_rakan_telegram_pilot import bp as rakan_owner_telegram_pilot_bp
app.register_blueprint(rakan_owner_telegram_pilot_bp)

# Separate opt-in owner-only status on the existing main Web shell.
from web_v1_backup_main_owner import install as install_backup_main_owner
install_backup_main_owner(app)

# Isolated KP2027 Year-1 Mathematics pilot; disabled by default and server-verified.
from web.kp2027_math_canary_web import create_blueprint as create_kp2027_math_pilot
app.register_blueprint(create_kp2027_math_pilot())

# Science 5P teaching route only. QA candidate URLs are never registered here.
# Both explicit per-PdP approval and the environment flag are required.
from web.science_5p_candidate_web import create_blueprint as create_science_5p
app.register_blueprint(create_science_5p(published=True))

# Exact, source-locked Mathematics SK Year 4 5P batch only.
from web.math_sk_5p_candidate_web import create_blueprint as create_math_sk_5p
app.register_blueprint(create_math_sk_5p(published=True))

# KP2027 Alam dan Manusia, verified source, private login/quota route; OFF by default.
from web.kp2027_alam_private_web import create_blueprint as create_kp2027_alam_private
app.register_blueprint(create_kp2027_alam_private())

# KP2027 BM SK Tahun 1: 353 RPH following published RPT A/B; authenticated downloads.
from web.kp2027_bm_rph_web import create_blueprint as create_kp2027_bm_rph
app.register_blueprint(create_kp2027_bm_rph())

# English SK KP2027: four reviewed candidates; default closed.
from web.kp2027_english_y1_rph_web import create_blueprint as create_kp2027_english_rph, check_production as check_kp2027_english_rph
app.register_blueprint(create_kp2027_english_rph())
app.register_blueprint(create_kp2027_english_rph(v2=True))
app.register_blueprint(create_kp2027_english_rph(sjk=True))
import threading as _english_rph_threading
# Converter probes are scheduled by the serial coordinator below.

from web.kp2027_moral_y1_rph_web import create_blueprint as create_kp2027_moral_rph, check_production as check_kp2027_moral_rph
app.register_blueprint(create_kp2027_moral_rph())
app.register_blueprint(create_kp2027_moral_rph(sjkc=True))
app.register_blueprint(create_kp2027_moral_rph(pj_sjkc=True))
app.register_blueprint(create_kp2027_moral_rph(math_sjkc=True))
app.register_blueprint(create_kp2027_moral_rph(alam_sjkc=True))
app.register_blueprint(create_kp2027_moral_rph(bm_sjkc=True))
from web.kp2027_arabic_y1_rph_web import create_blueprint as create_kp2027_arabic_rph, check_production as check_kp2027_arabic_rph
app.register_blueprint(create_kp2027_arabic_rph())
from web.kp2027_pi_y1_rph_web import create_blueprint as create_kp2027_pi_rph, check_production as check_kp2027_pi_rph
app.register_blueprint(create_kp2027_pi_rph())
from web.ppki_kp2027_pi_t1_release import create_blueprint as create_ppki_kp2027_pi_t1
app.register_blueprint(create_ppki_kp2027_pi_t1())
from web.ppki_kp2027_adm_t1_release import create_blueprint as create_ppki_kp2027_adm_t1
app.register_blueprint(create_ppki_kp2027_adm_t1())
from web.ppki_kp2027_reference_v1 import create_blueprint as create_ppki_kp2027_reference_v1
app.register_blueprint(create_ppki_kp2027_reference_v1())
from web.ppki_math_t4_release import create_blueprint as create_ppki_math_t4
app.register_blueprint(create_ppki_math_t4())
from web.ppki_pi_t3_release import create_blueprint as create_ppki_pi_t3
app.register_blueprint(create_ppki_pi_t3())
from web.ppki_pi_t4_release import create_blueprint as create_ppki_pi_t4
app.register_blueprint(create_ppki_pi_t4())
# Converter probes are scheduled by the serial coordinator below.

# KP2027 PJ Tahun 1: 127 validated source RPH Word/PDF; privately secured.
from web.kp2027_pj_private_web import create_blueprint as create_kp2027_pj_private
app.register_blueprint(create_kp2027_pj_private())
from web.kp2027_tamil_sk_http import create_blueprint as create_kp2027_tamil_sk_private
app.register_blueprint(create_kp2027_tamil_sk_private())
from web.kp2027_iban_sk_http import create_blueprint as create_kp2027_iban_sk_private
app.register_blueprint(create_kp2027_iban_sk_private())
from web.kp2027_bc_sjkc_http import create_blueprint as create_kp2027_bc_sjkc_private
app.register_blueprint(create_kp2027_bc_sjkc_private())





def _web_config_status():
    auth_configured = _config() is not None
    url = os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL", "").strip()
    token = os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN", "")
    source_configured = url.startswith("https://") and len(token) >= 32
    return auth_configured, source_configured


@app.get("/assets/cikgulaju-logo.svg")
def web_brand_logo():
    """Logo supplied by CikguLaju owner with transparent image background."""
    from pathlib import Path
    from flask import send_file
    path = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "cikgulaju-logo.svg"
    return send_file(path, mimetype="image/svg+xml", conditional=True, max_age=86400)


@app.get("/assets/pbd.js")
@app.get("/assets/pbd.css")
@app.get("/assets/Templat_Rekod_PBD_CikguLaju.xlsx")
def pbd_asset():
    from pathlib import Path
    from flask import request, send_file
    name = request.path.rsplit("/", 1)[-1]
    file = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / name
    return send_file(file, conditional=True, max_age=1800,
                     as_attachment=name.endswith(".xlsx"))


@app.get("/assets/rph-today.js")
def daily_rph_script():
    """Read-only timetable UI; RPH generation remains the existing native flow."""
    from pathlib import Path
    from flask import send_file
    file = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "rph-today.js"
    return send_file(file, mimetype="application/javascript", max_age=1800, conditional=True)


@app.get("/assets/special-activities.js")
def special_activities_script():
    """Static activity selector; downloads remain private and quota-gated."""
    from pathlib import Path
    from flask import send_file
    path = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "special-activities.js"
    return send_file(path, mimetype="application/javascript", max_age=1800, conditional=True)


@app.get("/assets/pdf-lib.min.js")
def self_hosted_pdf_lib():
    """Pinned PDF-lib is copied from a reviewed package into this release.
    All teacher profile details stay within the browser and same-origin APIs.
    """
    from pathlib import Path
    from flask import send_file
    path=Path(__file__).resolve().parents[1]/"web_v1_static_preview"/"pdf-lib.min.js"
    return send_file(path,mimetype="application/javascript",max_age=86400,conditional=True)


@app.get("/assets/pdp-pdf-copy.js")
def pdp_pdf_copy_script():
    from pathlib import Path
    from flask import send_file
    path = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "pdp-pdf-copy.js"
    return send_file(path, mimetype="application/javascript", max_age=1800, conditional=True)


@app.get("/assets/rpt-original-cover-layout.json")
def original_rpt_cover_layout():
    """Fixed public PDF cover coordinates and hashes only; no teacher data."""
    from pathlib import Path
    from flask import send_file
    path=(Path(__file__).resolve().parents[1]/"rpt_2027"/
          "web_2027_pdfs"/"original_cover_layout_verified.json")
    response=send_file(path,mimetype="application/json",max_age=0,conditional=False)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    return response


@app.get("/assets/rpt-personalize.js")
def personalized_rpt_script():
    """Browser-side private PDF cover without modifying curriculum bytes."""
    from pathlib import Path
    from flask import send_file
    path=Path(__file__).resolve().parents[1]/"web_v1_static_preview"/"rpt-personalize.js"
    return send_file(path,mimetype="application/javascript",max_age=1800,conditional=True)


@app.get("/assets/teacher-profile.js")
def teacher_profile_script():
    """Static browser editor. Personal data remains behind authenticated routes."""
    from pathlib import Path
    from flask import send_file
    file = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "teacher-profile.js"
    return send_file(file, mimetype="application/javascript", max_age=1800, conditional=True)


@app.get("/assets/web-payment.js")
def web_payment_script():
    """Same-origin payment UI; no credentials or payment state in static JS."""
    from pathlib import Path
    from flask import send_file
    file = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "web-payment.js"
    return send_file(file, mimetype="application/javascript", max_age=1800,
                     conditional=True)


@app.get("/assets/web-admin-chat.js")
def web_admin_chat_script():
    from pathlib import Path
    from flask import send_file
    path = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "web-admin-chat.js"
    return send_file(path, mimetype="application/javascript")

@app.get("/assets/web-feedback.js")
def web_feedback_script():
    """Serve only static UI; private comments require cookie-auth endpoints."""
    from pathlib import Path
    from flask import send_file
    source = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "web-feedback.js"
    response = send_file(source, mimetype="application/javascript")
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@app.get("/assets/admin-usage.js")
def admin_usage_script():
    """Static UI only. All admin data require verified server-side access."""
    from pathlib import Path
    from flask import send_file
    path = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "admin-usage.js"
    return send_file(path, mimetype="application/javascript", max_age=1800, conditional=True)


@app.get("/assets/web-referral.js")
def web_referral_script():
    """Private referral sharing UI, authenticated API only."""
    from pathlib import Path
    from flask import send_file
    path = Path(__file__).resolve().parents[1] / "web_v1_static_preview" / "web-referral.js"
    return send_file(path, mimetype="application/javascript", max_age=1800, conditional=True)


@app.get("/healthz")
def web_liveness():
    """Liveness only: never confuse a booted worker with an approved product."""
    return jsonify({"service": "cikgulaju-web", "live": True})


@app.get("/readyz")
def web_readiness():
    """Readiness requires configured account backend and actual Telegram catalog."""
    auth, source = _web_config_status()
    live_source = False
    if auth and source:
        try:
            from web.authoritative_http_source import AuthoritativeHttpCurriculumSource
            rows = AuthoritativeHttpCurriculumSource(
                os.environ["CIKGULAJU_AUTHORITATIVE_API_URL"],
                os.environ["CIKGULAJU_AUTHORITATIVE_API_TOKEN"]).list_subjects(2)
            live_source = bool(rows)
        except Exception:
            live_source = False
    ready = auth and source and live_source
    return jsonify({
        "service": "cikgulaju-web",
        "account_lookup_configured": auth,
        "authoritative_curriculum_configured": source,
        "authoritative_curriculum_reachable": live_source,
        "ready": ready,
        "all_subject_rph_final_verified": False,
        "note": "Akses RPH hanya bagi rekod yang mempunyai sumber dokumen disahkan.",
    }), 200 if ready else 503


@app.after_request
def web_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def _production_deployment_status():
    """Separate a deployed production Web from fully launched content coverage."""
    auth, catalog = _web_config_status()
    return jsonify({
        "environment": "production-web",
        "hosting": "render",
        "telegram_production_separate": True,
        "account_lookup_configured": auth,
        "authoritative_catalog_configured": catalog,
        "rph_source_preview_enabled": auth and catalog,
        "all_subject_rph_final_verified": False,
        "public_launch_ready": False,
    })


def _production_health():
    """Liveness is not proof of payments, RPH quality, or login readiness."""
    auth, catalog = _web_config_status()
    return jsonify({
        "status": "web-service-running",
        "account_lookup_configured": auth,
        "authoritative_catalog_configured": catalog,
        "all_subject_rph_final_verified": False,
    })


# Reuse the independently tested Web routes while fixing legacy preview
# metadata in this production-only launcher. Do not mutate Telegram handlers.
app.view_functions["deployment_status"] = _production_deployment_status
app.view_functions["health"] = _production_health


@app.get("/api/auth/telegram/bot-identity")
def telegram_login_bot_identity():
    """Check bot token <-> public widget username without disclosing credentials.

    The legacy Telegram widget is bound to the username of the token's bot.
    A BotFather domain set on any other bot will not authorize this Web.
    """
    from urllib.request import Request, urlopen
    import json

    configured = os.environ.get("CIKGULAJU_WEB_BOT_USERNAME", "").strip().lstrip("@")
    token = os.environ.get("CIKGULAJU_WEB_BOT_TOKEN", "").strip()
    expected_domain = "cikgulaju-web.onrender.com"
    safe_configured = configured if configured and configured.replace("_", "").isalnum() else ""
    result = {
        "expected_domain": expected_domain,
        "configured_widget_bot": safe_configured,
        "telegram_bot_identity_checked": False,
        "username_matches_token": False,
        "telegram_token_bot_username": "",
        "note": "Configure this exact bot in BotFather > Login Widget / allowed URLs.",
    }
    if not safe_configured or not token or ":" not in token:
        return jsonify(result), 503

    try:
        request = Request(
            "https://api.telegram.org/bot" + token + "/getMe",
            headers={"Accept": "application/json"},
            method="GET",
        )
        with urlopen(request, timeout=6) as response:
            raw = response.read(4097)
        if len(raw) > 4096:
            return jsonify(result), 503
        answer = json.loads(raw)
        identity = answer.get("result") if answer.get("ok") is True else None
        name = identity.get("username", "") if isinstance(identity, dict) else ""
        if not isinstance(name, str) or not name or not name.replace("_", "").isalnum():
            return jsonify(result), 503
        result["telegram_token_bot_username"] = name
        result["telegram_bot_identity_checked"] = True
        result["username_matches_token"] = name.casefold() == safe_configured.casefold()
        result["note"] = (
            "Bot identity matches. Check this exact bot's BotFather allowed domain."
            if result["username_matches_token"] else
            "Widget username and token belong to different Telegram bots."
        )
    except Exception:
        # No exception logging: urllib errors can contain the bot token in URL.
        return jsonify(result), 503

    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response, 200 if result["username_matches_token"] else 409


# Explicitly opt-in one-shot Science Web→Telegram real network diagnostic.
# No browser route or user account; disabled by default. Does not change
# quota, entitlement, subscription, or expose RPH source/secret to the UI.
# DRAF/HOLD authoring bank remains isolated from the verified DB runtime.
try:
    from tools.web_sains_native_telegram_e2e_smoke_20261108 import (
        log_when_enabled as _sains_web_download_network_test,
    )
    WEB_SAINS_NATIVE_SMOKE_RESULT = _sains_web_download_network_test()
except Exception as _sains_web_network_smoke_exc:
    WEB_SAINS_NATIVE_SMOKE_RESULT = None
    print("CIKGULAJU_SAINS_WEB_REAL_DOWNLOAD_SMOKE_UNAVAILABLE",
          type(_sains_web_network_smoke_exc).__name__,flush=True)


# PRIVATE RPT Word: deliberately OFF by default; requires TWO explicit Render
# env flags. No public route, teacher action, credit debit or billing change.
# Operational migration is allowed to fail without taking the Web offline.
try:
    from tools.stage_private_rpt_word_once import stage_only_when_approved
    PRIVATE_RPT_WORD_MIGRATION_DONE = stage_only_when_approved()
except Exception as _private_word_stage_error:
    PRIVATE_RPT_WORD_MIGRATION_DONE = False
    # Never log HTTP request details, credentials or Storage paths.
    print("CIKGULAJU_BM_KSSR_PRIVATE_WORD_STAGE_FAILED",
          type(_private_word_stage_error).__name__, flush=True)

# Verify the Year 3 private archive outside the Web boot path.
from threading import Thread
from web.math_sk_archive import check_production as check_math_year3_archive
Thread(target=check_math_year3_archive, name="math-year3-master", daemon=True).start()

# Exact private Maths upper-primary masters; activation is per approved year.
from web.math_sk_upper_archive import check_production as check_math_upper_archive
Thread(target=check_math_upper_archive, name="math-upper-master", daemon=True).start()

# Verify the private 5P archive without activating it or charging any quota.
from web.math_sk_y23_5p_archive import check_production as check_math_y23_5p
Thread(target=check_math_y23_5p, name="math-y23-5p-archive", daemon=True).start()
from web.math_sk_y23_5p_archive import check_pilot_conversion as check_math_y2_5p_conversion
# Converter probes are scheduled by the serial coordinator below.


# Only synthetic converter preflights are serialized; live customer request
# handling and private archive verification are unchanged. Full document QA is
# still required for release. Routine deploy smoke checks are bounded, not
# evidence of full production verification. Explicit full mode is opt-in.
from functools import partial as _preflight_partial
from web.production_converter_preflight import run_serial_preflights
_kp2027_full_preflight = os.environ.get("CIKGULAJU_KP2027_FULL_PREFLIGHT") == "1"
_converter_probes = [("pi", _preflight_partial(check_kp2027_pi_rph, full=_kp2027_full_preflight)),
                     ("arabic", _preflight_partial(check_kp2027_arabic_rph, full=_kp2027_full_preflight)),
                     ("moral", _preflight_partial(check_kp2027_moral_rph, full=_kp2027_full_preflight)),
                     ("english", _preflight_partial(check_kp2027_english_rph, full=_kp2027_full_preflight)),
                     ("math", check_math_y2_5p_conversion)]
if os.environ.get("CIKGULAJU_WORD_MASTER_REMOTE_PROBE") == "1":
    _converter_probes.append(("rpt", _rpt_synthetic_probe))
if os.environ.get("CIKGULAJU_BM_Y2_RUNTIME_PROBE") == "1":
    def _bm_y2_runtime_probe():
        # Draft-only real runtime smoke. Synthetic/blank teacher fields,
        # no account lookup, no quota, no storage writes.
        try:
            from tools.bm_kssr_y2_premium_print_candidate_20261204 import render_numbers, draft_word
            from web.rpt_word_master_remote import warmup, convert
            import fitz
            if render_numbers()!=list(range(1,165)):
                raise ValueError("Coverage")
            word=draft_word(28)
            if not word.startswith(b"PK"):raise ValueError("Word")
            _rpt_logging.getLogger("gunicorn.error").info("BM_Y2_PREMIUM_RUNTIME_WORD_OK count=164 sample=28")
            warmup(timeout=90)
            pdf=convert(word,1,timeout=90)
            with fitz.open(stream=pdf,filetype="pdf") as doc:
                if len(doc)!=1 or "Rakanku Tanggungjawabku" not in doc[0].get_text():
                    raise ValueError("PDF")
            _rpt_logging.getLogger("gunicorn.error").info("BM_Y2_PREMIUM_RUNTIME_PDF_OK sample=28")
        except Exception as exc:
            _rpt_logging.getLogger("gunicorn.error").warning("BM_Y2_PREMIUM_RUNTIME_FAILED %s",type(exc).__name__)
    _converter_probes.insert(0,("bm-y2-premium-draft",_bm_y2_runtime_probe))

if os.environ.get("CIKGULAJU_KP2027_ENGLISH_Y1_V2_RPT_PROBE") == "1":
    from web.kp2027_english_y1_v2_rpt import check_production as _english_v2_rpt_probe
    _converter_probes.insert(0, ("english-v2-rpt-real-qa", _english_v2_rpt_probe))
if os.environ.get("CIKGULAJU_KP2027_ENGLISH_SJK_Y1_QA_PROBE") == "1":
    from web.kp2027_english_sjk_y1_compact import check_production as _english_sjk_probe
    _converter_probes.insert(0, ("english-sjk-real-qa", _english_sjk_probe))
if os.environ.get("CIKGULAJU_KP2027_BM_SJKC_Y1_KEY"):
    from web.kp2027_bm_sjkc_y1 import check_production as _bm_sjkc_probe
    _converter_probes.insert(0, ("bm-sjkc-real-qa", _bm_sjkc_probe))
if os.environ.get("CIKGULAJU_KP2027_MATH_SJKC_Y1_QA_PROBE") == "1":
    from web.kp2027_math_sjkc_y1 import check_production as _math_sjkc_probe
    _converter_probes.insert(0, ("math-sjkc-real-qa", _math_sjkc_probe))
if os.environ.get("CIKGULAJU_KP2027_ALAM_SJKC_Y1_QA_PROBE") == "1":
    from web.kp2027_alam_sjkc_y1 import check_production as _alam_sjkc_probe
    _converter_probes.insert(0, ("alam-sjkc-real-qa", _alam_sjkc_probe))
if os.environ.get("CIKGULAJU_KP2027_MORAL_SJKC_Y1_QA_PROBE") == "1":
    from web.kp2027_moral_sjkc_y1 import check_production as _moral_sjkc_probe
    _converter_probes.insert(0, ("moral-sjkc-real-qa", _moral_sjkc_probe))
if os.environ.get("CIKGULAJU_KP2027_PJ_SJKC_Y1_QA_PROBE") == "1":
    from web.kp2027_pj_sjkc_y1 import check_production as _pj_sjkc_probe
    _converter_probes.insert(0, ("pj-sjkc-real-qa", _pj_sjkc_probe))
# A release probe shares the same converter as the other startup checks.
# Run it first when explicitly requested; retain mutually exclusive admin modes.
_upper_pilot_requested = bool(os.environ.get("CIKGULAJU_UPPER_5P_PILOT_RELEASE_SHA"))
if (_upper_pilot_requested
        and not (os.environ.get("CIKGULAJU_UNIVERSAL_MATH_STAGE") == "1"
                 and os.environ.get("CIKGULAJU_UNIVERSAL_MATH_STAGE_APPROVED") == "YES")
        and not (os.environ.get("CIKGULAJU_UNIVERSAL_MATH_RELEASE_APPROVED") == "YES"
                 and os.environ.get("CIKGULAJU_UNIVERSAL_MATH_RELEASES"))):
    from tools.release_upper_math_5p_pilot import release_only_when_approved as _upper_5p_release
    _converter_probes.insert(0, ("upper-5p-pilot-release", _upper_5p_release))
Thread(target=run_serial_preflights, args=(_converter_probes,),
       name="serial-converter-preflights", daemon=True).start()

# Opt-in bounded read-only BM catalogue audit. No teacher session or quota.
if os.environ.get("CIKGULAJU_BM_KSSR_AUDIT_YEAR", "") in {"2","3","4","5","6"}:
    from tools.audit_bm_kssr_live_catalogue_20261204 import run_if_requested as _bm_catalogue_audit
    Thread(target=_bm_catalogue_audit, name="bm-kssr-readonly-inventory", daemon=True).start()


# Explicit one-time universal Mathematics private staging. OFF by default.
# No catalog activation and no user download changes. Run once per worker only
# when operator flags are present; immutable object verification makes retries safe.
if (os.environ.get("CIKGULAJU_UNIVERSAL_MATH_STAGE") == "1"
        and os.environ.get("CIKGULAJU_UNIVERSAL_MATH_STAGE_APPROVED") == "YES"):
    from tools.stage_universal_math_once import stage_only_when_approved
    Thread(target=stage_only_when_approved, name="universal-math-private-stage", daemon=True).start()

# Separate opt-in catalog release, mutually exclusive with staging.
# No customer route or quota is invoked by this administrative job.
elif (os.environ.get("CIKGULAJU_UNIVERSAL_MATH_RELEASE_APPROVED") == "YES"
      and os.environ.get("CIKGULAJU_UNIVERSAL_MATH_RELEASES")):
    from tools.release_universal_math_year import release_only_when_approved
    def _universal_release():
        try:
            release_only_when_approved()
        except Exception as exc:
            print("UNIVERSAL_MATH_RELEASE_UNAVAILABLE", type(exc).__name__, flush=True)
    Thread(target=_universal_release, name="universal-math-release", daemon=True).start()

# Upper primary 5P import only; independent, explicit, bounded plan.
elif (not _upper_pilot_requested
      and os.environ.get("CIKGULAJU_UPPER_5P_STAGE_APPROVED") == "YES"
      and os.environ.get("CIKGULAJU_UPPER_5P_STAGE_PLAN")):
    from tools.stage_upper_math_5p_drive import stage_only_when_approved as _upper_5p_stage
    def _upper_5p_import():
        try:
            _upper_5p_stage()
        except Exception as exc:
            print("UPPER_5P_STAGE_UNAVAILABLE", type(exc).__name__, flush=True)
    Thread(target=_upper_5p_import, name="upper-math-5p-private-stage", daemon=True).start()



# Read-only checks of the two new partial-year cohorts. No teacher data or quotas.
def _reviewed_ppki_smoke():
    from time import sleep
    from web import ppki_reviewed_release as reviewed
    from web.rpt_ppki_reviewed_banks import REVIEWED_RPT_BANKS
    from zipfile import ZipFile
    from io import BytesIO

    from web.ppki_release_env import BUNDLE, _bundle
    bundle_raw = os.environ.get(BUNDLE, "")
    print(f"PPKI_REVIEW_SMOKE_START bundle_present={bool(bundle_raw)} "
          f"bundle_entries={len(_bundle(bundle_raw))}", flush=True)

    # Gunicorn boots a worker while this module initializes. Do not launch
    # the document subprocesses before that initial fork is complete.
    sleep(15)
    print("PPKI_REVIEW_SMOKE_PROBES", flush=True)

    # Verify exact RPT and shared BBM byte sources without logging in or charging anyone.
    for code, bank in REVIEWED_RPT_BANKS.items():
        for year in bank.rows:
            if not bank.enabled(year):
                continue
            try:
                print(f"PPKI_RPT_BANK_CHECK {code}/{year}", flush=True)
                content, _, _, _ = bank.document(year, "docx")
                with ZipFile(BytesIO(content)) as doc:
                    if "word/document.xml" not in doc.namelist():
                        raise ValueError("Invalid RPT Word")
                content, _, _, _ = bank.document(year, "pdf")
                if not content.startswith(b"%PDF-"):
                    raise ValueError("Invalid RPT PDF")
                bbm_token = "017" if code == "kemahiran_hidup_asas_ppki" and year == 4 else "001"
                if bank.bbm_available(year, bbm_token):
                    for fmt, magic in (("docx", b"PK"), ("pdf", b"%PDF-")):
                        if not bank.bbm_document(year, fmt, bbm_token)[0].startswith(magic):
                            raise ValueError("Invalid BBM")
                print(f"PPKI_RPT_BANK_OK {code}/{year}", flush=True)
            except Exception as exc:
                print(f"PPKI_RPT_BANK_FAILED {code}/{year} {type(exc).__name__}", flush=True)

    # Let the existing converter preflights finish before joining their queue.
    # A routine deploy checks all Word samples, but at most one PDF so the
    # reviewed-bank audit does not occupy the shared teacher converter for minutes.
    # A full PDF release audit remains explicitly opt-in.
    sleep(65)
    full_pdf_audit = os.environ.get("CIKGULAJU_PPKI_REVIEW_FULL_PDF_PREFLIGHT") == "1"
    pdf_slots = None if full_pdf_audit else 1
    print(f"PPKI_REVIEW_PDF_MODE {'full' if full_pdf_audit else 'sample'}", flush=True)
    for code, year, unit, lesson, marker in (
        ('BAHASA_MELAYU_PPKI', 2, '17', '086', 'PPKI_BM_Y2_SP324'),
        ('BAHASA_INGGERIS_PPKI', 2, '3', '010', 'PPKI_EN_Y2_SP322'),
        ('PENDIDIKAN_MORAL_PPKI', 4, '1', '001', 'PPKI_MORAL_Y4'),
        ('PENDIDIKAN_SAINS_SOSIAL_ALAM_SEKITAR_PPKI', 5, '1', '001', 'PPKI_PSSAS_Y5'),
        ('PENDIDIKAN_SAINS_SOSIAL_ALAM_SEKITAR_PPKI', 6, '1', '001', 'PPKI_PSSAS_Y6'),
        ('PENDIDIKAN_MUZIK_PPKI', 5, '1', '001', 'PPKI_MUZ_Y5'),
        ('PENDIDIKAN_MUZIK_PPKI', 6, '1', '001', 'PPKI_MUZ_Y6'),
        ('PENDIDIKAN_SENI_VISUAL_PPKI', 5, '1', '001', 'PPKI_PSV_Y5'),
        ('PENDIDIKAN_SENI_VISUAL_PPKI', 6, '1', '001', 'PPKI_PSV_Y6'),
        ('PENDIDIKAN_SENI_KREATIF_PPKI', 3, '1', '001', 'PPKI_PSK_Y3'),
        ('KEMAHIRAN_HIDUP_ASAS_PPKI', 5, '1', '001', 'PPKI_KHA_Y5'),
        ('KEMAHIRAN_HIDUP_ASAS_PPKI', 6, '1', '001', 'PPKI_KHA_Y6'),
        ('PENDIDIKAN_MORAL_PPKI', 5, '1', '001', 'PPKI_MORAL_Y5'),
        ('BAHASA_INGGERIS_PPKI', 3, '1', '001', 'PPKI_EN_Y3'),
        ('BAHASA_INGGERIS_PPKI', 4, '1', '001', 'PPKI_EN_Y4'),
        ('BAHASA_INGGERIS_PPKI', 5, '1', '001', 'PPKI_EN_Y5'),
        ('BAHASA_INGGERIS_PPKI', 6, '1', '001', 'PPKI_EN_Y6'),
        ('BAHASA_MELAYU_PPKI', 4, '1', '001', 'PPKI_BM_Y4'),
        ('BAHASA_MELAYU_PPKI', 4, '21', '096', 'PPKI_BM_Y4_LAST'),
        ('BAHASA_MELAYU_PPKI', 5, '1', '001', 'PPKI_BM_Y5'),
        ('BAHASA_MELAYU_PPKI', 6, '1', '001', 'PPKI_BM_Y6'),
        ('BAHASA_MELAYU_PPKI', 6, '18', '141', 'PPKI_BM_Y6_LAST'),
        ('KEMAHIRAN_HIDUP_ASAS_PPKI', 4, '3', '017', 'PPKI_KHA_Y4'),
        ('KEMAHIRAN_HIDUP_ASAS_PPKI', 4, '1', '036', 'PPKI_KHA_Y4_SESI_BERSYARAT'),
        ('PENDIDIKAN_MUZIK_PPKI', 4, '1', '001', 'PPKI_MUZ_Y4'),
        ('PENDIDIKAN_JASMANI_PPKI', 3, '1', '001', 'PPKI_PJ_Y3'),
        ('MATEMATIK_PPKI', 3, '1', '001', 'PPKI_MATH_Y3'),
        ('PENDIDIKAN_ISLAM_PPKI', 2, '1', '001', 'PPKI_PI_Y2'),
        ('PENDIDIKAN_MORAL_PPKI', 3, '1', '001', 'PPKI_MORAL_Y3'),
        ('PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI', 5, '1', '001', 'PPKI_PTMK_Y5'),
        ('PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI', 6, '1', '001', 'PPKI_PTMK_Y6'),
        ('BAHASA_MELAYU_PPKI', 3, '15', '078', 'PPKI_BM_Y3_U15'),
        ('BAHASA_MELAYU_PPKI', 3, '16', '083', 'PPKI_BM_Y3_U16'),
        ('BAHASA_MELAYU_PPKI', 3, '16', '087', 'PPKI_BM_Y3_BUKU_087'),
        ('BAHASA_MELAYU_PPKI', 3, '17', '092', 'PPKI_BM_Y3_BUKU_092'),
        ('BAHASA_MELAYU_PPKI', 3, '17', '088', 'PPKI_BM_Y3_U17'),
        ('BAHASA_MELAYU_PPKI', 3, '18', '093', 'PPKI_BM_Y3_U18'),
        ('PENDIDIKAN_JASMANI_PPKI', 2, '1', '001', 'PPKI_PJ_Y2'),
        ('PENDIDIKAN_SENI_KREATIF_PPKI', 2, '1', '001', 'PPKI_PSK_Y2'),
        ('PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI', 4, '1', '001', 'PPKI_PTMK_Y4'),
        (reviewed.MALAY_SUBJECT, 3, "14", "073", "PPKI_BM_Y3_U14"),
        (reviewed.MALAY_SUBJECT, 3, "13", "068", "PPKI_BM_Y3_U13"),
        (reviewed.MALAY_SUBJECT, 3, "11", "057", "PPKI_BM_Y3_U11"),
        (reviewed.MALAY_SUBJECT, 3, "12", "063", "PPKI_BM_Y3_U12"),
        (reviewed.MALAY_SUBJECT, 3, "10", "052", "PPKI_BM_Y3_U10"),
        (reviewed.MALAY_SUBJECT, 3, "8", "041", "PPKI_BM_Y3_U08"),
        (reviewed.MALAY_SUBJECT, 3, "9", "048", "PPKI_BM_Y3_U09"),
        (reviewed.MALAY_SUBJECT, 3, "7", "037", "PPKI_BM_Y3_U07"),
        (reviewed.MORAL_SUBJECT, 2, "13", "037", "PPKI_MORAL_Y2_U13_14"),
        (reviewed.MORAL_SUBJECT, 2, "11", "031", "PPKI_MORAL_Y2_U11_12"),
        (reviewed.MORAL_SUBJECT, 2, "7", "019", "PPKI_MORAL_Y2_EXT"),
        (reviewed.MALAY_SUBJECT, 3, "5", "022", "PPKI_BM_Y3_EXT"),
        (reviewed.MORAL_SUBJECT, 2, "1", "001", "PPKI_MORAL_Y2_RPH"),
        (reviewed.MALAY_SUBJECT, 3, "1", "001", "PPKI_BM_Y3_RPH"),
    ):
        selection = {"year": year, "subject": code, "unit": unit, "lesson": lesson,
                     "teacher": {"class": "Semakan", "date": "2027-01-12",
                                 "time": "08:00 - 09:00", "students": "12"}}
        if not reviewed.enabled(selection):
            continue
        try:
            # BM and English Year 2 predate the local-cohort catalogue.
            # Verify the same lesson and the revised learning standard in its Word output.
            revision_sp = {"PPKI_BM_Y2_SP324": "3.2.4", "PPKI_EN_Y2_SP322": "3.2.2"}.get(marker)
            if revision_sp is None:
                units = reviewed.local_catalog(year, code)
                if not any(row["value"] == unit and any(x["value"] == lesson for x in row["lessons"]) for row in units):
                    raise ValueError("Reviewed lesson missing from PPKI options")
            word = reviewed.document(selection, "word")
            from web.rph_subject_palette import enabled as palette_enabled, subject_color
            palette_color = subject_color(code) if palette_enabled() and marker in {
                "PPKI_BM_Y3_BUKU_087", "PPKI_BM_Y3_BUKU_092",
                "PPKI_BM_Y4", "PPKI_BM_Y4_LAST", "PPKI_BM_Y5", "PPKI_BM_Y6", "PPKI_BM_Y6_LAST", "PPKI_EN_Y6", "PPKI_PSSAS_Y5",
                "PPKI_PSV_Y5", "PPKI_MORAL_Y5", "PPKI_PJ_Y3", "PPKI_KHA_Y4",
            } else None
            if palette_color:
                from lxml import etree
                with ZipFile(BytesIO(word.getvalue())) as source:
                    xml = etree.fromstring(source.read("word/document.xml"))
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                fills = xml.xpath("//w:tcPr/w:shd/@w:fill", namespaces=ns)
                if palette_color not in {val.upper() for val in fills}:
                    raise ValueError("Unexpected reviewed RPH Word fill")
            if revision_sp is not None:
                from docx import Document
                if revision_sp not in Document(word).tables[1].cell(1, 1).text:
                    raise ValueError("Wrong revised PPKI learning standard")
            print(marker + "_WORD_OK", flush=True)
            if reviewed.bm_bbm_title(year, code, unit, lesson):
                for fmt in ("word", "pdf"):
                    reviewed.bm_kesenian_bbm(year, code, unit, lesson, fmt)
                print(marker + "_BBM_OK", flush=True)
            if pdf_slots == 0:
                continue
            if pdf_slots is not None:
                pdf_slots -= 1
            for attempt in range(3 if full_pdf_audit else 1):
                try:
                    pdf = reviewed.document(selection, "pdf")
                    break
                except TimeoutError:
                    if not full_pdf_audit or attempt == 2:
                        raise
                    sleep(12)
            if palette_color:
                import fitz
                with fitz.open(stream=pdf.getvalue(), filetype="pdf") as pdf_doc:
                    if len(pdf_doc) != 1:
                        raise ValueError("Reviewed RPH PDF outside one page")
                    fills = {"".join(f"{round(255 * c):02X}" for c in shape["fill"])
                             for shape in pdf_doc[0].get_drawings()
                             if shape.get("fill") and len(shape["fill"]) == 3}
                if palette_color not in fills:
                    raise ValueError("Unexpected reviewed RPH PDF fill")
                print(marker + "_PALETTE_OK " + palette_color, flush=True)
            print(marker + "_PDF_OK", flush=True)
        except Exception as exc:
            print(marker + "_SMOKE_FAILED", type(exc).__name__, flush=True)


def _trace_reviewed_ppki_smoke():
    try:
        _reviewed_ppki_smoke()
        print("PPKI_REVIEW_SMOKE_DONE", flush=True)
    except Exception as exc:
        # Log the exception class only, never environment or document data.
        print(f"PPKI_REVIEW_SMOKE_ABORT {type(exc).__name__}", flush=True)


Thread(target=_trace_reviewed_ppki_smoke, name="reviewed-ppki-smoke", daemon=True).start()


# Read-only smoke for this exact RPT; does not open a teacher account or issue credits.
def _ppki_bm_rpt_smoke():
    from time import sleep
    from web import rpt_ppki_bm_y2 as rpt
    if not rpt.enabled():
        return
    sleep(12)
    try:
        import fitz
        from io import BytesIO
        from zipfile import ZipFile
        docx = rpt.document(2, "docx")[0]
        with ZipFile(BytesIO(docx)) as z:
            if z.testzip() or "word/document.xml" not in z.namelist():
                raise ValueError("RPT Word format")
        print("PPKI_BM_Y2_RPT_WORD_OK", flush=True)
        pdf = rpt.document(2, "pdf")[0]
        with fitz.open(stream=pdf, filetype="pdf") as z:
            if len(z) != 22 or "Perbezaan rujukan kod" not in z[-1].get_text():
                raise ValueError("RPT PDF page inventory")
        print("PPKI_BM_Y2_RPT_PDF_OK", flush=True)
    except Exception as exc:
        print("PPKI_BM_Y2_RPT_SMOKE_FAILED", type(exc).__name__, flush=True)


Thread(target=_ppki_bm_rpt_smoke, name="ppki-bm-rpt-smoke", daemon=True).start()

# Read-only smoke for this exact RPT; does not open a teacher account or issue credits.
def _ppki_en_rpt_smoke():
    from time import sleep
    from web import rpt_ppki_en_y2 as rpt
    if not rpt.enabled():
        return
    sleep(12)
    try:
        import fitz
        from io import BytesIO
        from zipfile import ZipFile
        docx = rpt.document(2, "docx")[0]
        with ZipFile(BytesIO(docx)) as z:
            if z.testzip() or "word/document.xml" not in z.namelist():
                raise ValueError("RPT Word format")
        print("PPKI_EN_Y2_RPT_WORD_OK", flush=True)
        pdf = rpt.document(2, "pdf")[0]
        with fitz.open(stream=pdf, filetype="pdf") as z:
            if len(z) != 14 or "Teaching References and Implementation" not in z[-1].get_text():
                raise ValueError("RPT PDF page inventory")
        print("PPKI_EN_Y2_RPT_PDF_OK", flush=True)
    except Exception as exc:
        print("PPKI_EN_Y2_RPT_SMOKE_FAILED", type(exc).__name__, flush=True)


Thread(target=_ppki_en_rpt_smoke, name="ppki-en-rpt-smoke", daemon=True).start()


def _ppki_math_rpt_smoke():
    from time import sleep
    from web import rpt_ppki_math_y2 as rpt
    if not rpt.enabled():
        return
    sleep(12)
    try:
        import fitz
        from io import BytesIO
        from zipfile import ZipFile
        docx = rpt.document(2, "docx")[0]
        with ZipFile(BytesIO(docx)) as z:
            if z.testzip() or "word/document.xml" not in z.namelist():
                raise ValueError("RPT Word format")
        print("PPKI_MATH_Y2_RPT_WORD_OK", flush=True)
        pdf = rpt.document(2, "pdf")[0]
        with fitz.open(stream=pdf, filetype="pdf") as z:
            if len(z) != 12 or "PdP 011 dan 012 belum dimasukkan" not in z[-1].get_text():
                raise ValueError("RPT PDF page inventory")
        print("PPKI_MATH_Y2_RPT_PDF_OK", flush=True)
    except Exception as exc:
        print("PPKI_MATH_Y2_RPT_SMOKE_FAILED", type(exc).__name__, flush=True)


Thread(target=_ppki_math_rpt_smoke, name="ppki-math-rpt-smoke", daemon=True).start()

