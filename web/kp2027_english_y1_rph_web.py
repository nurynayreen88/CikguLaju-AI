"""KP2027 English SK Year 1: individually reviewed, closed-by-default RPH pilot."""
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
from web import bright_drive_client, rpt_word_master_remote

FLAG = "CIKGULAJU_KP2027_ENGLISH_Y1_RPH_ENABLED"
NATIVE_WORD_FLAG = "CIKGULAJU_BRIGHT_MINDS_NATIVE_WORD_ENABLED"
BATCH02_FLAG = "CIKGULAJU_KP2027_ENGLISH_Y1_RPH_BATCH02_ENABLED"
BATCH03_FLAG = "CIKGULAJU_KP2027_ENGLISH_Y1_RPH_BATCH03_ENABLED"
APPROVED = frozenset(range(1, 152))
EXTRA_RANGES = ((21,32),(33,48),(49,64),(65,84),(85,104),(105,128),(129,146),(147,151))
EXTRA_FLAGS = {span:f"CIKGULAJU_KP2027_ENGLISH_Y1_RPH_BATCH{i:02d}_ENABLED" for i,span in enumerate(EXTRA_RANGES,4)}

def released(number):
    return type(number) is int and number in APPROVED and (
        number <= 4 or (5 <= number <= 8 and os.getenv(BATCH02_FLAG) == "1")
        or (9 <= number <= 20 and os.getenv(BATCH03_FLAG) == "1")
        or any(lo<=number<=hi and os.getenv(flag)=="1" for (lo,hi),flag in EXTRA_FLAGS.items()))
AUDITS = Path(__file__).resolve().parents[1] / "audits"
SOURCE_BLOB = "a26f9fe3b16e0485fb11f5cd81fa1b43276ed742"
MAPPING_BLOB = "d1f249afcbea90febbbf17fe398bac27e115e111"
FMTS = {"word": ("docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document"), "pdf": ("pdf","application/pdf")}

def read_locked(name, digest):
    raw = (AUDITS / name).read_bytes()
    if sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != digest:
        raise ValueError("Source lock mismatch")
    return json.loads(raw)

@lru_cache(maxsize=1)
def inventory():
    data = read_locked("kp2027_english_sk_y1_rph_batch01_20261202.json", SOURCE_BLOB)
    extra = read_locked("kp2027_english_sk_y1_rph_batch02_20261202.json", "979302b3f703db8f5924375f03cf00cf17211e98")
    mapping = read_locked("kp2027_rpt_t1_bahasa_inggeris_sk_20261130.json", MAPPING_BLOB)
    if data["ready"] is not False or len(data["records"]) != 8 or extra["ready"] is not False or len(extra["records"]) != 12:
        raise ValueError("Candidate source changed")
    sources = [
        read_locked("kp2027_english_sk_y1_rph_batch03_20261202.json", "08a12657a2b52b30d96a56e7041dfd442412efde"),
        read_locked("kp2027_english_sk_y1_rph_batch04_20261202.json", "be589562471d71788273b34e4fb48050e0f96b8f"),
        read_locked("kp2027_english_sk_y1_rph_batch05_20261202.json", "1c6804ee1d68ffc5b75d56b4b13a54ea877c87cd"),
        read_locked("kp2027_english_sk_y1_rph_batch06_20261202.json", "b3f438075f0a517e4b54f10faffa1188a530c6bc"),
        read_locked("kp2027_english_sk_y1_rph_batch07_20261202.json", "0d67fb4b78243d0df894e3733d3bde1e6599eef5"),
        read_locked("kp2027_english_sk_y1_rph_batch08_20261202.json", "38032f656db41789d0724e4eaf95f1392276f6e5"),
        read_locked("kp2027_english_sk_y1_rph_batch09_20261202.json", "65485c89d8fcffdfeccd4b5787b44a96629c4c68"),
    ]
    if any(b["ready"] is not False or len(b["records"])!=expected for b,expected in zip(sources,(12,16,16,20,20,24,23))):
        raise ValueError("Candidate source changed")
    candidates = data["records"] + extra["records"] + [r for b in sources for r in b["records"]]
    sequences = {g:[sp for week in mapping["calendar"][g] for sp in week["standards"]] for g in ("A","B")}
    if len(sequences["A"])!=151 or len(sequences["B"])!=150 or sequences["A"][:146]!=sequences["B"][:146]:
        raise ValueError("Common RPT sequence mismatch")
    # Owner-approved single largest bank for all school calendars; preserve B source for audit.
    records = {}
    for n in sorted(APPROVED):
        row = candidates[n-1]
        sp = row["learning_standard"]["code"]
        s = mapping["standards"][sp]
        if (row["id"] != f"EN-KP2027-Y1-CAND-{n:03d}" or row["ready"] is not False
                or row["status"] != "QA_HOLD" or len(row["main_activities"]) != 3
                or row["learning_standard"]["text"] != s["statement"]
                or row["content_standard"]["text"] != s["content_topic"]
                or row["content_standard"]["code"] != s["content_topic_code"]
                or sequences["A"][n-1] != sp):
            raise ValueError("Pilot source mismatch")
        records[n] = row
    return records

