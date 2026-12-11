"""Isolated KP2027 PPKI Year 1 PI candidate; off until explicitly enabled."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json,os
from pathlib import Path
from urllib.request import Request,build_opener
from zipfile import ZipFile
from flask import Blueprint, jsonify, request, send_file
from web.kp2027_math_canary_web import ORIGIN, debit_shared_trial
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web.ppki_kp2027_teacher_fields import EXTRA_FIELDS, TeacherFieldError, fill_word, needs_fields, personalized_pair, validated_fields
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web_v1_sessions import verify_session_ticket

PREFIX="/api/pendidikan-khas/kp2027/tahun-1/pendidikan-islam"
FLAG="CIKGULAJU_PPKI_KP2027_PI_T1_READY"
PATH="cikgulaju-materials/pendidikan-islam-tahun-1/pendidikan-islam-tahun-1/pendidikan-islam-ppki-t1-reviewed.zip"
INDEX=Path(__file__).with_name("ppki_kp2027_pi_t1_manifest.json")
MIME={"docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","pdf":"application/pdf"}
RPT_STEM="RPT/RPT-Pendidikan-Islam-PPKI-Tahun-1-KP2027"

@lru_cache(maxsize=1)
def inventory():
    doc=json.loads(INDEX.read_bytes())
    assert len(doc["items"])==31 and len(doc["files"])==64
    assert [x["id"] for x in doc["items"]]==list(range(1,32))
    assert len({x["sp"] for x in doc["items"]})==31
    return doc

@lru_cache(maxsize=1)
def archive():
    cfg=_config()
    base,key=_server_settings(cfg)
    meta=inventory()["archive"]
    headers={"apikey":key,"Accept":"application/zip","Cache-Control":"no-store"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"]="Bearer "+key
    r=Request(f"{base}/storage/v1/object/authenticated/{PATH}",headers=headers,method="GET")
    with build_opener(NoRedirects()).open(r,timeout=18) as response:
        if response.status!=200:
            raise ValueError("Private RPH storage not available")
        data=response.read(meta["bytes"]+1)
    if len(data)!=meta["bytes"] or sha256(data).hexdigest()!=meta["sha256"]:
        raise ValueError("Release data changed")
    return data

def exact_content(path):
    spec=inventory()["files"][path]
    with ZipFile(BytesIO(archive())) as z:
        info=z.getinfo(path)
        if info.file_size!=spec["bytes"] or not (8000 <= info.file_size <= 2_000_000):
            raise ValueError("Size mismatch")
        with z.open(info) as f:
            b=f.read(spec["bytes"]+1)
    if len(b)!=spec["bytes"] or sha256(b).hexdigest()!=spec["sha256"]:
        raise ValueError("Document changed")
    return b,spec["sha256"]

def create_blueprint():
    bp=Blueprint("ppki_kp2027_pi_t1",__name__)
    @bp.after_request
    def safe(r):
        r.headers["Cache-Control"]="no-store, private"
        r.headers["X-Content-Type-Options"]="nosniff"
        r.headers["Vary"]="Cookie"
        return r

    def err(s,code):return jsonify(error=s),code
    def access():
        if os.getenv(FLAG,"1")!="1":
            return None,None,err("Bahan belum diterbitkan.",404)
        try:
            cfg=_config()
            if not cfg or cfg.get("account_backend")!="supabase":
                return None,None,err("Semakan akses belum tersedia.",503)
            uid=verify_session_ticket(request.cookies.get(COOKIE),cfg["CIKGULAJU_WEB_SESSION_SECRET"])
            if type(uid) is not int or uid<=0:
                return None,None,err("Sila log masuk.",401)
            account=_lookup(cfg,uid)
            if not isinstance(account,dict) or account.get("authenticated") is not True or account.get("telegram_user_id")!=uid:
                return None,None,err("Akaun belum disahkan.",403)
        except Exception:
            return None,None,err("Semakan akses belum tersedia.",503)
        return cfg,account,None

    def send(path,fmt,data,digest):
        response=send_file(BytesIO(data),mimetype=MIME[fmt],as_attachment=True,
               download_name=path.rsplit("/",1)[-1],conditional=False)
        response.headers["X-CikguLaju-Source-SHA256"]=digest
        return response

    @bp.get("/menu/pendidikan-khas/kp2027/tahun-1/pendidikan-islam")
    def page():
        _,_,denied=access()
        if denied is not None:return denied
        return send_file(Path(__file__).with_name("ppki_kp2027_pi_t1_picker.html"),mimetype="text/html")

    @bp.get("/assets/ppki-kp2027-pi-t1-picker.js")
    def script():
        if os.getenv(FLAG,"1")!="1":return err("Bahan belum diterbitkan.",404)
        return send_file(Path(__file__).with_name("ppki_kp2027_pi_t1_picker.js"),mimetype="text/javascript")

    @bp.get(PREFIX+"/available")
    def available():
        _,account,denied=access()
        if denied is not None:return denied
        try:
            data=inventory()
            archive()
        except Exception:return err("Bahan belum tersedia.",503)
        return jsonify(curriculum="kp2027",stream="pendidikan-khas",year=1,subject="Pendidikan Islam",
                       academic_status=data["academic_status"],items=data["items"],
                       rpt_pdf=True,rpt_word=has_active_paid_access(account))

    @bp.get(PREFIX+"/rpt.<fmt>")
    def rpt(fmt):
        _,account,denied=access()
        if denied is not None:return denied
        if fmt not in MIME:return err("Format tidak tersedia.",404)
        if fmt=="docx" and not has_active_paid_access(account):return err("Word untuk akaun berbayar.",403)
        p=RPT_STEM+"."+fmt
        try:data,digest=exact_content(p)
        except Exception:return err("RPT belum tersedia.",503)
        return send(p,fmt,data,digest)

    @bp.post(PREFIX+"/rph")
    def rph():
        cfg,account,denied=access()
        if denied is not None:return denied
        if request.headers.get("Origin")!=ORIGIN:return err("Buka CikguLaju untuk memuat turun.",403)
        if not request.is_json or not 0<(request.content_length or 0)<=8192:return err("Pilihan tidak sah.",400)
        object_=request.get_json(silent=True)
        if not isinstance(object_,dict) or set(object_)-EXTRA_FIELDS!={"lesson","format"}:return err("Pilihan tidak sah.",400)
        try:fields=validated_fields(object_)
        except TeacherFieldError as exc:return err(str(exc),400)
        n,fmt=object_["lesson"],object_["format"]
        if type(n) is not int or not 1<=n<=31 or not isinstance(fmt,str) or fmt not in MIME:return err("RPH tidak tersedia.",404)
        paid=has_active_paid_access(account)
        if not paid:
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:return err("Baki janaan tidak dapat disahkan.",503)
            if remaining==0:return err("10 janaan percuma telah habis.",403)
        try:
            row=inventory()["items"][n-1]
            folder="Word" if fmt=="docx" else "PDF"
            path=f"RPH/{folder}/RPH-PI-PPKI-T1-{n:02d}-SP-{row['sp']}.{fmt}"
            data,digest=exact_content(path)
            if needs_fields(fields):
                word_path=f"RPH/Word/RPH-PI-PPKI-T1-{n:02d}-SP-{row['sp']}.docx"
                word,_=exact_content(word_path)
                if fmt=="docx":
                    data,_=fill_word(word,fields,jawi=True)
                else:
                    _,data=personalized_pair(word,fields,jawi=True)
        except TeacherFieldError as exc:return err(str(exc),400)
        except Exception:return err("Fail belum tersedia. Kuota tidak ditolak.",503)
        if not paid:
            try:out=authorize_rendered_document(account,account["telegram_user_id"],data,
                    cfg["supabase_url"],cfg["supabase_key"],debit=debit_shared_trial)
            except Exception:return err("Baki janaan tidak dapat disahkan.",503)
            if not out["allowed"]:return err("Baki janaan telah habis.",403)
        res=send(path,fmt,data,digest)
        if not paid:res.headers["X-RPH-Trial-Remaining"]=str(out["remaining"])
        return res
    return bp
