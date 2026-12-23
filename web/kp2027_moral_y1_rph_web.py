"""KP2027 Pendidikan Moral Year 1: individually reviewed, closed-by-default RPH pilot."""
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

FLAG = "CIKGULAJU_KP2027_MORAL_Y1_RPH_ENABLED"
BATCH02_FLAG = "CIKGULAJU_KP2027_MORAL_Y1_RPH_BATCH02_ENABLED"
BATCH03_FLAG = "CIKGULAJU_KP2027_MORAL_Y1_RPH_BATCH03_ENABLED"
BATCH04_FLAG = "CIKGULAJU_KP2027_MORAL_Y1_RPH_BATCH04_ENABLED"
APPROVED = frozenset(range(1, 114))
EXTRA_RANGES = ((49,60),(61,72),(73,90),(91,113))
EXTRA_FLAGS = {span:f"CIKGULAJU_KP2027_MORAL_Y1_RPH_BATCH{i:02d}_ENABLED" for i,span in enumerate(EXTRA_RANGES,5)}

def released(number):
    return type(number) is int and number in APPROVED and (
        number <= 12 or (13 <= number <= 24 and os.getenv(BATCH02_FLAG) == "1")
        or (25 <= number <= 36 and os.getenv(BATCH03_FLAG) == "1")
        or (37 <= number <= 48 and os.getenv(BATCH04_FLAG) == "1")
        or any(lo<=number<=hi and os.getenv(flag)=="1" for (lo,hi),flag in EXTRA_FLAGS.items()))

AUDITS = Path(__file__).resolve().parents[1] / "audits"
SOURCE_BLOB = "1b4a8b0d93c0b15b3dd783ca4294baa8e231faf6"
MAPPING_BLOB = "f0fdd0cbec90ee8ce90750e447946037c78eedeb"
FMTS = {"word": ("docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document"), "pdf": ("pdf","application/pdf")}

def read_locked(name, digest):
    raw = (AUDITS / name).read_bytes()
    if sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != digest:
        raise ValueError("Source lock mismatch")
    return json.loads(raw)

@lru_cache(maxsize=1)
def inventory():
    batches = [read_locked("kp2027_pendidikan_moral_y1_rph_batch01_20261202.json", SOURCE_BLOB),
               read_locked("kp2027_pendidikan_moral_y1_rph_batch02_20261202.json", "ef772532219b4716998757a266cd791e08e2d745"),
               read_locked("kp2027_pendidikan_moral_y1_rph_batch03_20261202.json", "19dea5f06ad41a11c361dea522308e9914b3b768"),
               read_locked("kp2027_pendidikan_moral_y1_rph_batch04_20261203.json", "49900a1cbfbb25541956e1a1f67a1287ddc769bc")]
    mapping = read_locked("kp2027_rpt_t1_pendidikan_moral_20261130.json", MAPPING_BLOB)
    batches.extend([
        read_locked("kp2027_pendidikan_moral_y1_rph_batch05_20261203.json", "a5a7badadcbbef80140ca507904e51fb54a9a7d9"),
        read_locked("kp2027_pendidikan_moral_y1_rph_batch06_20261203.json", "f41e19234f7fbda486e6dadbf3307aae95d064c9"),
        read_locked("kp2027_pendidikan_moral_y1_rph_batch07_20261203.json", "05172deebff7d32157f80729a3d3ab4be814b92f"),
        read_locked("kp2027_pendidikan_moral_y1_rph_batch08_20261203.json", "54dc48ef194ab904a9923566b76d803ce383db94"),
    ])
    if any(data["ready"] is not False or len(data["records"])!=count for data,count in zip(batches,(12,12,12,12,12,12,18,23))):
        raise ValueError("Candidate source changed")
    candidates = [row for data in batches for row in data["records"]]
    sequences = {g:[sp for row in mapping["calendar"][g] for sp in row["standards"]] for g in ("A","B")}
    if len(candidates)!=113 or len(sequences["A"])!=113 or sequences["A"]!=sequences["B"]:
        raise ValueError("RPT sequence mismatch")
    records = {}
    for n in sorted(APPROVED):
        row = candidates[n-1]
        sp = row["learning_standard"]["code"]
        s = mapping["standards"][sp]
        if (row["id"] != f"PM-KP2027-Y1-CAND-{n:03d}" or row["ready"] is not False
                or row["status"] != "QA_HOLD" or len(row["main_activities"]) != 3
                or row["learning_standard"]["text"] != s["statement"]
                or row["content_standard"]["text"] != s["content_topic"]
                or row["content_standard"]["code"] != s["content_topic_code"]
                or any(sequences[g][n-1] != sp for g in ("A","B"))):
            raise ValueError("Pilot source mismatch")
        records[n] = row
    return records

