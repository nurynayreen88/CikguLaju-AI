"""Versioned, private downloads for the KP2027 Special Education reference editions."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from datetime import datetime
import json
import os
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import Request, build_opener
from zipfile import ZipFile

from flask import Blueprint, jsonify, request, send_file
from web.kp2027_math_canary_web import ORIGIN, debit_shared_trial
from web.ppki_kp2027_teacher_fields import (
    DAYS, EXTRA_FIELDS, TeacherFieldError, fill_word, needs_fields,
    personalized_pair, validated_fields,
)
from web import ppki_pi_duration_release as pi_duration
from web import ppki_pm_release as pm_release
from web import ppki_pm_duration_release as pm_duration
from web import ppki_pm_house as pm_house
from web.rph_delivery_quota import authorize_rendered_document, has_active_paid_access
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings
from web_v1_sessions import verify_session_ticket
from web_v1_telegram_auth_routes import COOKIE, _config, _lookup

API = "/api/pendidikan-khas/kp2027/tahun-1/rujukan"
INDEX = Path(__file__).with_name("ppki_kp2027_reference_v1.json")
NOTE = "Rujukan sementara. Agihan waktu berpandukan pekeliling KPM; padanan kandungan dengan DK akhir BPK belum disahkan. Sesi SK sahaja dilabel berasingan."
MIME = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "pdf": "application/pdf"}
FLAG = "CIKGULAJU_PPKI_KP2027_REFERENCE_V1"
COUNTS = {"pendidikan-jasmani": 128, "alam-dan-manusia": 64, "pengurusan-kehidupan": 224, "matematik": 192, "bahasa-melayu": 320, "bahasa-inggeris": 160}


def enabled():
    return os.getenv(FLAG, "1") == "1"


@lru_cache(maxsize=1)
def catalog():
    data = json.loads(INDEX.read_bytes())
    if set(data) != set(COUNTS):
        raise ValueError("Wrong release subjects")
    for slug, count in COUNTS.items():
        x = data[slug]
        if [item["id"] for item in x["items"]] != list(range(1, count + 1)) or set(x["rpt"]) != set(MIME):
            raise ValueError("Incomplete release")
    return data


OPTIONAL = {pi_duration.SLUG: pi_duration, pm_release.SLUG: pm_release, pm_duration.SLUG: pm_duration}

def optional_catalog(slug):
    try:
        return OPTIONAL[slug].manifest()
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return None


def optional_pi():
    return optional_catalog(pi_duration.SLUG)


def all_catalogs():
    result = dict(catalog())
    for slug in OPTIONAL:
        row = optional_catalog(slug)
        if row is not None:
            result[slug] = row
    return result


def _approved_pi_pdf(word):
    import fitz
    from web import rpt_word_master_remote
    pdf = rpt_word_master_remote.convert(word, 1, timeout=26)
    with fitz.open(stream=pdf, filetype='pdf') as checked:
        if len(checked)!=1 or abs(checked[0].rect.width-595.28)>2 or abs(checked[0].rect.height-841.89)>2:
            raise TeacherFieldError("Maklumat PdP terlalu panjang untuk satu halaman A4.")
    return pdf


def _archive_index(slug):
    if slug in pm_house.SLUGS:
        return pm_house.index(slug)
    if slug == pm_duration.FAMILY_SLUG:
        return pm_duration.family_manifest()
    return all_catalogs()[slug]


@lru_cache(maxsize=2)
def archive_bytes(slug, which):
    index = _archive_index(slug)
    meta = index["archives"][which]
    base, key = _server_settings(_config())
    size = meta["bytes"]
    if not 0 < size <= 21_000_000:
        raise ValueError("Archive budget")
    path = quote(meta["name"], safe="")
    headers = {"apikey": key, "Accept": "application/zip", "Cache-Control": "no-store"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    url = f"{base}/storage/v1/object/authenticated/cikgulaju-materials/{path}"
    with build_opener(NoRedirects()).open(Request(url, headers=headers), timeout=22) as res:
        if res.status != 200:
            raise ValueError("Archive unavailable")
        data = res.read(size + 1)
    if len(data) != size or sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("Archive verification failed")
    return data


def member(slug, spec, fmt):
    ix, path = spec
    with ZipFile(BytesIO(archive_bytes(slug, ix))) as z:
        entry = z.getinfo(path)
        if not path.endswith("." + fmt) or not 8000 <= entry.file_size <= 2_000_000:
            raise ValueError("Member verification failed")
        data = z.read(entry)
    if slug in (pm_duration.SLUG, pm_duration.FAMILY_SLUG, *pm_house.SLUGS):
        index = _archive_index(slug)
        pin = index["archives"][ix]["members"][path]
        if len(data) != pin["bytes"] or sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError("Wrong PM asset")
    if not data.startswith(b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"):
        raise ValueError("Document format")
    return data, path.rsplit("/", 1)[-1]


def _format_bm_compact_header(doc, labels, values):
    """Convert the confirmed BM compact header, never lesson content or archive pins."""
    from copy import deepcopy
    from docx.shared import Pt
    from docx.enum.text import WD_TAB_ALIGNMENT

    cells = doc.tables[0].rows[0].cells
    if len(cells) != 2 or cells[0]._tc is cells[-1]._tc:
        return False
    left, right = cells
    if len(left.paragraphs) != 3 or len(right.paragraphs) != 3:
        return False
    subject_year, topic, duration_stream = [p.text.strip() for p in left.paragraphs]
    pairs = subject_year.split(" | ", 1)
    scope = duration_stream.split(" | ", 1)
    if (len(pairs) != 2 or pairs[0] != "Bahasa Melayu (Pendidikan Khas)"
            or pairs[1] != "Tahun 1" or len(scope) != 2 or not all((*scope,topic))
            or right.paragraphs[0].text.strip() != "Maklumat Kelas"):
        return False
    expected = [[*labels[:3]], [*labels[3:]]]
    for para, keys in zip(right.paragraphs[1:],expected,strict=True):
        if not re.fullmatch(r"\s+".join(re.escape(label)+r"\s*:\s*_{3,}" for label in keys),para.text.strip()):
            return False

    def recreate(cell, records, tab):
        old = list(cell.paragraphs)
        style = old[-1]._p.pPr
        for label,value,heading in records:
            new = cell.add_paragraph()
            if style is not None:
                new._p.insert(0,deepcopy(style))
            pf = new.paragraph_format
            pf.space_before = Pt(0)
            pf.space_after = Pt(1)
            pf.tab_stops.clear_all()
            if not heading:
                pf.tab_stops.add_tab_stop(Pt(tab), WD_TAB_ALIGNMENT.LEFT)
                pf.left_indent=Pt(tab+7)
                pf.first_line_indent=Pt(-(tab+7))
            left_run=new.add_run(label)
            left_run.font.name="Arial"
            left_run.font.size=Pt(9.5)
            left_run.bold=heading
            if not heading:
                value_run=new.add_run("\t:"+(" "+value if value else ""))
                value_run.font.name="Arial"
                value_run.font.size=Pt(9.5)
        for para in old:
            cell._tc.remove(para._p)

    recreate(left,[("Maklumat Subjek","",True),("Subjek",pairs[0],False),
                   ("Tahun","1",False),("Tajuk",topic,False),("Tempoh",scope[0],False),
                   ("Aliran",scope[1],False)],56)
    recreate(right,[("Maklumat Kelas","",True)]+[
        (label,val,False) for label,val in zip(("Kelas","Tarikh","Hari","Masa","Bil. Murid"),values,strict=True)
    ],65)
    return True


def fill_compact_word(source, values, *, english=False):
    from docx import Document

    doc = Document(BytesIO(source))
    box = doc.tables[0].cell(0, 1)
    heading, labels, heading_reflection = (
        ("Class information", ("Class", "Date", "Day", "Time", "Number of pupils"), "Reflection") if english else
        ("Maklumat Kelas", ("Kelas", "Tarikh", "Hari", "Masa", "Bil. murid"), "Refleksi")
    )
    if len(box.paragraphs) != 3 or box.paragraphs[0].text.strip() != heading:
        raise TeacherFieldError("Templat maklumat kelas tidak sepadan.")
    name,date,time,students = [values[k] for k in ("Kelas:", "Tarikh:", "Masa:", "Bil. Murid:")]
    day = ""
    if date:
        idx = datetime.strptime(date, "%d/%m/%Y").weekday()
        day = (("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday") if english else DAYS)[idx]
    fields = (name,date,day,time,students)
    aligned = not english and _format_bm_compact_header(doc,labels,fields)
    if not aligned:
        for p,keys in zip(box.paragraphs[1:], [list(zip(labels[:3], fields[:3])),list(zip(labels[3:], fields[3:]))]):
            original = p.text
            for label,value in keys:
                if value:
                    original, count = re.subn(re.escape(label)+r"(\s*:\s*)_{3,}",lambda m:label+m[1]+value,original)
                    if count != 1:
                        raise TeacherFieldError("Ruang maklumat kelas tidak sepadan.")
            p.runs[0].text = original
            for extra in p.runs[1:]:
                extra.text = ""
        if not english and not needs_fields(values):
            return source,[]
    if values["_reflection_mode"] == "manual":
        cells = [row.cells[1] for t in doc.tables for row in t.rows if len(row.cells)==2 and row.cells[0].text.strip()==heading_reflection]
        if len(cells) != 1:
            raise TeacherFieldError("Ruang refleksi tidak sepadan.")
        p = cells[0].paragraphs[0]
        p.runs[0].text = values["_reflection"]
        for extra in p.runs[1:]:
            extra.text = ""
        for extra in cells[0].paragraphs[1:]:
            extra._p.getparent().remove(extra._p)
    out=BytesIO()
    doc.save(out)
    return out.getvalue(), [x for x in [name,date,time,students,values["_reflection"]] if x]


def customize(slug, source, values, fmt):
    if slug not in ("bahasa-melayu", "bahasa-inggeris"):
        return fill_word(source, values)[0] if fmt=="docx" else personalized_pair(source, values)[1]
    word, expected = fill_compact_word(source, values, english=slug=="bahasa-inggeris")
    if fmt=="docx":
        return word
    if slug=="bahasa-melayu" and not needs_fields(values):
        return _cached_bm_blank_pdf(word)
    pdf = _compact_word_pdf(word)
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as pages:
        if len(pages)!=1 or abs(pages[0].rect.width-595.28)>2 or abs(pages[0].rect.height-841.89)>2:
            raise TeacherFieldError("Maklumat PdP terlalu panjang untuk satu halaman A4.")
        full = " ".join(pages[0].get_text().split())
        if any(" ".join(x.split()) not in full for x in expected if x.isascii()):
            raise TeacherFieldError("Maklumat PdP tidak lengkap dalam PDF.")
    return pdf



def _compact_word_pdf(word):
    from web import rpt_word_master_remote
    return rpt_word_master_remote.convert(word,1,timeout=26)


@lru_cache(maxsize=24)
def _cached_bm_blank_pdf(word):
    # Only the archived blank Word bytes reach this cache. Personal data never does.
    import fitz
    pdf = _compact_word_pdf(word)
    with fitz.open(stream=pdf,filetype="pdf") as pages:
        if len(pages)!=1 or abs(pages[0].rect.width-595.28)>2 or abs(pages[0].rect.height-841.89)>2:
            raise TeacherFieldError("Format RPH mestilah satu halaman A4.")
    return pdf


def rpt_entries(paid):
    if not enabled():
        return []
    rows=all_catalogs()
    rows.pop(pm_duration.SLUG, None)  # Existing PM RPT remains the single reference.
    for slug, release in OPTIONAL.items():
        if slug not in rows:
            continue
        try:
            state=release.publication(_config())
        except Exception:
            state=None
        if state is None or state[0]!="live":
            rows.pop(slug)
    return [{
        "code": x["code"].lower(), "label": x["label"], "years": [{
            "year": 1, "year_label": "Tahun 1 (KP2027)", "pdf_ready": True, "download_enabled": True,
            "docx_ready": bool(paid), "docx_download_enabled": bool(paid), "word_paid_only": True,
            "is_draft": True, "status": "RUJUKAN SEMENTARA",
            "note": pm_release.NOTE if x["code"]==pm_release.CODE else NOTE,
        }],
    } for x in rows.values()]


def create_blueprint():
    bp = Blueprint("ppki_kp2027_reference_v1",__name__)

    @bp.after_request
    def response_headers(res):
        res.headers["Cache-Control"]="no-store, private"
        res.headers["X-Content-Type-Options"]="nosniff"
        res.headers["Vary"]="Cookie"
        return res

    def err(msg,status):
        return jsonify(error=msg),status

    def authenticated_account():
        try:
            cfg = _config()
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

    def authorizes_optional(slug,cfg,account):
        mode=OPTIONAL[slug].publication(cfg)
        return bool(mode and (mode[0]=="live" or
            (mode[0]=="preview" and mode[1]==account["telegram_user_id"] and has_active_paid_access(account))))

    def access(slug):
        if not enabled() or (slug not in COUNTS and optional_catalog(slug) is None):
            return None,None,err("Bahan tidak tersedia.",404)
        cfg,account,denied=authenticated_account()
        if denied is not None:return cfg,account,denied
        try:
            if slug in OPTIONAL and not authorizes_optional(slug,cfg,account):
                return None,None,err("Bahan belum diterbitkan.",404)
        except Exception:
            return None,None,err("Semakan akses belum tersedia.",503)
        return cfg,account,None

    @bp.get(API+"/optional-subjects")
    def optional_subjects():
        if not enabled():
            return err("Bahan tidak tersedia.",404)
        cfg,account,denied=authenticated_account()
        if denied is not None:return denied
        def option(slug):
            row=optional_catalog(slug)
            if row is None:return None
            try:
                if not authorizes_optional(slug,cfg,account):return None
            except Exception:
                return None
            return {"code":row["code"],"label":row["label"],"count":len(row["items"])}
        # Only two approved editions are checked, independently, using one account read.
        with ThreadPoolExecutor(max_workers=2) as workers:
            choices=[row for row in workers.map(option,OPTIONAL) if row is not None]
        return jsonify(curriculum="kp2027",stream="pendidikan-khas",year=1,subjects=choices)

    def send(data,name,fmt):
        res=send_file(BytesIO(data),mimetype=MIME[fmt],as_attachment=True,download_name=name,conditional=False)
        res.headers["X-CikguLaju-Reference"]="sementara"
        res.headers["X-CikguLaju-Source-SHA256"]=sha256(data).hexdigest()
        return res

    @bp.get(API+"/<slug>/available")
    def available(slug):
        cfg,account,denied=access(slug)
        if denied is not None:return denied
        row=all_catalogs()[slug]
        family=slug==pm_duration.SLUG and pm_duration.family_enabled(cfg,account,has_active_paid_access(account))
        catalog_rows=row["items"]+pm_duration.family_manifest()["items"] if family else row["items"]
        extra={"duration_options":[30,60]} if slug in (pi_duration.SLUG,pm_duration.SLUG) else {}
        items=[OPTIONAL[slug].available_item(x) if slug in OPTIONAL else
               {k:x[k] for k in ("id","field","title","sp")} for x in catalog_rows]
        return jsonify(curriculum="kp2027",stream="pendidikan-khas",year=1,subject=row["label"],
            academic_status=("Rujukan sementara. Minggu 26–29 mengikuti padanan slaid penataran." if family else pm_duration.NOTE) if slug==pm_duration.SLUG else pm_release.NOTE if slug==pm_release.SLUG else NOTE,
            items=items, rpt_pdf=True,rpt_word=has_active_paid_access(account),**extra)

    @bp.get(API+"/<slug>/rpt.<fmt>")
    def rpt(slug,fmt):
        _,account,denied=access(slug)
        if denied is not None:return denied
        if fmt not in MIME:return err("Pilihan tidak sah.",404)
        if fmt=="docx" and not has_active_paid_access(account):
            return err("RPT Word untuk pengguna berbayar dan Rakan Pembangun aktif.",403)
        if slug==pm_duration.SLUG:
            slug=pm_release.SLUG
            _,account,denied=access(slug)
            if denied is not None:return denied
        try:
            data,name=member(slug,all_catalogs()[slug]["rpt"][fmt],fmt)
        except Exception:
            return err("Fail belum tersedia.",503)
        res=send(data,name,fmt)
        res.headers["X-RPT-Personalization-Allowed"]="0"
        return res

    @bp.post(API+"/<slug>/rph")
    def rph(slug):
        cfg,account,denied=access(slug)
        if denied is not None:return denied
        if request.headers.get("Origin")!=ORIGIN:return err("Buka CikguLaju untuk memuat turun.",403)
        if not request.is_json or not 0<(request.content_length or 0)<=8192:return err("Pilihan tidak sah.",400)
        val=request.get_json(silent=True)
        pi=slug==pi_duration.SLUG
        moral_flex=slug==pm_duration.SLUG
        options={"lesson","format","minutes","school_type"} if pi or moral_flex else {"lesson","format"}
        if not isinstance(val,dict) or set(val)-EXTRA_FIELDS!=options:
            return err("Pilihan tidak sah.",400)
        n,fmt=val["lesson"],val["format"]
        family=moral_flex and type(n) is int and n>168 and pm_duration.family_enabled(cfg,account,has_active_paid_access(account))
        count=(168+len(pm_duration.family_manifest()["items"])) if family else len(all_catalogs()[slug]["items"]) if slug in OPTIONAL else COUNTS[slug]
        if type(n) is not int or not 1<=n<=count or not isinstance(fmt,str) or fmt not in MIME:
            return err("RPH tidak tersedia.",404)
        try:
            fields=validated_fields(val)
        except TeacherFieldError as exc:return err(str(exc),400)
        paid=has_active_paid_access(account)
        if not paid:
            remaining=account.get("free_remaining")
            if type(remaining) is not int or not 0<=remaining<=10:return err("Baki janaan tidak dapat disahkan.",503)
            if remaining==0:return err("10 janaan percuma telah habis.",403)
        try:
            if pi:
                data,name=pi_duration.render(member,optional_pi(),val,fields,needs_fields,_approved_pi_pdf)
            elif moral_flex:
                data,name=pm_duration.render(member,val,fields,_approved_pi_pdf,family=family,
                    house=pm_house.enabled(cfg,account,paid))
            else:
                item=all_catalogs()[slug]["items"][n-1]
                data,name=member(slug,item[fmt],fmt)
                if needs_fields(fields):
                    source=data if fmt=="docx" else member(slug,item["docx"],"docx")[0]
                    data=customize(slug,source,fields,fmt)
                elif slug=="bahasa-melayu":
                    source=data if fmt=="docx" else member(slug,item["docx"],"docx")[0]
                    word,_=fill_compact_word(source,fields)
                    if word is not source:
                        data=word if fmt=="docx" else _cached_bm_blank_pdf(word)
        except (TeacherFieldError,pi_duration.InvalidSelection) as exc:return err(str(exc),400)
        except Exception:return err("Fail belum tersedia. Kuota tidak ditolak.",503)
        if not paid:
            try:out=authorize_rendered_document(account,account["telegram_user_id"],data,
                cfg["supabase_url"],cfg["supabase_key"],debit=debit_shared_trial)
            except Exception:return err("Baki janaan tidak dapat disahkan.",503)
            if not out["allowed"]:return err("Baki janaan telah habis.",403)
        res=send(data,name,fmt)
        if not paid:res.headers["X-RPH-Trial-Remaining"]=str(out["remaining"])
        return res
    return bp
