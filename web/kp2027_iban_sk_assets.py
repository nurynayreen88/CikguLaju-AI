"""Manifest-pinned, server-only reader for the SK Iban DK-only bank."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from json import loads
from os import environ
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import BadZipFile, ZipFile

from web.kp2027_pj_private_web import _settings, _headers, NoRedirects

CODE = "iban_sk"
LABEL = "Bahasa Iban SK"
EDITION = "iban-sk-t1-kp2027-v9-dk-only"
TABLE = "kp2027_iban_sk_private_assets"
MANIFEST = loads(Path(__file__).with_name("kp2027_iban_sk_release.json").read_text(encoding="utf-8"))
FORMATS = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
           "pdf": "application/pdf"}
UNITS = {"1": "Mending", "2": "Bejaku", "3": "Macha", "4": "Nulis", "5": "Waris Pesaka Bansa Iban", "6": "Sistem Jaku"}
BATCHES = {f"batch-{b['batch']:02d}": b for b in MANIFEST["batches"]}
PINS = {**BATCHES, **{"rpt-" + k: v for k, v in MANIFEST["rpt"].items()}}
LESSONS = {i["no"]: i for i in MANIFEST["lessons"]}
if (MANIFEST["edition"] != EDITION or MANIFEST["batch_download_for_teachers"]
        or list(LESSONS) != list(range(1, 97)) or len(PINS) != 14):
    raise RuntimeError("Invalid approved Iban source manifest")

HOUSE_EDITION = "iban-sk-t1-kp2027-v10-dk-house"
HOUSE_TABLE = "kp2027_language_house_private_assets"
HOUSE_SWITCH = "CIKGULAJU_KP2027_IBAN_HOUSE_LAYOUT"
HOUSE_MANIFEST = loads(Path(__file__).with_name("kp2027_iban_sk_house_release.json").read_text(encoding="utf-8"))
HOUSE_LESSONS = {i["no"]: i for i in HOUSE_MANIFEST["lessons"]}
HOUSE_PINS = {f"batch-{b['batch']:02d}": b for b in HOUSE_MANIFEST["batches"]}
if (HOUSE_MANIFEST["edition"] != HOUSE_EDITION
        or HOUSE_MANIFEST["batch_download_for_teachers"]
        or tuple(HOUSE_LESSONS) != tuple(LESSONS)
        or HOUSE_PINS.keys() != BATCHES.keys()
        or HOUSE_MANIFEST["rpt"] != MANIFEST["rpt"]
        or any({k:v for k,v in i.items() if k != "formats"}
               != {k:v for k,v in LESSONS[n].items() if k != "formats"}
               for n,i in HOUSE_LESSONS.items())):
    raise RuntimeError("Invalid house layout manifest")


class Unavailable(ValueError):
    pass


def _rows(config, asset_id=None, opener=None, *, house=False):
    edition, table, pins = ((HOUSE_EDITION, HOUSE_TABLE, HOUSE_PINS) if house else (EDITION, TABLE, PINS))
    base, key = _settings(config)
    params = {"select": "asset_id,payload_bytes,payload_sha256",
              "edition": "eq." + edition, "approval_status": "eq.approved", "limit": "15"}
    limit = 8192
    if asset_id is not None:
        if asset_id not in pins:
            raise Unavailable("Unknown asset")
        params.update(asset_id="eq." + asset_id, limit="2")
        params["select"] += ",payload_b64"
        limit = 4 * ((pins[asset_id]["bytes"] + 2) // 3) + 4096
    url = base + "/rest/v1/" + table + "?" + urlencode(params)
    try:
        with (opener or build_opener(NoRedirects()).open)(
                Request(url, headers=_headers(key)), timeout=10) as response:
            if response.status != 200:
                raise Unavailable("Iban inventory not available")
            raw = response.read(limit + 1)
        if len(raw) > limit:
            raise Unavailable("Response exceeds pinned limit")
        rows = loads(raw)
        if not isinstance(rows, list):
            raise Unavailable("Unexpected inventory response")
        expected = {asset_id} if asset_id else set(pins)
        found = set()
        for row in rows:
            if not isinstance(row, dict):
                raise Unavailable("Invalid row")
            name = row.get("asset_id")
            if not isinstance(name, str) or name not in expected or name in found:
                raise Unavailable("Unexpected inventory key")
            found.add(name)
            pin = pins[name]
            if row.get("payload_bytes") != pin["bytes"] or row.get("payload_sha256") != pin["sha256"]:
                raise Unavailable("Inventory does not match release")
        if expected != found:
            raise Unavailable("Iban inventory not fully approved")
        return rows
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise Unavailable("Iban inventory not available") from exc


def ready(config, opener=None):
    try:
        return len(_rows(config, opener=opener)) == 14
    except (OSError, ValueError, TypeError):
        return False


def catalogue():
    return {"label": LABEL, "source": "Dokumen Kurikulum", "catalog_mode": "iban-sk-dk",
            "lessons": list(LESSONS),
            "items": [{"no": n, "unit": i["skill"], "tajuk": i["title"], "sp": i["sp"]}
                      for n, i in LESSONS.items()]}


def _verified(raw, pin, magic):
    if len(raw) != pin["bytes"] or sha256(raw).hexdigest() != pin["sha256"] or not raw.startswith(magic):
        raise Unavailable("File does not match approved source")
    return raw


def _get(config, name, magic, opener=None, *, house=False):
    pins = HOUSE_PINS if house else PINS
    row, = _rows(config, name, opener, house=house)
    try:
        encoded = row["payload_b64"]
        if not isinstance(encoded, str) or len(encoded) != 4 * ((pins[name]["bytes"] + 2) // 3):
            raise Unavailable("Unexpected payload size")
        raw = b64decode(encoded, validate=True)
        return _verified(raw, pins[name], magic)
    except (ValueError, TypeError, KeyError) as exc:
        raise Unavailable("File not available") from exc


def _signature(ext):
    return b"%PDF-" if ext == "pdf" else bytes.fromhex("504b0304")


def rph_document(config, lesson, ext, opener=None):
    if type(lesson) is not int or lesson not in LESSONS or ext not in FORMATS:
        raise Unavailable("Choose one lesson and one format")
    if environ.get(HOUSE_SWITCH) == "1":
        try:
            _rows(config, opener=opener, house=True)
            return _rph(config, HOUSE_LESSONS[lesson], ext, opener, house=True)
        except Unavailable:
            # Candidate inventory or pinned bytes are not fully available.
            # The prior approved RPH and RPT remain readable throughout rollout.
            pass
    return _rph(config, LESSONS[lesson], ext, opener)


def _rph(config, item, ext, opener, *, house=False):
    pin = item["formats"][ext]
    blob = _get(config, f"batch-{item['batch']:02d}", bytes.fromhex("504b0304"), opener, house=house)
    try:
        with ZipFile(BytesIO(blob)) as archive:
            info = archive.getinfo(pin["entry"])
            if info.file_size != pin["bytes"]:
                raise Unavailable("File size mismatch")
            with archive.open(info) as source:
                return _verified(source.read(pin["bytes"] + 1), pin, _signature(ext))
    except (BadZipFile, KeyError, OSError, RuntimeError) as exc:
        raise Unavailable("Could not verify lesson") from exc


def rpt_document(config, ext, opener=None):
    if ext not in FORMATS:
        raise Unavailable("Choose PDF or Word")
    return _get(config, "rpt-" + ext, _signature(ext), opener)
