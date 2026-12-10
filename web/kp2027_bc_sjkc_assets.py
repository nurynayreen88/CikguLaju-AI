"""Manifest-pinned, server-only reader for the Bahasa Cina SJKC DK and textbook bank."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from json import loads
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import BadZipFile, ZipFile

from web.kp2027_pj_private_web import _settings, _headers, NoRedirects

CODE = "bc_sjkc"
LABEL = "Bahasa Cina SJKC"
EDITION = "bc-sjkc-t1-kp2027-dk-bt-199-v1"
TABLE = "kp2027_bc_sjkc_private_assets"
MANIFEST = loads(Path(__file__).with_name("kp2027_bc_sjkc_release.json").read_text(encoding="utf-8"))
FORMATS = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
           "pdf": "application/pdf"}
BATCHES = {f"batch-{b['batch']:02d}": b for b in MANIFEST["batches"]}
PINS = {**BATCHES, **{"rpt-" + k: v for k, v in MANIFEST["rpt"].items()}}
LESSONS = {i["no"]: i for i in MANIFEST["lessons"]}
if (MANIFEST["edition"] != EDITION or MANIFEST["batch_download_for_teachers"]
        or len(LESSONS) != 199 or len(MANIFEST["lessons"]) != 199
        or sorted(LESSONS) != list(LESSONS) or any(type(n) is not int or not 1 <= n <= 216 for n in LESSONS)
        or len({i["unit"] for i in LESSONS.values()}) != 21 or len(PINS) != 27):
    raise RuntimeError("Invalid approved Cina SJKC source manifest")


class Unavailable(ValueError):
    pass


def _rows(config, asset_id=None, opener=None, *, draft=False):
    base, key = _settings(config)
    params = {"select": "asset_id,payload_bytes,payload_sha256",
              "edition": "eq." + EDITION, "approval_status": "eq.draft" if draft else "eq.approved", "limit": "28"}
    limit = 8192
    if asset_id is not None:
        if asset_id not in PINS:
            raise Unavailable("Unknown asset")
        params.update(asset_id="eq." + asset_id, limit="2")
        params["select"] += ",payload_b64"
        limit = 4 * ((PINS[asset_id]["bytes"] + 2) // 3) + 4096
    url = base + "/rest/v1/" + TABLE + "?" + urlencode(params)
    try:
        with (opener or build_opener(NoRedirects()).open)(
                Request(url, headers=_headers(key)), timeout=10) as response:
            if response.status != 200:
                raise Unavailable("Cina SJKC inventory not available")
            raw = response.read(limit + 1)
        if len(raw) > limit:
            raise Unavailable("Response exceeds pinned limit")
        rows = loads(raw)
        if not isinstance(rows, list):
            raise Unavailable("Unexpected inventory response")
        expected = {asset_id} if asset_id else set(PINS)
        found = set()
        for row in rows:
            if not isinstance(row, dict):
                raise Unavailable("Invalid row")
            name = row.get("asset_id")
            if not isinstance(name, str) or name not in expected or name in found:
                raise Unavailable("Unexpected inventory key")
            found.add(name)
            pin = PINS[name]
            if row.get("payload_bytes") != pin["bytes"] or row.get("payload_sha256") != pin["sha256"]:
                raise Unavailable("Inventory does not match release")
        if expected != found:
            raise Unavailable("Cina SJKC inventory not fully approved")
        return rows
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise Unavailable("Cina SJKC inventory not available") from exc


def ready(config, opener=None):
    try:
        return len(_rows(config, opener=opener)) == 27
    except (OSError, ValueError, TypeError):
        return False


def catalogue():
    return {"label": LABEL, "source": MANIFEST["source"], "catalog_mode": "bc-sjkc-dk-bt",
            "lessons": list(LESSONS),
            "items": [{"no": n, "unit": i["unit"], "tajuk": i["title"], "sp": i["sp"].split(";")[0], "sp_all": i["sp"].split(";")}
                      for n, i in LESSONS.items()]}


def _verified(raw, pin, magic):
    if len(raw) != pin["bytes"] or sha256(raw).hexdigest() != pin["sha256"] or not raw.startswith(magic):
        raise Unavailable("File does not match approved source")
    return raw


def _get(config, name, magic, opener=None, *, draft=False):
    row, = _rows(config, name, opener, draft=draft)
    try:
        encoded = row["payload_b64"]
        if not isinstance(encoded, str) or len(encoded) != 4 * ((PINS[name]["bytes"] + 2) // 3):
            raise Unavailable("Unexpected payload size")
        raw = b64decode(encoded, validate=True)
        return _verified(raw, PINS[name], magic)
    except (ValueError, TypeError, KeyError) as exc:
        raise Unavailable("File not available") from exc


def _signature(ext):
    return b"%PDF-" if ext == "pdf" else bytes.fromhex("504b0304")


def rph_document(config, lesson, ext, opener=None, *, draft=False):
    if type(lesson) is not int or lesson not in LESSONS or ext not in FORMATS:
        raise Unavailable("Choose one lesson and one format")
    item = LESSONS[lesson]
    pin = item["formats"][ext]
    blob = _get(config, f"batch-{item['batch']:02d}", bytes.fromhex("504b0304"), opener, draft=draft)
    try:
        with ZipFile(BytesIO(blob)) as archive:
            info = archive.getinfo(pin["entry"])
            if info.file_size != pin["bytes"]:
                raise Unavailable("File size mismatch")
            with archive.open(info) as source:
                return _verified(source.read(pin["bytes"] + 1), pin, _signature(ext))
    except (BadZipFile, KeyError, OSError, RuntimeError) as exc:
        raise Unavailable("Could not verify lesson") from exc


def rpt_document(config, ext, opener=None, *, draft=False):
    if ext not in FORMATS:
        raise Unavailable("Choose PDF or Word")
    return _get(config, "rpt-" + ext, _signature(ext), opener, draft=draft)
