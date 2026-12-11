"""Cookie-authenticated private profile and timetable endpoints for CikguLaju Web.

No user identifier accepted from browser. The Telegram session is the only
identity source, looked up against the existing account in Supabase.
"""
from io import BytesIO
from flask import Blueprint, jsonify, make_response, request, send_file
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web_v1_sessions import verify_session_ticket
from web.teacher_profile_store import (
    ProfileConflict, ProfileUnavailable, ProfileValidation,
    SUBJECT_CODE, get_profile, get_schedule,
    normalize_timetable_subject, save_profile, save_schedule, save_subject_aliases,
)

bp = Blueprint("teacher_profile_web", __name__)
TIMETABLE_AUTO_READ_ENABLED = False


@bp.after_request
def protect_response(resp):
    resp.headers["Cache-Control"] = "no-store, private"
    resp.headers["Vary"] = "Cookie"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _auth(*, return_account=False):
    conf = _config()
    if conf is None:
        return None, None, (jsonify({"error": "Konfigurasi akaun belum tersedia"}), 503)
    uid = verify_session_ticket(request.cookies.get(COOKIE),
                                conf["CIKGULAJU_WEB_SESSION_SECRET"])
    if type(uid) is not int or uid <= 0:
        return None, None, (jsonify({"error": "Sila log masuk"}), 401)
    if conf.get("account_backend") != "supabase":
        return None, None, (jsonify({"error": "Storan profil belum tersedia"}), 503)
    try:
        account = _lookup(conf, uid)
    except Exception:
        return None, None, (jsonify({"error": "Semakan akaun belum tersedia"}), 503)
    if not account or account.get("telegram_user_id") != uid:
        return None, None, (jsonify({"error": "Akaun berdaftar diperlukan"}), 403)
    return conf, account if return_account else uid, None


def _body(*, limit=17000):
    # Same-origin guard on cookie-authenticated writes; require browser Origin.
    if request.headers.get("Origin") != "https://" + request.host:
        raise ProfileValidation("Asal permintaan tidak sah")
    if not request.is_json or request.content_length is None or request.content_length > limit:
        raise ProfileValidation("Format atau saiz maklumat tidak sah")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ProfileValidation("Maklumat JSON tidak sah")
    return body


def _failure(exc):
    if isinstance(exc, ProfileValidation):
        return jsonify({"error": str(exc)}), 400
    if isinstance(exc, ProfileConflict):
        return jsonify({"error": "Maklumat telah berubah pada peranti lain. Muat semula sebelum simpan."}), 409
    return jsonify({"error": "Maklumat guru belum dapat disimpan. Data sedia ada tidak diubah."}), 503


@bp.get("/api/web/teacher/school-directory")
def teacher_school_directory():
    """Private server-side Supabase lookups: Negeri -> PPD -> full school name."""
    conf, uid, err = _auth()
    if err is not None:
        return err
    args = request.args
    if any(len(args.getlist(key)) != 1 for key in args):
        return jsonify({"error": "Parameter berulang tidak dibenarkan"}), 400
    kind = args.get("kind")
    allowed = {
        "states": {"kind"},
        "districts": {"kind", "state"},
        "schools": {"kind", "state", "district"},
    }
    if kind not in allowed or set(args) != allowed[kind]:
        return jsonify({"error": "Pilihan negeri, PPD atau sekolah tidak sah"}), 400
    from web.school_directory_store import (
        SchoolDirectoryUnavailable, states, districts, schools,
    )
    try:
        if kind == "states":
            items = states(conf["supabase_url"], conf["supabase_key"])
        elif kind == "districts":
            items = districts(conf["supabase_url"], conf["supabase_key"],
                              args.get("state"))
        else:
            items = schools(conf["supabase_url"], conf["supabase_key"],
                            args.get("state"), args.get("district"))
    except ValueError:
        return jsonify({"error": "Negeri atau PPD tidak sah"}), 400
    except SchoolDirectoryUnavailable:
        return jsonify({"error": "Direktori sekolah Supabase belum dapat dibaca"}), 503
    return jsonify({"items": items, "source_period": "2022-06"})


