"""KP2027 Pendidikan Islam Year 1: individually reviewed, closed-by-default RPH pilot."""
from functools import lru_cache
from hashlib import sha1
from io import BytesIO
import json
import os
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file
from web.kp2027_math_canary_web import ORIGIN, debit_shared_trial
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError, parse_teacher_fields
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web_v1_sessions import verify_session_ticket
from web import rpt_word_master_remote

FLAG = "CIKGULAJU_KP2027_PI_Y1_RPH_ENABLED"
APPROVED = frozenset(range(1, 114))
BATCH_FLAGS = {b:f"CIKGULAJU_KP2027_PI_Y1_RPH_BATCH{b:02d}_ENABLED" for b in range(2,30)}

def released(number):
    return type(number) is int and number in APPROVED and (
        number <= 4 or os.getenv(BATCH_FLAGS[(number-1)//4+1]) == "1")

AUDITS = Path(__file__).resolve().parents[1] / "audits"
SOURCE_BLOB = "61560ba3e17192600ac3bd310af20bb4a19a9dcb"
MAPPING_BLOB = "2e261ec547423b3cca94b5417c82ba40b4a3928e"
FMTS = {"word": ("docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document"), "pdf": ("pdf","application/pdf")}

def read_locked(name, digest):
    raw = (AUDITS / name).read_bytes()
    if sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != digest:
        raise ValueError("Source lock mismatch")
    return json.loads(raw)

@lru_cache(maxsize=1)
def inventory():
    data = read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch01_20261202.json", SOURCE_BLOB)
    mapping = read_locked("kp2027_rpt_t1_pendidikan_islam_20261130.json", MAPPING_BLOB)
    batches = [data,
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch02_20261202.json", "3af6c655faf2a77389780ecf7515f8ddee07f97e"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch03_20261202.json", "58b97c5cf4ee3fe609200aba3e1cc2a9c15901a6"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch04_20261203.json", "b2948a6882c0b8700e3f846094fddfaceec1ef9a"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch05_20261203.json", "d5563b4fffbab4cd63fb6af9868881b7872e90a1"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch06_20261203.json", "403503aad9d845e4b55290a3e190da64ee058fe5"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch07_20261203.json", "34255ac77ee721b6dcca2dcd74dac7ee5bdb7268"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch08_20261203.json", "d0b541ce18dea6b4f0eabaa742954ac310fafb77"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch09_20261203.json", "caa57955ba106d762833fb12813db3faadf59c0f"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch10_20261203.json", "9e2c83092718bd26789b050fe53f6d0f01badfe9"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch11_20261203.json", "4aa4ea5427a00796de94e79036f20e23e5814811"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch12_20261203.json", "d72d320e5f754f28af25b40701f317b37e4d63a4"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch13_20261203.json", "65c1261e323e7fce4fc56d72cfb81548ad90f1ee"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch14_20261203.json", "92094cae1d5854a7fa261a19a62b5af5f4505803"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch15_20261203.json", "640e59f2d7538a456f095372967f781ed7018e83"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch16_20261203.json", "ba2269f40b327d16a9d52745861458e8dfd76d4d"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch17_20261203.json", "eb0ff54aed7d7a1853f3291c8c24bb47f591b643"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch18_20261203.json", "a4ffb55a4f678d494316b139a490cdb300d2ca77"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch19_20261203.json", "dbf3f59847685dabc3fb9e1365bd8714c0b06fee"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch20_20261203.json", "e072ed6d4bf71aa6c231247e040f0365c060af80"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch21_20261203.json", "1c6d32ad07b52bf229c25269d82b552e2fc1cda2"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch22_20261203.json", "328242614a85701f7eb984413c9138299c3ecff7"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch23_20261203.json", "a35f7cde7584e092526fbc69c6c3f637c00ff873"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch24_20261203.json", "03add488ca7682f1e4484d2cdccdb1fc087926b1"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch25_20261203.json", "922c38a741bf0ee03a5272f1675ec3a00490b0dc"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch26_20261203.json", "6b87a286483160f68ab7374a135104b68a919c29"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch27_20261203.json", "eae58bb8c04a27682621db44936f8a513767a576"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch28_20261203.json", "f612b94890f8e94dd76ff0e2ddd33940be98da90"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch29_20261203.json", "d5efd151d23e052a7493d4767ff8ae8d920a741d"),
    ]
    if len(batches)!=29 or any(b["ready"] is not False or len(b["records"]) != (1 if i==29 else 4) for i,b in enumerate(batches,1)):
        raise ValueError("Candidate source changed")
    candidates = [r for b in batches for r in b["records"]]
    sequences = {g:[sp for row in mapping["calendar"][g] for sp in row["standards"]] for g in ("A","B")}
    if len(candidates)!=113 or len(sequences["A"])!=113 or sequences["A"]!=sequences["B"]:
        raise ValueError("RPT sequence mismatch")
    records = {}
    for n in sorted(APPROVED):
        row = candidates[n-1]
        sp = row["learning_standard"]["code"]
        s = mapping["standards"][sp]
        if (row["id"] != f"PI-KP2027-Y1-CAND-{n:03d}" or row["ready"] is not False
                or row["status"] != "QA_HOLD" or len(row["main_activities"]) != 3
                or row["learning_standard"]["text"] != s["statement"]
                or row["content_standard"]["code"] != s["content_topic_code"]
                or any(sequences[g][n-1] != sp for g in ("A","B"))):
            raise ValueError("Pilot source mismatch")
        records[n] = row
    return records

def render_pair(number, fields, *, converter_timeout=22):
    from tools.build_kp2027_pi_y1_rtl_candidates import render
    import fitz
    if type(number) is not int or number not in APPROVED:
        raise ValueError("Not approved")
    row = inventory()[number]
    teacher = parse_teacher_fields(fields)
    target = BytesIO()
    render(row, target, teacher)
    word = target.getvalue()
    pdf = rpt_word_master_remote.convert(word,1,timeout=converter_timeout)
    with fitz.open(stream=pdf,filetype="pdf") as d:
        page=d[0]
        if len(d)!=1 or abs(page.rect.width-595.28)>2 or abs(page.rect.height-841.89)>2:
            raise ValueError("Not single A4")
        content=page.get_text()
        if "\ufffd" in content or sum("\u0600"<=ch<="\u06ff" for ch in content)<200:
            raise ValueError("RTL extraction failed")
        for block in page.get_text("blocks"):
            if block[0]<5 or block[1]<5 or block[2]>page.rect.width-5 or block[3]>page.rect.height-5:
                raise ValueError("Text outside safe bounds")
    return word,pdf

def check_production(*, full=True):
    """Read-only synthetic probe; bounded smoke is not full release evidence."""
    import logging
    log=logging.getLogger("gunicorn.error")
    from web.production_converter_preflight import select_kp2027_probe_lessons
    try:
        numbers = select_kp2027_probe_lessons(APPROVED, full=full)
        rpt_word_master_remote.warmup(timeout=90)
        for n in numbers:
            render_pair(n,{"teacher_class":"١ امانه","teacher_date":"2027-01-04","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"25","reflection_mode":"manual","reflection":"ببراڤ موريد ممرلوکن بيمبيڠن سوسولن."}, converter_timeout=60)
            log.info("KP2027_PI_Y1_PILOT_PASS %03d" if full else "KP2027_PI_Y1_SMOKE_PASS %03d",n)
        if full:
            log.info("KP2027_PI_Y1_PILOT_VERIFIED %d samples; synthetic only",len(numbers))
        else:
            log.info("KP2027_PI_Y1_SMOKE_VERIFIED %d samples; full production QA not established",len(numbers))
    except Exception as exc:
        log.warning("KP2027_PI_Y1_PILOT_PENDING %s",type(exc).__name__)

def create_blueprint():
    bp=Blueprint("kp2027_pi_y1_rph",__name__)
    prefix="/api/kp2027/sk/tahun-1/pendidikan-islam"

    @bp.after_request
    def private_headers(resp):
        resp.headers["Cache-Control"]="no-store, private"
        resp.headers["X-Content-Type-Options"]="nosniff"
        resp.headers["Vary"]="Cookie"
        return resp

    def error(message,status,code):
        return jsonify({"error":message,"code":code}),status

    def account_for_request():
        config=_config()
        if not config or config.get("account_backend")!="supabase":
            return None,None,error("Semakan akses Web belum tersedia.",503,"LOGIN_BACKEND_UNAVAILABLE")
        uid=verify_session_ticket(request.cookies.get(COOKIE),config["CIKGULAJU_WEB_SESSION_SECRET"])
        if type(uid) is not int or uid<=0:
            return None,None,error("Sila log masuk terlebih dahulu.",401,"AUTH_REQUIRED")
        try: account=_lookup(config,uid)
        except Exception:
            return None,None,error("Semakan akaun belum tersedia.",503,"ACCOUNT_LOOKUP_FAILED")
        if not isinstance(account,dict) or account.get("authenticated") is not True or account.get("telegram_user_id")!=uid:
            return None,None,error("Akaun belum disahkan.",403,"ACCOUNT_NOT_VERIFIED")
        return config,account,None

    @bp.get(prefix+"/available")
    def available():
        if os.getenv(FLAG)!="1":
            return error("RPH Pendidikan Islam KP2027 belum diaktifkan.",503,"PILOT_DISABLED")
        _,_,denied=account_for_request()
        if denied is not None:return denied
        try: rows={n:row for n,row in inventory().items() if released(n)}
        except (ValueError,KeyError,OSError):
            return error("Sumber RPH belum tersedia.",503,"INVENTORY_UNAVAILABLE")
        return jsonify({"lessons":sorted(rows),"items":[{"no":n,"unit":row["content_standard"]["text"],
                      "tajuk":row["title"],"sp":row["learning_standard"]["code"]} for n,row in sorted(rows.items())],
                      "source":"kp2027-pi-y1-internal-pilot","academic_status":"SEMAKAN PELAKSANAAN"})

    @bp.post(prefix+"/download")
    def download():
        if os.getenv(FLAG)!="1":
            return error("RPH Pendidikan Islam KP2027 belum diaktifkan.",503,"PILOT_DISABLED")
        if request.headers.get("Origin")!=ORIGIN:
            return error("Permintaan mesti daripada Web CikguLaju.",403,"ORIGIN_REQUIRED")
        if not request.is_json or not 0<(request.content_length or 0)<=1024:
            return error("Maklumat RPH tidak sah.",400,"INVALID_REQUEST")
        payload=request.get_json(silent=True)
        if (not isinstance(payload,dict) or not {"lesson","format"}.issubset(payload)
                or set(payload)-{"lesson","format"}-EXTRA_FIELDS):
            return error("Pilihan RPH tidak sah.",400,"INVALID_SELECTION")
        number,fmt=payload["lesson"],payload["format"]
        if type(number) is not int or not released(number) or not isinstance(fmt,str) or fmt not in FMTS:
            return error("PdP belum tersedia.",404,"LESSON_NOT_AVAILABLE")
        config,account,denied=account_for_request()
        if denied is not None:return denied
        paid=has_active_paid_access(account)
        if not paid:
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:
                return error("Baki janaan tidak dapat disahkan.",503,"TRIAL_UNVERIFIED")
            if remaining==0:return error("10 janaan percuma telah habis.",403,"FREE_TRIAL_EXHAUSTED")
        try:
            word,pdf=render_pair(number,{k:payload[k] for k in EXTRA_FIELDS if k in payload})
            output=word if fmt=="word" else pdf
        except TeacherFieldError as exc:
            return error(str(exc),400,"INVALID_TEACHER_FIELDS")
        except Exception:
            return error("RPH belum berjaya disediakan. Kuota tidak ditolak.",503,"RPH_RENDER_UNAVAILABLE")
        trial_remaining=None
        if not paid:
            try:
                result=authorize_rendered_document(account,account["telegram_user_id"],output,
                    config["supabase_url"],config["supabase_key"],debit=debit_shared_trial)
            except Exception:
                return error("Status kuota belum dapat disahkan. Sila semak baki akaun.",503,"TRIAL_CHARGE_UNCONFIRMED")
            if not result["allowed"]:return error("Baki janaan RPH telah habis.",403,"FREE_TRIAL_EXHAUSTED")
            trial_remaining=result["remaining"]
        ext,mime=FMTS[fmt]
        resp=send_file(BytesIO(output),mimetype=mime,as_attachment=True,
            download_name=f"CIKGULAJU_KP2027_PI_Y1_PDP{number:03d}.{ext}",conditional=False)
        resp.headers["X-RPH-QA-Status"]="SEMAKAN-PELAKSANAAN"
        if trial_remaining is not None:resp.headers["X-RPH-Trial-Remaining"]=str(trial_remaining)
        return resp
    return bp
