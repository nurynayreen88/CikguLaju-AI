"""Authenticated delivery of the six approved Year 1 transition resources."""
import hashlib
import io
import json
import os
from pathlib import Path

from flask import jsonify, send_file
from tools.import_materials_universal import BUCKET, MIME, PrivateStorage
from web.english_rpt_2027_http import _account, _has_paid_access
from web.universal_material_catalog import is_visible
from web.universal_material_catalog_store import CatalogStore

MANIFEST = Path(__file__).resolve().parents[1] / "config" / "transisi_t1_2027_release.json"
ITEMS = json.loads(MANIFEST.read_text(encoding="utf-8"))["items"]
PREFIX = "/api/web/aktiviti-khas/transisi-2027"


def active_files(catalog):
    result = {}
    for item in ITEMS:
        key = item["key"]
        if not is_visible(catalog, key):
            return {}
        active = catalog["items"][key]["active"]
        expected = "materials-universal/v1/" + key + "/" + item["sha256"]
        if (active["path"], active["size"], active["sha256"]) != (
            expected, item["size"], item["sha256"]
        ):
            return {}
        group, fmt = key.split("/")[-2:]
        result[(group, fmt)] = (item, expected)
    return result


def serve(group=None, fmt=None):
    account, error = _account()
    if error is not None:
        return error
    if not _has_paid_access(account):
        return jsonify(error="Pakej penuh memerlukan akses Rakan Pembangun atau langganan aktif."), 403
    # Do not offer legacy aggregate files alongside the per-PdP publication.
    if os.environ.get("CIKGULAJU_TRANSISI_VARIASI_ENABLED") == "1":
        if group is None:
            return jsonify(available=False)
        return jsonify(error="Pilih satu PdP dalam menu Transisi Tahun 1."), 404
    if group == "latihan":
        return jsonify(error="Lembaran murid hanya dimuat turun mengikut PdP."), 404
    secret = os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    try:
        available = active_files(CatalogStore(secret).load())
        if group is None:
            return jsonify(available=bool(available))
        if (group, fmt) not in available:
            return jsonify(error="Bahan belum tersedia."), 404
        item, path = available[group, fmt]
        body = PrivateStorage(secret).request(
            "/storage/v1/object/authenticated/" + BUCKET + "/" + path,
            limit=item["size"],
        )
        if len(body) != item["size"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
            raise ValueError("Material verification failed")
    except Exception:
        return jsonify(error="Bahan belum dapat dimuat turun. Sila cuba semula."), 503
    return send_file(io.BytesIO(body), mimetype=MIME[fmt], as_attachment=True,
                     download_name=item["member"], conditional=False)


def register(blueprint):
    blueprint.add_url_rule(PREFIX, "transisi_2027_inventory", serve)
    blueprint.add_url_rule(PREFIX + "/<group>/<fmt>", "transisi_2027_file", serve)