@bp.get("/api/web/teacher/profile")
def teacher_profile_get():
    conf, account, err = _auth(return_account=True)
    if err is not None:
        return err
    if request.args:
        return jsonify({"error": "Parameter tidak dijangka"}), 400
    uid = account["telegram_user_id"]
    try:
        profile = get_profile(conf["supabase_url"], conf["supabase_key"], uid)
        schedule = get_schedule(conf["supabase_url"], conf["supabase_key"], uid)
    except (ProfileValidation, ProfileUnavailable, ProfileConflict) as exc:
        return _failure(exc)
    return make_response(jsonify({"profile": profile, "timetable": schedule,
                                  "timetable_auto_read": (TIMETABLE_AUTO_READ_ENABLED
                                                          and _can_read_timetable(account))}))


@bp.put("/api/web/teacher/profile")
def teacher_profile_put():
    conf, uid, err = _auth()
    if err is not None:
        return err
    if request.args:
        return jsonify({"error": "Parameter tidak dijangka"}), 400
    try:
        version = save_profile(conf["supabase_url"], conf["supabase_key"],
                               uid, _body())
    except (ProfileValidation, ProfileUnavailable, ProfileConflict) as exc:
        return _failure(exc)
    return jsonify({"saved": True, "version": version})


def _can_read_timetable(account):
    from web.admin_usage_web import allowed_admin_ids
    from web.rph_delivery_quota import has_active_paid_access

    return (has_active_paid_access(account)
            or account["telegram_user_id"] in allowed_admin_ids())


@bp.post("/api/web/teacher/timetable/read")
def teacher_timetable_read():
    if not TIMETABLE_AUTO_READ_ENABLED:
        return jsonify(error="Bacaan automatik jadual ditangguhkan sementara. Gunakan Tambah Waktu untuk isi jadual."), 404

    from web.timetable_reader_client import read_uploaded_timetable
    from web.timetable_upload import MAX_UPLOAD, TimetableReaderUnavailable, UnreadableTimetable

    conf, account, err = _auth(return_account=True)
    if err is not None:
        return err
    if not _can_read_timetable(account):
        return jsonify(error="Auto Baca Jadual Waktu tersedia untuk Rakan Pembangun dan pelanggan aktif."), 403
    if request.headers.get("Origin") != "https://" + request.host or request.args:
        return jsonify(error="Asal permintaan tidak sah."), 400
    if (request.mimetype != "multipart/form-data" or request.content_length is None
            or not 0 < request.content_length <= MAX_UPLOAD + 8192):
        return jsonify(error="Pilih satu fail jadual berukuran maksimum 8 MB."), 400
    uploads = request.files.getlist("timetable")
    if len(uploads) != 1 or len(request.files) != 1 or request.form:
        return jsonify(error="Pilih satu fail jadual."), 400
    try:
        profile = get_profile(conf["supabase_url"], conf["supabase_key"], account["telegram_user_id"])
        result = read_uploaded_timetable(uploads[0].stream.read(MAX_UPLOAD + 1),
                                         profile["class_names"])
        aliases = profile.get("timetable_subject_aliases") or {}
        for row in result["entries"]:
            printed = row.get("subject_code") or row["subject"]
            if SUBJECT_CODE.fullmatch(printed):
                row["subject_code"] = printed
            row["subject"] = normalize_timetable_subject(printed, aliases)
        return jsonify(result)
    except UnreadableTimetable as exc:
        return jsonify(error=str(exc)), 422
    except TimetableReaderUnavailable as exc:
        return jsonify(error=str(exc) or "Pembaca jadual belum dapat dihubungi. Cuba lagi."), 503
    except (ProfileValidation, ProfileUnavailable, ProfileConflict) as exc:
        return _failure(exc)


