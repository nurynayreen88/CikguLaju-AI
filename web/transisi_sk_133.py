"""Immutable SK Transisi edition. Keep the previously published assets and routes."""
import hashlib
import json
import os
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from time import monotonic
from zipfile import ZipFile

from flask import abort, jsonify, request, send_file

from tools.import_materials_universal import BUCKET

PREFIX = "/transisi-tahun-1/sk-133"
MANIFEST = Path(__file__).resolve().parents[1] / "config/transisi_sk_133_release.json"
SHEET_MANIFEST = MANIFEST.with_name("transisi_sk_133_lembaran.json")
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF = "application/pdf"
SUPPORT_MANIFEST = MANIFEST.with_name("transisi_sk_133_bbm_pdp.json")
_V4_WEB = "transisi-sk-133-rph-bbm-house-v4.zip"
_V4_SHEETS = frozenset(("M1-BM-03", "M2-MT-01", "M2-PJ-02", "M3-BI-03", "M4-MT-02",
                        "M1-BA-01", "M2-BA-01", "M3-BA-01", "M4-BA-01"))
LABELS = [("kertas", "Kertas Kerja Word")]

@lru_cache(maxsize=1)
def manifest():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = data["rows"]
    assert data["release"] == "sk-133-20261213"
    assert len(rows) == 133 and len({r["id"] for r in rows}) == 133
    assert len({(r["week"], r["subject"], r["pdp"]) for r in rows}) == 133
    assert all(re.fullmatch(r"M[1-4]-[A-Z]{2}-0[1-9]",r["id"]) and 3<=r["page"]<=169 for r in rows)
    assert set(data["resources"]) == {"word", "pdf", "panduan", "kertas", "bbm"}
    return data

