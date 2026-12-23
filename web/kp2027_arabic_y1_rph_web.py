"""KP2027 Bahasa Arab Year 1: individually reviewed, closed-by-default RPH pilot."""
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

FLAG = "CIKGULAJU_KP2027_ARABIC_Y1_RPH_ENABLED"
BATCH02_FLAG = "CIKGULAJU_KP2027_ARABIC_Y1_RPH_BATCH02_ENABLED"
BATCH03_FLAG = "CIKGULAJU_KP2027_ARABIC_Y1_RPH_BATCH03_ENABLED"
APPROVED = frozenset(range(1, 114))
BATCH_FLAGS = {b:f"CIKGULAJU_KP2027_ARABIC_Y1_RPH_BATCH{b:02d}_ENABLED" for b in range(2,30)}

def released(number):
    return type(number) is int and number in APPROVED and (
        number <= 4 or os.getenv(BATCH_FLAGS[(number-1)//4+1]) == "1")

AUDITS = Path(__file__).resolve().parents[1] / "audits"
SOURCE_BLOB = "fd4e4046e5fa397b84739554e5fa43ff6b4c365b"
MAPPING_BLOB = "267c0ad3177cac7a51a7ee9c6bfd28f92e0970e4"
FMTS = {"word": ("docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document"), "pdf": ("pdf","application/pdf")}

def read_locked(name, digest):
    raw = (AUDITS / name).read_bytes()
    if sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != digest:
        raise ValueError("Source lock mismatch")
    return json.loads(raw)

@lru_cache(maxsize=1)
def inventory():
    data = read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch01_20261202.json", SOURCE_BLOB)
    mapping = read_locked("kp2027_rpt_t1_bahasa_arab_20261130.json", MAPPING_BLOB)
    batches = [data,
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch02_20261202.json","552de7ea97c02495b84eb7beb4a678194b4a6a94"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch03_20261202.json","545e1f8e8f910bd2125c5dec9625e6f898ccb1d4")]
    batches.extend([
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch04_20261203.json", "fcdb19d68278179ee9233ccf5e8e40686b859fa4"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch05_20261203.json", "dd661b40b78e75d33bd0f1aaa999a3b8527492df"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch06_20261203.json", "4ad892b5f9823bf22283ffe848e3335d43ab7e63"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch07_20261203.json", "1fe071b35962187ce0956d7e25166b52e774aaee"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch08_20261203.json", "386bd9155218d0789477e951b061f3431a2bb117"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch09_20261203.json", "b58b36ee7ab707e37892bae8e6bd62655cf87e95"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch10_20261203.json", "7616563ee52b8c746620d8713436826ac26f7ed7"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch11_20261203.json", "f2cad98d28583957a8abedb1cd32faa67a24b121"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch12_20261203.json", "9ef402252dac2ab630ec68c549e3ca771d20eb9c"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch13_20261203.json", "ffb216dac503cbedd779769b227aa5f3c02b3455"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch14_20261203.json", "6693f2c67e981202bd01094e4399638e69c251e3"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch15_20261203.json", "f12f4166215490c70aa83596efd443cd45089fea"),
    ])
    batches.extend([
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch16_20261203.json", "1a1c73ec45f5f15d7f7a8ea2d59cdc7c0fad9c40"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch17_20261203.json", "0c1deb61795fc2750a53b85fd36be568062a8f96"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch18_20261203.json", "dcb749333d0512318f800680b1ebc3745fa4ce37"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch19_20261203.json", "91c66e2b8419d63e4963a7694b58b76626b549dd"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch20_20261203.json", "6967cea42b72bd796a209c7403489cda48780958"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch21_20261203.json", "ed5ddb0862e7d3c9a67e2ccf7fac417e549680cf"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch22_20261203.json", "f9e959f608df14f2e36ffc3f1732bb97bc1df62a"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch23_20261203.json", "1b21d57c0713bff353c050ef70b442880748d719"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch24_20261203.json", "12300ab79080e13db84606b01521c2407b6f15f0"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch25_20261203.json", "aaf504c3cb835b372b83d8c40a4aade4808b0e59"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch26_20261203.json", "be6a8b19a6cd7e60769baefb19b06187803ffd20"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch27_20261203.json", "962d85629efed9ede0ee18a9bb0dcae09e6fb2eb"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch28_20261203.json", "eeea625d200084d9f6f3a9f02cfc62882623dd55"),
        read_locked("kp2027_bahasa_arab_y1_rph_rtl_batch29_20261203.json", "571a19f7e2977c513d73cd015697059554fdbac0"),
    ])
    if len(batches) != 29 or any(b["ready"] is not False or len(b["records"]) != (1 if i==28 else 4) for i,b in enumerate(batches)):
        raise ValueError("Candidate source changed")
    candidates = [r for b in batches for r in b["records"]]
    sequences = {g:[sp for week in mapping["calendar"][g] for sp in week["standards"]] for g in ("A","B")}
    if any(len(seq)!=113 for seq in sequences.values()) or sequences["A"]!=sequences["B"]:
        raise ValueError("RPT sequence mismatch")
    records = {}
    for n in sorted(APPROVED):
        row = candidates[n-1]
        sp = row["learning_standard"]["code"]
        s = mapping["standards"][sp]
        if (row["id"] != f"BA-KP2027-Y1-CAND-{n:03d}" or row["ready"] is not False
                or row["status"] != "QA_HOLD" or len(row["main_activities"]) != 3
                or row["learning_standard"]["text"] != s["statement"]
                or row["content_standard"]["code"] != s["content_topic_code"]
                or any(sequences[g][n-1] != sp for g in ("A","B"))):
            raise ValueError("Pilot source mismatch")
        # Official DK Bahasa Arab Tahun 1, PDF pages 43 and 47 (printed 31 and 35).
        # Normalize only these verified SK headings, leaving the locked source and SP intact.
        sk = row["content_standard"]
        official = {"3.1": "قراءة الحروف", "4.1": "نسخ الحروف"}
        if sk["code"] in official:
            row = {**row, "content_standard": {**sk, "text": official[sk["code"]]}}
        records[n] = row
    return records

def render_pair(number, fields, *, converter_timeout=22):
    from tools.build_kp2027_arabic_y1_rtl_candidates import render
    import fitz
    if type(number) is not int or number not in APPROVED:
        raise ValueError("Not approved")
    row = inventory()[number]
    teacher = parse_teacher_fields(fields)
    target = BytesIO()
    house_order = os.getenv("CIKGULAJU_RPH_ORDER_KP2027_BA", "0") == "1"
    render(row, target, teacher, house_order=house_order)
    word = target.getvalue()
    if os.getenv("CIKGULAJU_RPH_BLACK_TYPE_KP2027_BA", "1") == "1":
        from web.rph_black_type import normalize_word_master
        word = normalize_word_master(word)
    if house_order and os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_BA") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.4)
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
            render_pair(n,{"teacher_class":"١ أمانة","teacher_date":"2027-01-04","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"25","reflection_mode":"manual","reflection":"يحتاج بعض التلاميذ إلى مزيد من التدريب."}, converter_timeout=60)
            log.info("KP2027_ARABIC_Y1_PILOT_PASS %03d" if full else "KP2027_ARABIC_Y1_SMOKE_PASS %03d",n)
        if full:
            log.info("KP2027_ARABIC_Y1_PILOT_VERIFIED %d samples; synthetic only",len(numbers))
        else:
            log.info("KP2027_ARABIC_Y1_SMOKE_VERIFIED %d samples; full production QA not established",len(numbers))
    except Exception as exc:
        log.warning("KP2027_ARABIC_Y1_PILOT_PENDING %s",type(exc).__name__)

def create_blueprint():
    bp=Blueprint("kp2027_arabic_y1_rph",__name__)
    prefix="/api/kp2027/sk/tahun-1/bahasa-arab"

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
        verified=native_account_for_endpoint()
        if verified is not None:
            if not has_active_paid_access(verified):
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
        if os.getenv(FLAG)!="1":
            return error("RPH Bahasa Arab KP2027 belum diaktifkan.",503,"PILOT_DISABLED")
        _,_,denied=account_for_request()
        if denied is not None:return denied
        try: rows={n:row for n,row in inventory().items() if released(n)}
        except (ValueError,KeyError,OSError):
            return error("Sumber RPH belum tersedia.",503,"INVENTORY_UNAVAILABLE")
        return jsonify({"lessons":sorted(rows),"items":[{"no":n,"unit":row["content_standard"]["text"],
                      "tajuk":row["title"],"sp":row["learning_standard"]["code"]} for n,row in sorted(rows.items())],
                      "source":"kp2027-arabic-y1-internal-pilot","academic_status":"SEMAKAN PELAKSANAAN"})

    @bp.post(prefix+"/download")
    def download():
        if os.getenv(FLAG)!="1":
            return error("RPH Bahasa Arab KP2027 belum diaktifkan.",503,"PILOT_DISABLED")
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
            download_name=f"CIKGULAJU_KP2027_ARABIC_Y1_PDP{number:03d}.{ext}",conditional=False)
        resp.headers["X-RPH-QA-Status"]="SEMAKAN-PELAKSANAAN"
        if trial_remaining is not None:resp.headers["X-RPH-Trial-Remaining"]=str(trial_remaining)
        return resp
    return bp

