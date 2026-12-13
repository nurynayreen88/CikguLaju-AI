"""Private Pendidikan Islam Jawi KSSRPK Year 4 candidate; off until explicitly enabled."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json,os
from time import monotonic
from pathlib import Path
from urllib.request import Request,build_opener
from zipfile import ZipFile
from flask import Blueprint, jsonify, request, send_file
from web.kp2027_math_canary_web import ORIGIN, debit_shared_trial
from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError, parse_teacher_fields
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup
from web_v1_sessions import verify_session_ticket

PREFIX="/api/pendidikan-khas/kssr/tahun-4/pendidikan-islam-jawi"
FLAG="CIKGULAJU_PPKI_KSSR_PI_T4_JAWI_READY"
PATH="cikgulaju-materials"
INDEX=Path(__file__).with_name("ppki_pi_t4_release_manifest.json")
CONTROL="ppki-pi-t4-jawi-v1-publication.json"
_control_cache=(0.0,None,None)

@lru_cache(maxsize=1)
def manifest_digest():
    return sha256(INDEX.read_bytes()).hexdigest()

def publication(cfg):
    """Read an owner-controlled selector in the same existing private bucket."""
    global _control_cache
    # Explicit veto for operators who already have this setting. No new variable is required.
    if os.getenv(FLAG) not in (None,"1"):
        return None
    try:
        base,key=_server_settings(cfg)
        now=monotonic()
        cache_until,cache_base,cached=_control_cache
        if cache_base==base and now<cache_until:
            return cached
        headers={"apikey":key,"Accept":"application/json","Cache-Control":"no-store"}
        if not key.startswith("sb_secret_"):
            headers["Authorization"]="Bearer "+key
        req=Request(f"{base}/storage/v1/object/authenticated/{PATH}/{CONTROL}",headers=headers)
        with build_opener(NoRedirects()).open(req,timeout=4) as response:
            raw=response.read(513) if response.status==200 else b""
        if not 0<len(raw)<=512:
            raise ValueError("Invalid publication selector length")
        doc=json.loads(raw)
        if type(doc) is not dict or doc.get("manifest_sha256")!=manifest_digest():
            raise ValueError("Wrong publication edition")
        mode=doc.get("mode")
        if mode=="live" and set(doc)=={"manifest_sha256","mode"}:
            selection=(mode,None)
        elif (mode=="preview" and set(doc)=={"manifest_sha256","mode","reviewer_id"}
              and type(doc["reviewer_id"]) is int and 0<doc["reviewer_id"]<2**63):
            selection=(mode,doc["reviewer_id"])
        else:
            raise ValueError("Invalid publication selector")
    except Exception:
        selection=None
    if "base" in locals():
        _control_cache=(monotonic()+5,base,selection)
    return selection
MIME={"docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","pdf":"application/pdf"}

@lru_cache(maxsize=1)
def inventory():
    doc=json.loads(INDEX.read_bytes())
    if (doc["version"]!="v1" or len(doc["items"])!=39 or len(doc["files"])!=88
            or [x["id"] for x in doc["items"]]!=list(range(1,40))
            or set(doc["shards"])!={"rph","support"}):
        raise ValueError("Invalid PI year 4 release catalogue")
    return doc

@lru_cache(maxsize=2)
def archive(shard):
    cfg=_config()
    base,key=_server_settings(cfg)
    meta=inventory()["shards"][shard]
    headers={"apikey":key,"Accept":"application/zip","Cache-Control":"no-store"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"]="Bearer "+key
    r=Request(f"{base}/storage/v1/object/authenticated/{PATH}/{meta['name']}",headers=headers,method="GET")
    with build_opener(NoRedirects()).open(r,timeout=8) as response:
        if response.status!=200:
            raise ValueError("Private RPH storage not available")
        data=response.read(meta["bytes"]+1)
    if len(data)!=meta["bytes"] or sha256(data).hexdigest()!=meta["sha256"]:
        raise ValueError("Release data changed")
    return data

def exact_content(path):
    spec=inventory()["files"][path]
    with ZipFile(BytesIO(archive(spec["shard"]))) as z:
        info=z.getinfo(path)
        if info.file_size!=spec["bytes"] or not (8000 <= info.file_size <= 2_000_000):
            raise ValueError("Size mismatch")
        with z.open(info) as f:
            b=f.read(spec["bytes"]+1)
    if len(b)!=spec["bytes"] or sha256(b).hexdigest()!=spec["sha256"]:
        raise ValueError("Document changed")
    return b,spec["sha256"]

def create_blueprint():
    bp=Blueprint("ppki_pi_t4_release",__name__)
    @bp.after_request
    def safe(r):
        r.headers["Cache-Control"]="no-store, private"
        r.headers["X-Content-Type-Options"]="nosniff"
        r.headers["Vary"]="Cookie"
        return r

    def err(s,code):return jsonify(error=s),code
    def access():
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
            mode=publication(cfg)
            if mode is None or (mode[0]=="preview" and (mode[1]!=uid or not has_active_paid_access(account))):
                return None,None,err("Bahan belum diterbitkan.",404)
        except Exception:
            return None,None,err("Semakan akses belum tersedia.",503)
        return cfg,account,None

    def send(path,fmt,data,digest):
        response=send_file(BytesIO(data),mimetype=MIME[fmt],as_attachment=True,
               download_name=("RPH-Pendidikan-Islam-PPKI-Tahun-4-Jawi-" + path.rsplit("/",1)[-1]),conditional=False)
        response.headers["X-CikguLaju-Source-SHA256"]=digest
        return response

    @bp.get(PREFIX+"/available")
    def available():
        _,account,denied=access()
        if denied is not None:return denied
        try:
            data=inventory()
        except Exception:return err("Bahan belum tersedia.",503)
        return jsonify(curriculum="kssr",stream="pendidikan-khas",year=4,subject="Pendidikan Islam",items=data["items"],support_paid=has_active_paid_access(account))

    @bp.get(PREFIX+"/support/<kind>/<asset>/<fmt>")
    def support(kind,asset,fmt):
        _,account,denied=access()
        if denied is not None:return denied
        if request.args or fmt not in MIME or kind not in ("rpt","bbm"):
            return err("Dokumen tidak tersedia.",404)
        paths={
            ("rpt","tahun-4"): "RPT/RPT-PI-PPKI-Tahun-4-96-Jam-Semakan-DSKP",
            ("bbm","bacaan-hafazan"): "BBM/BBM-Rekod-Bacaan-Hafazan-PI-PPKI-T4",
            ("bbm","rukun-solat"): "BBM/BBM-Rekod-PBD-13-Rukun-Solat",
            ("bbm","nama-rasul"): "BBM/BBM-Rekod-PBD-25-Nama-Rasul",
            ("bbm","situasi-hadas"): "BBM/BBM-Situasi-Rekaan-Hadas",
        }
        stem=paths.get((kind,asset))
        if not stem:return err("Dokumen tidak tersedia.",404)
        if (kind=="bbm" or fmt=="docx") and not has_active_paid_access(account):
            return err("Akses berbayar diperlukan untuk bahan ini.",403)
        path=f"{stem}.{fmt}"
        try:data,digest=exact_content(path)
        except Exception:return err("Dokumen belum tersedia.",503)
        res=send_file(BytesIO(data),mimetype=MIME[fmt],as_attachment=True,
                      download_name=path.rsplit("/",1)[-1],conditional=False)
        res.headers["X-CikguLaju-Source-SHA256"]=digest
        return res

    @bp.post(PREFIX+"/rph")
    def rph():
        cfg,account,denied=access()
        if denied is not None:return denied
        if request.headers.get("Origin")!=ORIGIN:return err("Buka CikguLaju untuk memuat turun.",403)
        if not request.is_json or not 0<(request.content_length or 0)<=4096:return err("Pilihan tidak sah.",400)
        object_=request.get_json(silent=True)
        if not isinstance(object_,dict) or not {"lesson","format"}<=object_.keys() or set(object_)-({"lesson","format"}|EXTRA_FIELDS):return err("Pilihan tidak sah.",400)
        n,fmt=object_["lesson"],object_["format"]
        if type(n) is not int or not 1<=n<=39 or not isinstance(fmt,str) or fmt not in MIME:return err("RPH tidak tersedia.",404)
        try:
            fields=parse_teacher_fields({k:v for k,v in object_.items() if k in EXTRA_FIELDS})
        except TeacherFieldError as exc:
            return err(str(exc),400)
        paid=has_active_paid_access(account)
        if not paid:
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:return err("Baki janaan tidak dapat disahkan.",503)
            if remaining==0:return err("10 janaan percuma telah habis.",403)
        try:
            folder="Word" if fmt=="docx" else "PDF"
            path=f"{folder}/{n:03d}.{fmt}"
            tailored=any(fields[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:","_reflection"))
            if not tailored:
                data,digest=exact_content(path)
            else:
                from web.ppki_pi_t3_teacher_fields import fill_word
                original,digest=exact_content(f"Word/{n:03d}.docx")
                data=fill_word(original,fields)
                if fmt=="pdf":
                    from web.ppki_pi_t3_teacher_fields import checked_pdf
                    data=checked_pdf(data,fields)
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