def _storage():
    from web.transisi_review_web import _storage as store
    return store(os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY",""))

def _read(name, limit):
    return _storage().request("/storage/v1/object/authenticated/" + BUCKET + "/" + name,limit=limit)

@lru_cache(maxsize=2)
def _published(slot):
    try:
        data=manifest()
        return json.loads(_read("transisi-sk-133-live.json",512)) == {
            "release":data["release"],"pack":data["pack"]["sha256"],"module":data["module"]["sha256"]}
    except Exception:
        return False

def word_download_name(row):
    subject = re.sub(r"[^\w]+", "-", row["subject"]).strip("-")
    return f"RPH-Transisi-SK-{subject}-{row['id']}.docx"


def published():
    return _published(int(monotonic() // 30))

def panel(preview=False):
    from web.transisi_zip_sales import partner_package_live
    prefix="?edisi=semakan" if preview else ""
    return {
        "edition":"sk-133","menu":"/menu/transisi-tahun-1","preview":preview,
        "rows":[{**row,"bbm":[[key,_support_index()["files"][key]["label"]]
                               for key in _support_index()["pdp"].get(row["id"],[])]}
                for row in manifest()["rows"]],"download":PREFIX+"/pdp/",
        "resources":[] if partner_package_live() else [[label,PREFIX+"/bahan/"+key+prefix] for key,label in LABELS],
        "zip_included_available":partner_package_live()
    }

def _verified(key):
    item=manifest()[key]
    body=_read(item["name"],item["bytes"])
    if len(body)!=item["bytes"] or hashlib.sha256(body).hexdigest()!=item["sha256"]:
        raise ValueError("Invalid Transisi release asset")
    return body

@lru_cache(maxsize=1)
def _pack():
    return _verified("pack")

@lru_cache(maxsize=1)
def _sheet_pins():
    pins = json.loads(SHEET_MANIFEST.read_text(encoding="utf-8"))
    if set(pins) != {"1","2","3","4"}:
        raise ValueError("Invalid worksheet manifest")
    for w, item in pins.items():
        if (item["name"] != f"transisi-sk-133-lembaran-m{w}.zip"
            or type(item["bytes"]) is not int or not 1_000_000 <= item["bytes"] <= 20_000_000
            or not re.fullmatch("[a-f0-9]{64}", item["sha256"])):
            raise ValueError("Invalid worksheet archive descriptor")
    return pins

@lru_cache(maxsize=1)
def _sheet_pack(week):
    item = _sheet_pins()[str(week)]
    body = _read(item["name"], item["bytes"])
    if len(body) != item["bytes"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
        raise ValueError("Invalid verified worksheets")
    return body

@lru_cache(maxsize=1)
def _house_pack(name,size,digest):
    data=_read(name,size)
    if len(data)!=size or hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError('Invalid RPH Transisi revised archive')
    return data

def _word_pdf_pack():
    from web.transisi_house_release import item
    spec=item('web')
    if spec:
        return _house_pack(spec['name'],spec['bytes'],spec['sha256'])
    return None

def _read_member(name, limit=7_000_000, archive=None):
    with ZipFile(BytesIO(_pack() if archive is None else archive)) as z:
        item=z.getinfo(name)
        if not 1000 <= item.file_size <= limit:
            raise ValueError("Invalid member length")
        return z.read(item)

def _v4_sheet(key, kind):
    if key not in _V4_SHEETS or kind not in ("lembaran", "panduan"):
        return None
    from web.transisi_house_release import item
    spec = item("web")
    if not spec or spec["name"] != _V4_WEB:
        return None
    return _read_member(f"{kind}/{key}.pdf", 5_000_000,
                        _house_pack(spec["name"], spec["bytes"], spec["sha256"]))

@lru_cache(maxsize=1)
def _support_index():
    data = json.loads(SUPPORT_MANIFEST.read_text(encoding="utf-8"))
    item = data["pack"]
    if (item["name"] != "transisi-sk-133-bbm-ikut-pdp.zip" or
        not 1_000_000 <= item["bytes"] <= 20_000_000 or
        not re.fullmatch("[a-f0-9]{64}",item["sha256"])):
        raise ValueError("Unexpected support package")
    files = data["files"]
    for key, spec in files.items():
        if (not re.fullmatch("[a-z-]{2,28}",key) or len(spec["label"])>100 or
            not 1000<=spec["bytes"]<=6_000_000 or not re.fullmatch("[a-f0-9]{64}",spec["sha256"])):
            raise ValueError("Unexpected support member")
    if any(k not in {r["id"] for r in manifest()["rows"]} or not set(keys)<=files.keys()
           for k, keys in data["pdp"].items()):
        raise ValueError("Invalid support mapping")
    return data

@lru_cache(maxsize=1)
def _support_pack():
    item = _support_index()["pack"]
    raw = _read(item["name"],item["bytes"])
    if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("Invalid support package")
    return raw

def register(bp,paid,admin):
    def gate():
        status=paid()
        if status!=200:
            abort(status)
        if request.args.get("edisi")=="semakan":
            status=admin()
            if status!=200:
                abort(status)
        elif not published():
            abort(404)
    def deliver(data,name,mime):
        return send_file(BytesIO(data),mimetype=mime,download_name=name,as_attachment=True,conditional=False)

    @bp.route(PREFIX+"/pdp/<key>/<fmt>", methods=["GET", "POST"])
    def sk133_pdp(key,fmt):
        gate()
        row = next((r for r in manifest()["rows"] if r["id"] == key), None)
        if fmt not in ("word", "pdf", "lembaran", "panduan") or row is None:
            abort(404)
        if request.method == "POST":
            if fmt not in ("word", "pdf"):
                abort(405)
            if request.headers.get("Origin") != "https://" + request.host:
                abort(403)
            if not request.is_json or request.content_length is None or not 0 < request.content_length <= 2048:
                abort(400)
            if request.args and request.args.to_dict(flat=False) != {"edisi": ["semakan"]}:
                abort(400)
            from web import transisi_teacher_fields as personal
            try:
                fields = personal.validate(request.get_json(silent=True))
            except ValueError as exc:
                return jsonify(error=str(exc)), 400
            if any(fields.values()):
                try:
                    raw = _read_member(key + ".docx", 1_000_000, _word_pdf_pack())
                    customized = personal.word(raw, fields)
                    if fmt == "pdf":
                        customized = personal.pdf(customized, fields)
                except Exception:
                    return jsonify(error="RPH dengan Maklumat Kelas belum dapat disediakan. Cuba Word atau cuba semula sebentar lagi."), 503
                extension, mime = ("docx", WORD) if fmt == "word" else ("pdf", PDF)
                title = word_download_name(row) if fmt == "word" else f"RPH-Transisi-SK-{key}.{extension}"
                resp = deliver(customized, title, mime)
                resp.headers.update({"Cache-Control": "private, no-store", "Vary": "Cookie"})
                return resp
        if fmt == "panduan":
            try:
                guide = _v4_sheet(key,"panduan") or _read_member("panduan/"+key+".pdf", 200_000, _support_pack())
            except Exception:
                abort(503,"Panduan guru belum dapat dimuat turun.")
            return deliver(guide, "Panduan-Guru-Transisi-"+key+".pdf", PDF)
        if fmt == "lembaran":
            try:
                leaf = _v4_sheet(key,"lembaran") or _read_member(key+".pdf", 5_000_000, _sheet_pack(row["week"]))
            except Exception:
                abort(503,"Lembaran PdP belum dapat dimuat turun.")
            return deliver(leaf, "Lembaran-Transisi-SK-"+key+".pdf", PDF)
        name=key+(".docx" if fmt=="word" else ".pdf")
        try:
            data=_read_member(name,1_000_000,_word_pdf_pack())
        except Exception:
            abort(503,"RPH Transisi belum dapat dimuat turun.")
        title = word_download_name(row) if fmt == "word" else "RPH-Transisi-SK-"+name
        return deliver(data,title,WORD if fmt=="word" else PDF)

    @bp.get(PREFIX+"/pdp/<key>/bbm/<asset>")
    def sk133_bbm(key,asset):
        gate()
        support = _support_index()
        if asset not in support["pdp"].get(key,[]):
            abort(404)
        item = support["files"][asset]
        try:
            pdf = _read_member(asset+".pdf", item["bytes"], _support_pack())
            if len(pdf) != item["bytes"] or hashlib.sha256(pdf).hexdigest() != item["sha256"]:
                raise ValueError("Unexpected PDF member")
        except Exception:
            abort(503,"BBM untuk PdP ini belum dapat dimuat turun.")
        return deliver(pdf, "BBM-Transisi-"+key+"-"+asset+".pdf", PDF)

    @bp.get(PREFIX+"/bahan/<key>")
    def sk133_resource(key):
        gate()
        items=manifest()["resources"]
        from web.transisi_zip_sales import partner_package_live
        if key != "kertas" or partner_package_live():
            abort(404)
        try:
            item=items[key]
            data=_read_member(item["name"])
        except Exception:
            abort(503,"Bahan Transisi belum dapat dimuat turun.")
        return deliver(data,item["name"],item["mime"])



