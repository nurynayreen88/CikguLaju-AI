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
SOURCE_BLOB = "98fd7ed26d1491728ed6c5f454829889eafa3f2b"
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
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch02_20261202.json", "2046261f382f1d87eb74e3c19b2277f155699cc9"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch03_20261202.json", "c46fc3b3a3ceed0c786025a2cedd7ef409e79653"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch04_20261203.json", "1a2f73c992103ce414a2f38c08bffad48a762bb1"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch05_20261203.json", "f48899ee430319a3b1c1a0568138efc539235cfd"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch06_20261203.json", "932a62b319b16f36396de8d79ed15919f23fa1e9"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch07_20261203.json", "c954ba063a6cf201bb83291abd6d8ba96cef3b18"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch08_20261203.json", "d23cf52031788d71268065dd8cf43306b952ac2e"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch09_20261203.json", "82c60a649efec6c02350129e3e0f1708a879e2ff"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch10_20261203.json", "b92c4ff2af77bd838f8b0447d2c4c07a11088969"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch11_20261203.json", "4c2c5cf1b4936ba1df31487e1d57391f2cf4a475"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch12_20261203.json", "05d3413ab73bce5857603ab6fc69fe06777a16e7"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch13_20261203.json", "8175197e595bb03bd90331100461e8b34019c689"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch14_20261203.json", "46b815d88c22a6a3ee17585f2bfb05a8037036eb"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch15_20261203.json", "2e1b11a16d71661b3dc865dd6258a1374097f817"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch16_20261203.json", "ac4c34802921945aff9e953757135964c3bf73f2"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch17_20261203.json", "b12f5c056715b60b2a8d9ecb8547288909191303"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch18_20261203.json", "604ef5d20677c45dacb706d86950bb5b41d48681"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch19_20261203.json", "d96d66a3fabb12295ea5e294fe9aa7736df3a8e2"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch20_20261203.json", "8513d5d1b3c5b734d71efcfee4748a76869e0040"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch21_20261203.json", "4e89866ebc7a9a69925848c79dd983779583056f"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch22_20261203.json", "b4a956648fd819f24b3bbd1002b7488d9baf6525"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch23_20261203.json", "7368a45e756f6169b2fe49e0856c8b45417aea04"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch24_20261203.json", "4372da8d51d6160a3ed2964b7daa38ede3f9f4fe"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch25_20261203.json", "cb5ff06351d1cd82b7035cfa8b5bd226ccc2f0a0"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch26_20261203.json", "2a010c523c26e40829b1e2364425bbf4b4812422"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch27_20261203.json", "bb3b96c03cf578299b6f5b8a06408701cfe252cc"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch28_20261203.json", "4ea56624ab9357e96ee2ac89d003610697a2ea9e"),
        read_locked("kp2027_pendidikan_islam_y1_rph_rtl_batch29_20261203.json", "f36687f03e8e5ba924121b5e51ef0b750f31d50d"),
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