def render_pair(number, fields, *, converter_timeout=22):
    from tools.build_kp2027_english_y1_rph_candidates import render_word, normalized
    import fitz
    if type(number) is not int or number not in APPROVED:
        raise ValueError("Not approved")
    row = inventory()[number]
    parsed = parse_teacher_fields(fields)
    teacher = {"Class":parsed["Kelas:"], "Date":parsed["Tarikh:"], "Time":parsed["Masa:"],
               "Number of pupils":parsed["Bil. Murid:"], "Reflection":parsed["_reflection"]}
    target = BytesIO()
    render_word(row, target, teacher)
    word = target.getvalue()
    if os.getenv("CIKGULAJU_RPH_ORDER_KP2027_EN_SK_BASIC") == "1":
        from web.kp2027_english_sk_basic_house_order import group_word_master
        word = group_word_master(word)
    if os.getenv("CIKGULAJU_RPH_BLACK_TYPE_KP2027_BI", "1") == "1":
        from web.rph_black_type import normalize_word_master
        word = normalize_word_master(word)
    if (os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_EN_SK_BASIC") == "1"
            and os.getenv("CIKGULAJU_RPH_ORDER_KP2027_EN_SK_BASIC") == "1"):
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.25)
    from web.rph_subject_palette import recolor_rph
    word = recolor_rph(word, "ENGLISH", ("E8F0F8", "E4F0F6"))
    pdf = rpt_word_master_remote.convert(word,1,timeout=converter_timeout)
    with fitz.open(stream=pdf,filetype="pdf") as d:
        page=d[0]
        if len(d)!=1 or abs(page.rect.width-595.28)>2 or abs(page.rect.height-841.89)>2:
            raise ValueError("Not single A4")
        content=normalized(page.get_text())
        for value in (row["title"],row["learning_standard"]["text"],"Activity 1:","Activity 2:","Activity 3:","Reflection",*teacher.values()):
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
        rpt_word_master_remote.warmup(timeout=90)
        for n in numbers:
            render_pair(n,{"teacher_class":"1 QA","teacher_date":"2027-01-04","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"25","reflection_mode":"manual","reflection":"Synthetic QA reflection."}, converter_timeout=60)
            log.info("KP2027_ENGLISH_Y1_PILOT_PASS %03d" if full else "KP2027_ENGLISH_Y1_SMOKE_PASS %03d",n)
        if full:
            log.info("KP2027_ENGLISH_Y1_PILOT_VERIFIED %d samples; synthetic only",len(numbers))
        else:
            log.info("KP2027_ENGLISH_Y1_SMOKE_VERIFIED %d samples; full production QA not established",len(numbers))
    except Exception as exc:
        log.warning("KP2027_ENGLISH_Y1_PILOT_PENDING %s",type(exc).__name__)

def create_blueprint(*, v2=False, sjk=False):
    if v2 and sjk:
        raise ValueError("Select only one English edition")
    from web import kp2027_english_sjk_y1_compact as compact_sjk
    from web import kp2027_english_y1_v2_private as text_book
    bp=Blueprint("kp2027_english_sjk_y1_rph" if sjk else "kp2027_english_y1_rph_v2" if v2 else "kp2027_english_y1_rph",__name__)
    prefix="/api/kp2027/sk/tahun-1/bahasa-inggeris-sk" + ("-v2" if v2 else "")
    if sjk:
        prefix="/api/kp2027/sjk/tahun-1/bahasa-inggeris-sjk"
    flag = compact_sjk.FLAG if sjk else text_book.FLAG if v2 else FLAG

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
        if os.getenv(flag)!="1":
            return error("RPH Bahasa Inggeris KP2027 belum diaktifkan.",503,"PILOT_DISABLED")
        config,_,denied=account_for_request()
        if denied is not None:return denied
        if v2 or sjk:
            try:
                if sjk:
                    rows=text_book.inventory(config)
                    return jsonify({"lessons":sorted(rows),"items":text_book.public_items(rows),
                        "source":"kp2027-english-sjk-y1-bright-minds","label":compact_sjk.LABEL,
                        "academic_status":"SEMAKAN PELAKSANAAN"})
                items=text_book.catalogue(config)
                return jsonify({"lessons":[row["no"] for row in items],"items":items,
                                "source":"kp2027-english-y1-text-book-v2","version":text_book.LABEL,
                                "native_word":os.getenv(NATIVE_WORD_FLAG)=="1" and bright_drive_client.enabled(),
                                "academic_status":"SEMAKAN PELAKSANAAN"})
            except Exception:
                return error("Sumber RPH V2 belum tersedia.",503,"INVENTORY_UNAVAILABLE")
        try: rows={n:row for n,row in inventory().items() if released(n)}
        except (ValueError,KeyError,OSError):
            return error("Sumber RPH belum tersedia.",503,"INVENTORY_UNAVAILABLE")
        return jsonify({"lessons":sorted(rows),"items":[{"no":n,"unit":row["content_standard"]["text"],
                      "tajuk":row["title"],"sp":row["learning_standard"]["code"]} for n,row in sorted(rows.items())],
                      "source":"kp2027-english-y1-internal-pilot","academic_status":"SEMAKAN PELAKSANAAN"})

    @bp.post(prefix+"/download")
    def download():
        if os.getenv(flag)!="1":
            return error("RPH Bahasa Inggeris KP2027 belum diaktifkan.",503,"PILOT_DISABLED")
        if request.headers.get("Origin")!=ORIGIN:
            return error("Permintaan mesti daripada Web CikguLaju.",403,"ORIGIN_REQUIRED")
        if not request.is_json or not 0<(request.content_length or 0)<=1024:
            return error("Maklumat RPH tidak sah.",400,"INVALID_REQUEST")
        payload=request.get_json(silent=True)
        if (not isinstance(payload,dict) or not {"lesson","format"}.issubset(payload)
                or set(payload)-{"lesson","format","delivery"}-EXTRA_FIELDS):
            return error("Pilihan RPH tidak sah.",400,"INVALID_SELECTION")
        number,fmt=payload["lesson"],payload["format"]
        delivery=payload.get("delivery", "personalized")
        if delivery not in ("native", "personalized"):
            return error("Cara muat turun tidak sah.",400,"INVALID_DELIVERY")
        native=delivery=="native"
        if native and (not v2 or sjk or fmt!="word" or os.getenv(NATIVE_WORD_FLAG)!="1" or not bright_drive_client.enabled()):
            return error("Word asal belum tersedia untuk pilihan ini.",404,"NATIVE_WORD_UNAVAILABLE")
        if native and set(EXTRA_FIELDS).intersection(payload):
            return error("Word asal tidak menerima maklumat penyesuaian.",400,"NATIVE_WITH_TEACHER_FIELDS")
        if type(number) is not int or not (number in text_book.EXPECTED if (v2 or sjk) else released(number)) or not isinstance(fmt,str) or fmt not in FMTS:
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
            if native:
                output=bright_drive_client.read_native_word(number)
            elif v2 and fmt=="word":
                output=text_book.render_word(number,fields,config)
            else:
                word,pdf=(compact_sjk.render_pair(number,fields,config) if sjk else
                          text_book.render_pair(number,fields,config) if v2 else render_pair(number,fields))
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
            download_name=(f"CIKGULAJU_KP2027_ENGLISH_SJK_Y1_PDP{number:03d}.{ext}" if sjk else f"CIKGULAJU_KP2027_ENGLISH_SK_Y1_{'V2_TEXT_BOOK_' if v2 else ''}PDP{number:03d}.{ext}"),conditional=False)
        if native:resp.headers["X-CikguLaju-Delivery"]="native-word"
        resp.headers["X-RPH-QA-Status"]="SEMAKAN-PELAKSANAAN"
        if trial_remaining is not None:resp.headers["X-RPH-Trial-Remaining"]=str(trial_remaining)
        return resp
    return bp
