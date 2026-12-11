"""Private one-file delivery for Bahasa Tamil SK Tahun 1 KP2027."""
from functools import lru_cache
from io import BytesIO
from time import monotonic

from flask import Blueprint, jsonify, request, send_file

from web import kp2027_tamil_sk_assets as assets
from web.kp2027_math_canary_web import debit_shared_trial
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError, parse_teacher_fields
from web.kp2027_pj_private_web import ORIGIN
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web_v1_sessions import verify_session_ticket
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup

PATH = "/api/kp2027/sk/tahun-1/bahasa-tamil-sk"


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
    if tuple(len(table.rows) for table in document.tables) == (1, 8, 3, 2):
        header = document.tables[0].cell(0, 1)
        for label in ("Kelas:", "Tarikh:", "Masa:", "Bil. Murid:"):
            placeholders = [p for p in header.paragraphs
                            if re.fullmatch(re.escape(label) + r" +_+", p.text)]
            if len(placeholders) != 1 or len(placeholders[0].runs) != 1:
                raise assets.Unavailable("Unexpected teacher field geometry")
            if fields[label]:
                placeholders[0].runs[0].text = label + " " + fields[label]
        reflection = document.tables[3].cell(1, 1)
        if document.tables[3].cell(1, 0).text != "Refleksi" or len(reflection.paragraphs) != 1:
            raise assets.Unavailable("Unexpected reflection geometry")
        if fields["_reflection"]:
            runs = reflection.paragraphs[0].runs
            if len(runs) != 1:
                raise assets.Unavailable("Unexpected reflection geometry")
            runs[0].text = fields["_reflection"]
        result = BytesIO()
        document.save(result)
        return result.getvalue()
    table, = document.tables
    header = table.cell(0, 1)
    fields_paragraph, = [p for p in header.paragraphs if p.text.startswith("Kelas:")]
    text = fields_paragraph.text
    for label in ("Kelas:", "Tarikh:", "Masa:", "Bil. Murid:"):
        if fields[label]:
            text, count = re.subn(re.escape(label) + r" +_+", lambda _: label + " " + fields[label], text)
            if count != 1:
                raise assets.Unavailable("Unexpected teacher field geometry")
    if text != fields_paragraph.text:
        runs = fields_paragraph.runs
        if not runs:
            raise assets.Unavailable("No editable teacher fields")
        runs[0].text = text
        for run in runs[1:]:
            run.text = ""
    if fields["_reflection"]:
        row, = [r for r in table.rows if r.cells[0].text == "Refleksi"]
        paragraphs = row.cells[1].paragraphs
        for p in paragraphs[1:]:
            el = p._element
            el.getparent().remove(el)
        runs = paragraphs[0].runs
        runs[0].text = fields["_reflection"]
        for run in runs[1:]:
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
    bp = Blueprint("kp2027_tamil_sk_private", __name__)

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
            return _deny("Bahan Bahasa Tamil SK belum diterbitkan.", "TAMIL_NOT_READY", 503)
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
            return _deny("Bahan Bahasa Tamil SK belum diterbitkan.", "TAMIL_NOT_READY", 503)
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
            return _deny("Fail Bahasa Tamil SK belum dapat disahkan.", "TAMIL_ASSET_UNAVAILABLE", 503)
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

    return bp
