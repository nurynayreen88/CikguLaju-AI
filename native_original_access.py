"""Native membership on the actual CikguLaju dashboard (staging only).
No legacy session cookie, admin authority, payment or profile mutation.
All protected APIs fail closed except named, individually reviewed features.
"""
import os,re
from flask import g,request,jsonify,make_response
ROOT="/"
MAIN_ORIGIN="https://cikgulaju-web.onrender.com"
SESSION="__Host-cl-native-rakan-session"
CSRF="__Host-cl-native-rakan-csrf"
HEX=re.compile(r"[a-f0-9]{64}\Z")
UID=re.compile(r"[1-9][0-9]{0,18}\Z")
CATALOG_ENDPOINTS=frozenset({
 "options",
 "all_rpt_2027_pdf.catalog",
 "english_rpt_2027_pdf.inventory",
 "unified_rph_preview.availability",
})
# Only previously-reviewed private read/download endpoints; no billing, profile,
# completion token, admin, referral, e-RPH write, PBD, or bundle receipt endpoints.
MATERIAL_ENDPOINTS=frozenset({
 "unified_rph_preview.preview",
 "unified_rph_preview.word",
 "unified_rph_preview.pdf",
 "english_rpt_2027_pdf.download",
})
# Existing exercise and BBM source routes only. Separate default-off gate:
# source availability must be verified before these can be activated.
EXTRA_ENDPOINTS=frozenset({
 "unified_rph_preview.extra_materials",
 "unified_rph_preview.math_worksheet_pdf",
 "unified_rph_preview.worksheet_pdf",
 "unified_rph_preview.ppki_bbm",
})
def enabled(env):
    return env.get("CIKGULAJU_NATIVE_RAKAN_ENABLED")=="1" and env.get("CIKGULAJU_NATIVE_ORIGINAL_SHELL_ENABLED")=="1"
def materials_enabled(env):
    return enabled(env) and env.get("CIKGULAJU_NATIVE_ORIGINAL_MATERIALS_ENABLED")=="1"
def catalog_enabled(env):
    return enabled(env) and env.get("CIKGULAJU_NATIVE_ORIGINAL_CATALOG_ENABLED")=="1"
def extras_enabled(env):
    return materials_enabled(env) and catalog_enabled(env) and env.get("CIKGULAJU_NATIVE_ORIGINAL_EXTRAS_ENABLED")=="1"
def rpt_enabled(env):
    return materials_enabled(env) and catalog_enabled(env) and env.get("CIKGULAJU_NATIVE_ORIGINAL_RPT_ENABLED")=="1"
def kp2027_enabled(env):
    return materials_enabled(env) and catalog_enabled(env) and env.get("CIKGULAJU_NATIVE_ORIGINAL_KP2027_ENABLED")=="1"
def context_valid(context):
    return (isinstance(context,dict) and set(context)=={"subject","rakan_pembangun","scope"}
            and isinstance(context["subject"],str) and bool(UID.fullmatch(context["subject"]))
            and context["rakan_pembangun"] is True and context["scope"]=="native-read-only")
def json_private(body,status=200):
    r=make_response(jsonify(body),status)
    r.headers["Cache-Control"]="private, no-store"
    r.headers["X-Content-Type-Options"]="nosniff"
    r.vary.add("Cookie")
    return r

def rpt_enabled_for_request():
    return getattr(g,"cikgulaju_native_original_rpt_enabled",False) is True

def native_account_for_endpoint():
    """No account claims unless middleware authorized this exact route."""
    return getattr(g,"cikgulaju_native_original_account",None)

def render_original_shell(page):
    """Use the original rendered app HTML, not a separate miniature dashboard."""
    anchor='<section id="workspace" class="panel" hidden>'
    if page.count(anchor)!=1:
        raise ValueError("original dashboard anchor missing")
    banner=('<div class="notice" id="native-original-status" role="status" '
            'style="border:1px solid #d7e6dc;padding:12px;border-radius:12px;margin:12px">'
            '<strong>Rakan Pembangun disahkan melalui akses sandaran.</strong> '
            'Menu asal dipaparkan. Fungsi yang belum disambung akan memaklumkan statusnya; '
            'tiada pembayaran atau pendaftaran semula diperlukan. '
            '<a href="https://cikgulaju-rakan-zip-pilot.nurynayreen88-44f.workers.dev/transisi/rakan">Muat turun ZIP sedia ada</a>.</div>')
    return page.replace(anchor,anchor+banner,1)