@bp.put("/api/web/teacher/timetable/subject-aliases")
def teacher_timetable_subject_aliases_put():
    conf, account, err = _auth(return_account=True)
    if err is not None:
        return err
    if not _can_read_timetable(account):
        return jsonify(error="Singkatan jadual tersedia untuk pengguna Auto Baca Jadual Waktu."), 403
    if request.args:
        return jsonify(error="Parameter tidak dijangka"), 400
    try:
        version = save_subject_aliases(conf["supabase_url"], conf["supabase_key"],
                                       account["telegram_user_id"], _body())
    except (ProfileValidation, ProfileUnavailable, ProfileConflict) as exc:
        return _failure(exc)
    return jsonify(saved=True, version=version)


@bp.put("/api/web/teacher/timetable/import")
def teacher_timetable_import():
    conf, account, err = _auth(return_account=True)
    if err is not None:
        return err
    if not _can_read_timetable(account):
        return jsonify(error="Auto Baca Jadual Waktu tersedia untuk pelanggan aktif."), 403
    if request.args:
        return jsonify(error="Parameter tidak dijangka"), 400
    try:
        version = save_schedule(conf["supabase_url"], conf["supabase_key"],
                                account["telegram_user_id"], _body(limit=32000), guided=True)
    except (ProfileValidation, ProfileUnavailable, ProfileConflict) as exc:
        return _failure(exc)
    return jsonify(saved=True, version=version)


@bp.put("/api/web/teacher/timetable")
def teacher_timetable_put():
    conf, uid, err = _auth()
    if err is not None:
        return err
    if request.args:
        return jsonify({"error": "Parameter tidak dijangka"}), 400
    try:
        version = save_schedule(conf["supabase_url"], conf["supabase_key"],
                                uid, _body())
    except (ProfileValidation, ProfileUnavailable, ProfileConflict) as exc:
        return _failure(exc)
    return jsonify({"saved": True, "version": version})


@bp.get("/api/web/teacher/school-logo")
def teacher_school_logo_get():
    conf, uid, err = _auth()
    if err is not None:
        return err
    if request.args:
        return jsonify({"error": "Parameter tidak dijangka"}), 400
    from web.school_logo_store import profile_logo_png
    try:
        profile = get_profile(conf["supabase_url"], conf["supabase_key"], uid)
        logo = profile_logo_png(conf["supabase_url"], conf["supabase_key"], uid,
                                profile["school_code"], profile["legacy_logo_school_code"])
    except ProfileUnavailable:
        return jsonify({"error": "Logo sekolah belum dapat dibaca"}), 503
    if logo is None:
        return jsonify({"error": "Logo sekolah belum dimuat naik"}), 404
    return send_file(BytesIO(logo), mimetype="image/png", max_age=0,
                     conditional=False)


@bp.get("/api/web/teacher/school-logo-candidate")
def teacher_school_logo_candidate():
    """Fetch only the logo of the authenticated teacher's SAVED primary school.

    No caller-controlled URL, school code, destination, or Supabase user ID.
    An unsuccessful lookup is read-only and never touches existing logos.
    """
    conf, uid, err = _auth()
    if err is not None:
        return err
    if request.args:
        return jsonify({"error": "Parameter tambahan tidak dibenarkan"}), 400
    try:
        profile = get_profile(conf["supabase_url"], conf["supabase_key"], uid)
    except (ProfileUnavailable, ProfileValidation):
        return jsonify({"error": "Profil sekolah belum dapat disemak"}), 503
    return _school_logo_catalog_response(conf, profile.get("school_code") or "")