def render_pair(number, fields, *, converter_timeout=22):
    from tools.build_kp2027_moral_y1_rph_candidates import render_word, normalized
    import fitz
    if type(number) is not int or number not in APPROVED:
        raise ValueError("Not approved")
    row = inventory()[number]
    parsed = parse_teacher_fields(fields)
    teacher = {"Kelas":parsed["Kelas:"], "Tarikh":parsed["Tarikh:"], "Masa":parsed["Masa:"],
               "Bil. Murid":parsed["Bil. Murid:"], "Refleksi":parsed["_reflection"]}
    target = BytesIO()
    house_order = os.getenv("CIKGULAJU_RPH_ORDER_KP2027_MORAL_SK", "0") == "1"
    render_word(row, target, teacher, house_order=house_order)
    word = target.getvalue()
    if house_order and os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_MORAL_SK") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.4)
    pdf = rpt_word_master_remote.convert(word,1,timeout=converter_timeout)
    with fitz.open(stream=pdf,filetype="pdf") as d:
        page=d[0]
        if len(d)!=1 or abs(page.rect.width-595.28)>2 or abs(page.rect.height-841.89)>2:
            raise ValueError("Not single A4")
        content=normalized(page.get_text())
        for value in (row["title"],row["learning_standard"]["text"],"Aktiviti 1:","Aktiviti 2:","Aktiviti 3:","Refleksi",*teacher.values()):
            if value and normalized(value) not in content:
                raise ValueError("Missing document text")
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
        rpt_word_master_remote.warmup()
        for n in numbers:
            render_pair(n,{"teacher_class":"1 QA","teacher_date":"2027-01-04","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"25","reflection_mode":"manual","reflection":"Synthetic QA reflection."}, converter_timeout=60)
            log.info("KP2027_MORAL_Y1_PILOT_PASS %03d" if full else "KP2027_MORAL_Y1_SMOKE_PASS %03d",n)
        if full:
            log.info("KP2027_MORAL_Y1_PILOT_VERIFIED %d samples; synthetic only",len(numbers))
        else:
            log.info("KP2027_MORAL_Y1_SMOKE_VERIFIED %d samples; full production QA not established",len(numbers))
    except Exception as exc:
        log.warning("KP2027_MORAL_Y1_PILOT_PENDING %s",type(exc).__name__)

def create_blueprint(*, sjkc=False, pj_sjkc=False, math_sjkc=False, alam_sjkc=False, bm_sjkc=False):
    if sum((sjkc,pj_sjkc,math_sjkc,alam_sjkc,bm_sjkc))>1:
        raise ValueError("Choose only one SJKC edition")
    if bm_sjkc:
        from web import kp2027_bm_sjkc_y1 as textbook
        bp=Blueprint("kp2027_bm_sjkc_y1_rph",__name__)
        prefix="/api/kp2027/sjkc/tahun-1/bahasa-melayu-sjkc"
        stem="CIKGULAJU_KP2027_BM_SJKC_T1"
    elif alam_sjkc:
        from web import kp2027_alam_sjkc_y1 as textbook
        bp=Blueprint("kp2027_alam_sjkc_y1_rph",__name__)
        prefix="/api/kp2027/sjkc/tahun-1/alam-dan-manusia-sjkc"
        stem="CIKGULAJU_KP2027_ALAM_SJKC_T1"
    elif math_sjkc:
        from web import kp2027_math_sjkc_y1 as textbook
        bp=Blueprint("kp2027_math_sjkc_y1_rph",__name__)
        prefix="/api/kp2027/sjkc/tahun-1/matematik-sjkc"
        stem="CIKGULAJU_KP2027_MATH_SJKC_T1"
    elif pj_sjkc:
        from web import kp2027_pj_sjkc_y1 as textbook
        bp=Blueprint("kp2027_pj_sjkc_y1_rph",__name__)
        prefix="/api/kp2027/sjkc/tahun-1/pendidikan-jasmani-sjkc"
        stem="CIKGULAJU_KP2027_PJ_SJKC_T1"
    else:
        from web import kp2027_moral_sjkc_y1 as textbook
        bp=Blueprint("kp2027_moral_sjkc_y1_rph" if sjkc else "kp2027_moral_y1_rph",__name__)
        prefix="/api/kp2027/sjkc/tahun-1/pendidikan-moral-sjkc" if sjkc else "/api/kp2027/sk/tahun-1/pendidikan-moral"
        stem="CIKGULAJU_KP2027_MORAL_SJKC_T1" if sjkc else "CIKGULAJU_KP2027_MORAL_Y1"
    textbook_edition=sjkc or pj_sjkc or math_sjkc or alam_sjkc or bm_sjkc
    flag=textbook.FLAG if textbook_edition and not bm_sjkc else FLAG

    def is_enabled():
        return textbook.enabled() if bm_sjkc else os.getenv(flag)=="1"
    subject_label=textbook.LABEL if textbook_edition else "Pendidikan Moral KP2027"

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
        verified = native_account_for_endpoint()
        if verified is not None:
            if textbook_edition or not has_active_paid_access(verified):
                return None,None,error("Akaun belum disahkan.",403,"ACCOUNT_NOT_VERIFIED")
            return _config() or {},verified,None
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
        if not is_enabled():
            return error(f"RPH {subject_label} belum diaktifkan.",503,"PILOT_DISABLED")
        _,_,denied=account_for_request()
        if denied is not None:return denied
        try:
            if textbook_edition:
                rows=textbook.inventory()
                return jsonify({"lessons":sorted(rows),"items":textbook.public_items(rows),
                    "source":"kp2027-bm-sjkc-y1-curriculum" if bm_sjkc else "kp2027-alam-sjkc-y1-textbook" if alam_sjkc else "kp2027-math-sjkc-y1-textbook" if math_sjkc else "kp2027-pj-sjkc-y1-textbook" if pj_sjkc else "kp2027-moral-sjkc-y1-textbook","label":textbook.LABEL,
                    "academic_status":"SEMAKAN PELAKSANAAN"})
            rows={n:row for n,row in inventory().items() if released(n)}
        except (ValueError,KeyError,OSError):
            return error("Sumber RPH belum tersedia.",503,"INVENTORY_UNAVAILABLE")
        return jsonify({"lessons":sorted(rows),"items":[{"no":n,"unit":row["content_standard"]["text"],
                      "tajuk":row["title"],"sp":row["learning_standard"]["code"]} for n,row in sorted(rows.items())],
                      "source":"kp2027-moral-y1-internal-pilot","academic_status":"SEMAKAN PELAKSANAAN"})

    @bp.post(prefix+"/download")
    def download():
        if not is_enabled():
            return error(f"RPH {subject_label} belum diaktifkan.",503,"PILOT_DISABLED")
        if request.headers.get("Origin")!=ORIGIN:
            return error("Permintaan mesti daripada Web CikguLaju.",403,"ORIGIN_REQUIRED")
        if not request.is_json or not 0<(request.content_length or 0)<=1024:
            return error("Maklumat RPH tidak sah.",400,"INVALID_REQUEST")
        payload=request.get_json(silent=True)
        if (not isinstance(payload,dict) or not {"lesson","format"}.issubset(payload)
                or set(payload)-{"lesson","format"}-EXTRA_FIELDS):
            return error("Pilihan RPH tidak sah.",400,"INVALID_SELECTION")
        number,fmt=payload["lesson"],payload["format"]
        if type(number) is not int or not (number in textbook.APPROVED if textbook_edition else released(number)) or not isinstance(fmt,str) or fmt not in FMTS:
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
            fields={k:payload[k] for k in EXTRA_FIELDS if k in payload}
            if alam_sjkc and fmt=="word":
                output=textbook.render_word(number,fields)
            else:
                word,pdf=(textbook.render_pair if textbook_edition else render_pair)(number,fields)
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
            download_name=f"{stem}_PDP{number:03d}.{ext}",conditional=False)
        resp.headers["X-RPH-QA-Status"]="SEMAKAN-PELAKSANAAN"
        if trial_remaining is not None:resp.headers["X-RPH-Trial-Remaining"]=str(trial_remaining)
        return resp
    return bp