def install(app,resolve_member,revoke,env=os.environ,*,session_cookie=SESSION,token_pattern=HEX,session_same_site="Lax",status_label="Rakan Pembangun",ignore_prefixes=()):
    @app.before_request
    def native_original_session():
        if not enabled(env):
            return None
        ticket=request.cookies.get(session_cookie,"")
        if not ticket:
            return None
        # Do not intercept the opt-in login handoff itself or assets;
        # all existing native session exchange endpoints still own their checks.
        if not request.path.startswith("/api/") or any(request.path==prefix or request.path.startswith(prefix+"/") for prefix in ignore_prefixes):
            return None
        if not token_pattern.fullmatch(ticket):
            return json_private({"error":"Sesi tidak sah","authenticated":False},401)
        try: context=resolve_member(ticket,env)
        except Exception:
            return json_private({"error":"Semakan sesi belum tersedia","authenticated":False},503)
        if not context_valid(context):
            return json_private({"error":"Sesi ahli tamat","authenticated":False},401)
        g.cikgulaju_native_rakan_response=True
        if request.path=="/api/auth/telegram/session" and request.method=="GET" and not request.args:
            return json_private({"authenticated":True,"status":status_label,"access":"Akses seumur hidup disahkan",
             "rph_access_mode":"paid" if materials_enabled(env) and catalog_enabled(env) else "unavailable",
             "rph_trial_remaining":None,"native_access":True,"native_catalog":catalog_enabled(env)})
        if request.path=="/api/auth/telegram/logout":
            if request.method!="POST" or request.headers.get("Origin")!=MAIN_ORIGIN or request.args:
                return json_private({"error":"Permintaan tidak sah"},403)
            try:
                if revoke(ticket,env) is not True:
                    return json_private({"error":"Log keluar belum disahkan"},503)
            except Exception:
                return json_private({"error":"Log keluar belum disahkan"},503)
            response=json_private({"authenticated":False})
            response.delete_cookie(session_cookie,path="/",secure=True,httponly=True,samesite=session_same_site)
            response.delete_cookie(CSRF,path="/",secure=True,httponly=True,samesite="Strict")
            return response
        endpoint=request.endpoint or ""
        if endpoint in CATALOG_ENDPOINTS and catalog_enabled(env) and request.method=="GET" and request.args.get("rph_today")!="1":
            pass
        elif endpoint in MATERIAL_ENDPOINTS and materials_enabled(env) and catalog_enabled(env) and request.method in ("GET","POST") and request.args.get("rph_context")!="hari-ini":
            if request.method=="POST" and request.headers.get("Origin")!=MAIN_ORIGIN:
                return json_private({"error":"Permintaan tidak sah"},403)
        elif endpoint in {"all_rpt_2027_pdf.download", "all_rpt_2027_pdf.calendar_status", "all_rpt_2027_pdf.calendar_download"} and rpt_enabled(env) and request.method=="GET" and not request.args:
            pass
        elif kp2027_enabled(env) and endpoint in {"kp2027_bm_sk_rpt_aligned.available","kp2027_bm_sk_rpt_aligned.download"}:
            if env.get("CIKGULAJU_NATIVE_ORIGINAL_KP2027_BM_ENABLED")!="1":
                return json_private({"error":"Sumber Bahasa Melayu belum diaktifkan."},503)
            if endpoint.endswith(".available"):
                if request.method!="GET" or set(request.args)-{"bank"} or ("bank" in request.args and request.args.getlist("bank")!=["legacy"]):
                    return json_private({"error":"Permintaan tidak sah"},403)
            elif request.method!="POST" or request.args or request.headers.get("Origin")!=MAIN_ORIGIN:
                return json_private({"error":"Permintaan tidak sah"},403)
        elif kp2027_enabled(env) and endpoint in {
            "kp2027_english_y1_rph.available", "kp2027_english_y1_rph_v2.available",
            "kp2027_english_y1_rph.download", "kp2027_english_y1_rph_v2.download",
            "kp2027_moral_y1_rph.available", "kp2027_moral_y1_rph.download",
            "kp2027_arabic_y1_rph.available", "kp2027_arabic_y1_rph.download",
            "kp2027_pi_y1_rph.available", "kp2027_pi_y1_rph.download"
        } and not request.args:
            if endpoint.startswith("kp2027_arabic_y1_rph.") and env.get("CIKGULAJU_NATIVE_ORIGINAL_KP2027_ARABIC_ENABLED")!="1":
                return json_private({"error":"Sumber Bahasa Arab belum diaktifkan."},503)
            if endpoint.startswith("kp2027_pi_y1_rph.") and env.get("CIKGULAJU_NATIVE_ORIGINAL_KP2027_PI_ENABLED")!="1":
                return json_private({"error":"Sumber Pendidikan Islam belum diaktifkan."},503)
            if endpoint.startswith("kp2027_moral_y1_rph.") and env.get("CIKGULAJU_NATIVE_ORIGINAL_KP2027_MORAL_ENABLED")!="1":
                return json_private({"error":"Sumber Pendidikan Moral belum diaktifkan."},503)
            if endpoint.startswith("kp2027_english_y1_rph_v2.") and env.get("CIKGULAJU_NATIVE_ORIGINAL_KP2027_ENGLISH_V2_ENABLED")!="1":
                return json_private({"error":"Sumber buku teks belum disambungkan."},503)
            if endpoint.endswith(".available") and request.method != "GET":
                return json_private({"error":"Permintaan tidak sah"},403)
            if endpoint.endswith(".download") and (request.method!="POST" or request.headers.get("Origin")!=MAIN_ORIGIN):
                return json_private({"error":"Permintaan tidak sah"},403)
        elif endpoint in EXTRA_ENDPOINTS and extras_enabled(env) and request.method=="GET":
            pass
        else:
            return json_private({"error":"Fungsi asal ini belum disambungkan kepada akses sandaran.","code":"NATIVE_FEATURE_NOT_READY"},503)
        # Only for the expressly allowed endpoints, not a cookie for legacy auth.
        g.cikgulaju_native_original_rpt_enabled=rpt_enabled(env)
        g.cikgulaju_native_original_account={"authenticated":True,"rakan_pembangun":True,
            "telegram_user_id":int(context["subject"]),"free_remaining":None,"native_verified_member":True}
        return None