@bp.get("/api/web/teacher/school-logo-preview")
def teacher_school_logo_preview():
    """Read a directory logo without changing the teacher's saved profile."""
    conf, uid, err = _auth()
    if err is not None:
        return err
    from web.school_logo_candidate import CODE

    if set(request.args) != {"school_code"} or len(request.args.getlist("school_code")) != 1:
        return jsonify({"error": "Pilih satu kod sekolah"}), 400
    code = request.args["school_code"]
    if not CODE.fullmatch(code):
        return jsonify({"error": "Kod sekolah tidak sah"}), 400
    from web.school_logo_store import profile_logo_png
    try:
        profile = get_profile(conf["supabase_url"], conf["supabase_key"], uid)
        saved = profile_logo_png(conf["supabase_url"], conf["supabase_key"], uid,
                                 code, profile["legacy_logo_school_code"])
    except ProfileUnavailable:
        return jsonify({"error": "Logo sekolah belum dapat dibaca"}), 503
    if saved is not None:
        response = send_file(BytesIO(saved), mimetype="image/png", max_age=0, conditional=False)
        response.headers["X-School-Logo-Saved"] = "1"
        return response
    return _school_logo_catalog_response(conf, code)


def _school_logo_catalog_response(conf, code):
    from web.school_logo_candidate import logo_candidate, LogoSourceUnavailable

    try:
        candidate = logo_candidate(conf["supabase_url"], conf["supabase_key"], code)
    except LogoSourceUnavailable:
        return jsonify({"error": "Sumber logo sekolah belum dapat dihubungi"}), 503
    if candidate is None:
        return jsonify({"error": "Logo automatik tiada untuk sekolah ini. Boleh muat naik sendiri."}), 404
    data, mimetype = candidate
    return send_file(BytesIO(data), mimetype=mimetype, max_age=0,
                     conditional=False)


@bp.post("/api/web/teacher/school-logo")
def teacher_school_logo_put():
    conf, uid, err = _auth()
    if err is not None:
        return err
    if request.headers.get("Origin") != "https://" + request.host:
        return jsonify({"error": "Asal permintaan tidak sah"}), 400
    if (request.args or request.content_length is None
            or request.content_length > 2 * 1024 * 1024 + 8192
            or request.mimetype != "multipart/form-data"):
        return jsonify({"error": "Logo tidak sah atau melebihi 2 MB"}), 400
    uploads = request.files.getlist("logo")
    if len(uploads) != 1 or len(request.files) != 1:
        return jsonify({"error": "Sila pilih satu logo sekolah"}), 400
    from web.school_logo_candidate import CODE
    from web.school_logo_store import MANUAL_LOGO_SCOPE, MAX_INPUT, save_logo_png
    if (set(request.form) - {"school_code", "automatic", "manual_profile_version"}
            or any(len(request.form.getlist(key)) != 1 for key in request.form)):
        return jsonify({"error": "Pilihan logo tidak sah"}), 400
    expected_code = request.form.get("school_code")
    automatic = request.form.get("automatic")
    manual_version = request.form.get("manual_profile_version")
    if (manual_version is not None and
            (expected_code != "" or automatic or not 0 < len(manual_version) <= 50)):
        return jsonify({"error": "Pilihan logo manual tidak sah"}), 400
    if ((expected_code and not CODE.fullmatch(expected_code))
            or automatic not in (None, "1") or (automatic and not expected_code)):
        return jsonify({"error": "Pilihan logo tidak sah"}), 400
    data = uploads[0].stream.read(MAX_INPUT + 1)
    try:
        profile = get_profile(conf["supabase_url"], conf["supabase_key"], uid)
        code = profile["school_code"]
        if expected_code is not None and expected_code != code:
            return jsonify({"error": "Sekolah telah berubah. Muat semula profil dan cuba lagi."}), 409
        scope = code
        if manual_version is not None:
            if code or not profile["school_name"] or profile["version"] != manual_version:
                return jsonify({"error": "Profil sekolah telah berubah. Muat semula dan cuba lagi."}), 409
            scope = MANUAL_LOGO_SCOPE
        count = save_logo_png(conf["supabase_url"], conf["supabase_key"],
                              uid, data, school_code=scope, automatic=automatic == "1")
    except (ProfileValidation, ProfileUnavailable) as exc:
        return _failure(exc)
    return jsonify({"saved": True, "bytes": count})
