"""Private one-file delivery for Bahasa Cina SJKC Tahun 1 KP2027."""
from functools import lru_cache
from io import BytesIO
from time import monotonic

from flask import Blueprint, jsonify, make_response, render_template_string, request, send_file, url_for

from web import kp2027_bc_sjkc_assets as assets
from web.kp2027_math_canary_web import debit_shared_trial
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError, parse_teacher_fields
from web.kp2027_pj_private_web import ORIGIN
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web_v1_sessions import verify_session_ticket
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup

PATH = "/api/kp2027/sjkc/tahun-1/bahasa-cina-sjkc"


@lru_cache(maxsize=4)
def _ready(_period, url, key):
    return assets.ready({"supabase_url": url, "supabase_key": key})


def enabled(config=None):
    config = config if config is not None else _config()
    return (isinstance(config, dict) and config.get("account_backend") == "supabase"
            and _ready(int(monotonic() // 20), config.get("supabase_url"), config.get("supabase_key")))


def _deny(message, code, http):
    return jsonify({"error": message, "code": code}), http


def _account():
    config = _config()
    if not isinstance(config, dict) or config.get("account_backend") != "supabase":
        return None, None, _deny("Semakan akaun belum tersedia.", "LOGIN_BACKEND_UNAVAILABLE", 503)
    uid = verify_session_ticket(request.cookies.get(COOKIE), config["CIKGULAJU_WEB_SESSION_SECRET"])
    if type(uid) is not int or uid < 1:
        return None, None, _deny("Sila log masuk terlebih dahulu.", "AUTH_REQUIRED", 401)
    try:
        account = _lookup(config, uid)
    except Exception:
        return None, None, _deny("Semakan akaun belum tersedia.", "ACCOUNT_LOOKUP_FAILED", 503)
    if not isinstance(account, dict) or account.get("authenticated") is not True or account.get("telegram_user_id") != uid:
        return None, None, _deny("Akaun belum disahkan.", "ACCOUNT_NOT_VERIFIED", 403)
    return config, account, None


def _word(original, fields):
    from docx import Document
    import re

    document = Document(BytesIO(original))
    header = document.tables[0].cell(0, 1)
    mapping = {"Kelas:": "班级", "Tarikh:": "日期", "Masa:": "时间", "Bil. Murid:": "学生人数"}
    for key, label in mapping.items():
        if not fields[key]:
            continue
        ps = [p for p in header.paragraphs if re.fullmatch(label + r"：_+", p.text)]
        if len(ps) != 1 or not ps[0].runs:
            raise assets.Unavailable("Class field not found")
        ps[0].runs[0].text = label + "：" + fields[key]
        for run in ps[0].runs[1:]:
            run.text = ""
    if fields["_reflection"]:
        rows = [row for t in document.tables for row in t.rows
                if len(row.cells) == 2 and row.cells[0].text == "教学反思"]
        if len(rows) != 1:
            raise assets.Unavailable("Missing reflection")
        ps = rows[0].cells[1].paragraphs
        if not ps[0].runs:
            raise assets.Unavailable("Missing reflection text")
        for p in ps[1:]:
            el = p._element
            el.getparent().remove(el)
        ps[0].runs[0].text = fields["_reflection"]
        for run in ps[0].runs[1:]:
            run.text = ""
    result = BytesIO()
    document.save(result)
    return result.getvalue()


def render(config, lesson, ext, payload, converter=None):
    fields = parse_teacher_fields(payload)
    if not any(value for field, value in fields.items() if field != "_reflection_mode"):
        return assets.rph_document(config, lesson, ext)
    word = _word(assets.rph_document(config, lesson, "docx"), fields)
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter = convert
    try:
        pdf = converter(word, expected_pages=1)
        import fitz
        with fitz.open(stream=pdf, filetype="pdf") as check:
            if len(check) != 1 or not check[0].get_text().strip():
                raise ValueError("Expected one nonblank page")
    except (ValueError, OSError, RuntimeError, TypeError) as exc:
        raise TeacherFieldError("Maklumat kelas atau refleksi tidak muat pada satu halaman. Sila ringkaskan.") from exc
    return word if ext == "docx" else pdf


def create_blueprint():
    bp = Blueprint("kp2027_bc_sjkc_private", __name__)

    @bp.after_request
    def private_headers(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.vary.add("Cookie")
        return response

    @bp.get(PATH + "/available")
    def available():
        config, _, error = _account()
        if error is not None:
            return error
        if not enabled(config):
            return _deny("Bahan Bahasa Cina SJKC belum diterbitkan.", "BC_SJKC_NOT_READY", 503)
        return jsonify(assets.catalogue())

    @bp.post(PATH + "/download")
    def download():
        if request.headers.get("Origin") != ORIGIN:
            return _deny("Permintaan perlu dibuat dari Web CikguLaju.", "ORIGIN_REQUIRED", 403)
        if not request.is_json or not 0 < (request.content_length or 0) <= 4096:
            return _deny("Pilihan PdP tidak sah.", "INVALID_REQUEST", 400)
        data = request.get_json(silent=True)
        if (not isinstance(data, dict) or type(data.get("lesson")) is not int
                or data["lesson"] not in assets.LESSONS or data.get("format") not in ("word", "pdf")
                or set(data) - {"lesson", "format"} - EXTRA_FIELDS):
            return _deny("Pilih satu PdP dan satu format.", "INVALID_SELECTION", 400)
        config, account, error = _account()
        if error is not None:
            return error
        if not enabled(config):
            return _deny("Bahan Bahasa Cina SJKC belum diterbitkan.", "BC_SJKC_NOT_READY", 503)
        paid = has_active_paid_access(account)
        if not paid:
            free = account.get("free_remaining")
            if type(free) is not int or not 0 <= free <= 10:
                return _deny("Baki janaan percuma belum dapat disahkan.", "TRIAL_UNVERIFIED", 503)
            if free == 0:
                return _deny("Kuota percuma sudah habis.", "FREE_TRIAL_EXHAUSTED", 403)
        ext = "docx" if data["format"] == "word" else "pdf"
        try:
            doc = render(config, data["lesson"], ext, {k: data[k] for k in EXTRA_FIELDS if k in data})
        except TeacherFieldError as exc:
            return _deny(str(exc), "INVALID_TEACHER_FIELDS", 400)
        except (OSError, ValueError, KeyError, TypeError):
            return _deny("Fail Bahasa Cina SJKC belum dapat disahkan.", "BC_SJKC_ASSET_UNAVAILABLE", 503)
        result = None
        if not paid:
            try:
                result = authorize_rendered_document(account, account["telegram_user_id"], doc,
                    config["supabase_url"], config["supabase_key"], debit=debit_shared_trial)
            except Exception:
                return _deny("Baki kuota tidak dapat disahkan.", "TRIAL_CHARGE_UNCONFIRMED", 503)
            if not result["allowed"]:
                return _deny("Kuota percuma sudah habis.", "FREE_TRIAL_EXHAUSTED", 403)
        filename = assets.LESSONS[data["lesson"]]["id"] + "." + ext
        response = send_file(BytesIO(doc), mimetype=assets.FORMATS[ext], as_attachment=True,
                             download_name=filename, conditional=False)
        if result is not None:
            response.headers["X-RPH-Trial-Remaining"] = str(result["remaining"])
        return response

    def _preview_account():
        from web.admin_usage_web import allowed_admin_ids

        config, account, error = _account()
        if error is not None:
            return None, error
        if (account["telegram_user_id"] not in allowed_admin_ids()
                or not has_active_paid_access(account)):
            return None, _deny("Semakan ini untuk akaun ujian yang dibenarkan.", "QA_ACCESS_DENIED", 403)
        if enabled(config):
            return None, _deny("Semakan draf ditutup selepas edisi diaktifkan.", "QA_CLOSED", 404)
        return config, None

    @bp.get(PATH + "/semakan")
    def preview():
        config, error = _preview_account()
        if error is not None:
            return error
        try:
            assets._rows(config, draft=True)
        except assets.Unavailable:
            return _deny("Set draf belum lengkap untuk disemak.", "QA_ASSETS_UNAVAILABLE", 503)
        page = render_template_string("""<!doctype html>
<html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Semakan Bahasa Cina SJKC</title>
<style>body{font:1rem/1.5 system-ui,sans-serif;max-width:42rem;margin:2rem auto;padding:0 1rem}
select,button{font:inherit;padding:.55rem;max-width:100%}button,a{margin:.3rem}</style>
<h1>Semakan Bahasa Cina SJKC</h1>
<p>199 PdP Tahun 1 KP2027. A dan B berkongsi satu bank RPH. Fail belum dibuka kepada guru; semakan ini tidak menggunakan kuota.</p>
<h2>RPH</h2>
<form action="{{ download_url }}" method="get">
<label>PdP <select name="lesson" required>
{% for item in items %}<option value="{{ item.no }}">{{ '%03d'|format(item.no) }} · {{ item.title }}</option>{% endfor %}
</select></label><br>
<button name="format" value="docx">RPH Word</button><button name="format" value="pdf">RPH PDF</button>
</form>
<h2>RPT Kumpulan A dan B</h2>
<a href="{{ rpt_word }}">RPT Word</a><a href="{{ rpt_pdf }}">RPT PDF</a>
</html>""", items=list(assets.LESSONS.values()),
                download_url=url_for(".preview_rph"), rpt_word=url_for(".preview_rpt", ext="docx"),
                rpt_pdf=url_for(".preview_rpt", ext="pdf"))
        r = make_response(page)
        r.headers["X-Robots-Tag"] = "noindex, nofollow"
        r.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
        return r

    @bp.get(PATH + "/semakan/rph")
    def preview_rph():
        config, error = _preview_account()
        if error is not None:
            return error
        if set(request.args) != {"lesson", "format"} or any(len(request.args.getlist(k)) != 1 for k in request.args):
            return _deny("Pilih satu PdP dan satu format.", "INVALID_SELECTION", 400)
        no = request.args.get("lesson", type=int)
        ext = request.args.get("format")
        if no not in assets.LESSONS or ext not in assets.FORMATS:
            return _deny("Pilih satu PdP dan satu format.", "INVALID_SELECTION", 400)
        try:
            raw = assets.rph_document(config, no, ext, draft=True)
        except assets.Unavailable:
            return _deny("Fail draf tidak dapat disahkan.", "QA_ASSETS_UNAVAILABLE", 503)
        return send_file(BytesIO(raw), mimetype=assets.FORMATS[ext], as_attachment=True,
                         conditional=False, download_name=assets.LESSONS[no]["id"] + "." + ext)

    @bp.get(PATH + "/semakan/rpt/<ext>")
    def preview_rpt(ext):
        config, error = _preview_account()
        if error is not None:
            return error
        if ext not in assets.FORMATS or request.args:
            return _deny("Pilih satu format RPT.", "INVALID_SELECTION", 400)
        try:
            raw = assets.rpt_document(config, ext, draft=True)
        except assets.Unavailable:
            return _deny("Fail draf tidak dapat disahkan.", "QA_ASSETS_UNAVAILABLE", 503)
        return send_file(BytesIO(raw), mimetype=assets.FORMATS[ext], as_attachment=True,
                         conditional=False, download_name="RPT-Bahasa-Cina-SJKC-T1-A-B." + ext)

    return bp
