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

from flask import abort, request, send_file

from tools.import_materials_universal import BUCKET

PREFIX = "/transisi-tahun-1/sk-133"
MANIFEST = Path(__file__).resolve().parents[1] / "config/transisi_sk_133_release.json"
SHEET_MANIFEST = MANIFEST.with_name("transisi_sk_133_lembaran.json")
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PDF = "application/pdf"
LABELS = [
    ("word", "Semua RPH Word (ZIP)"), ("pdf", "Semua RPH PDF"),
    ("panduan", "Panduan guru Word"),
    ("kertas", "Kertas kerja Word"), ("bbm", "BBM cetak PDF"),
]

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

def published():
    return _published(int(monotonic() // 30))

def panel(preview=False):
    prefix="?edisi=semakan" if preview else ""
    return {
        "edition":"sk-133","menu":"/menu/transisi-tahun-1","preview":preview,
        "rows":manifest()["rows"],"download":PREFIX+"/pdp/",
        "resources":[[label,PREFIX+"/bahan/"+key+prefix] for key,label in LABELS]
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

def _read_member(name, limit=7_000_000, archive=None):
    with ZipFile(BytesIO(_pack() if archive is None else archive)) as z:
        item=z.getinfo(name)
        if not 1000 <= item.file_size <= limit:
            raise ValueError("Invalid member length")
        return z.read(item)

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

    @bp.get(PREFIX+"/pdp/<key>/<fmt>")
    def sk133_pdp(key,fmt):
        gate()
        row = next((r for r in manifest()["rows"] if r["id"] == key), None)
        if fmt not in ("word", "pdf", "lembaran") or row is None:
            abort(404)
        if fmt == "lembaran":
            try:
                leaf = _read_member(key+".pdf", 5_000_000, _sheet_pack(row["week"]))
            except Exception:
                abort(503,"Lembaran PdP belum dapat dimuat turun.")
            return deliver(leaf, "Lembaran-Transisi-SK-"+key+".pdf", PDF)
        name=key+(".docx" if fmt=="word" else ".pdf")
        try:
            data=_read_member(name,1_000_000)
        except Exception:
            abort(503,"RPH Transisi belum dapat dimuat turun.")
        return deliver(data,"RPH-Transisi-SK-"+name,WORD if fmt=="word" else PDF)

    @bp.get(PREFIX+"/bahan/<key>")
    def sk133_resource(key):
        gate()
        items=manifest()["resources"]
        if key not in items:
            abort(404)
        try:
            item=items[key]
            data=_read_member(item["name"])
        except Exception:
            abort(503,"Bahan Transisi belum dapat dimuat turun.")
        return deliver(data,item["name"],item["mime"])

