"""Exact selection and immutable release pins shared by the private Drive relay and Web client."""
import hashlib
import hmac
import json
import re
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO

FIELDS = ("curriculum", "year", "subject", "unit", "lesson", "group", "component", "theme", "topic", "variant", "school", "duration", "catalog_mode")
FORMATS = {"word": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
           "pdf": "application/pdf"}
MAX_FILE = 15 * 1024 * 1024
HEX = re.compile(r"[0-9a-f]{64}\Z")
DRIVE_ID = re.compile(r"[A-Za-z0-9_-]{10,128}\Z")
REVIEW = frozenset(("academic", "visual", "source", "private_storage", "owner_approved"))
RELAY_KEY = Path("/etc/secrets/cikgulaju-rph-terbeza-drive-relay.key")

def selection(value):
    if not isinstance(value, dict) or set(value) != set(FIELDS):
        raise ValueError("selection")
    if any(not isinstance(v, str) or len(v) > 300 or any(ord(c) < 32 or ord(c)==127 for c in v)
           for v in value.values()):
        raise ValueError("selection value")
    if (value["curriculum"] not in ("kssr", "kp2027", "ppki", "ppki_kp2027")
            or value["year"] not in ("1","2","3","4","5","6")
            or not all(value[k] for k in ("subject", "lesson"))
            or (not value["unit"] and not (value["curriculum"]=="kp2027" and value["subject"] in ("BM_SK_KP2027","PJ_KP2027")))
            or value["group"] not in ("","A","B")):
        raise ValueError("selection identity")
    return {k: value[k] for k in FIELDS}

def identity(value):
    return tuple(selection(value)[k] for k in FIELDS)

def pin(value, *, private=False):
    required={"size","sha256"} | ({"drive_id"} if private else set())
    if not isinstance(value,dict) or set(value)!=required:
        raise ValueError("file pin")
    if type(value["size"]) is not int or not 1000<=value["size"]<=MAX_FILE:
        raise ValueError("file size")
    if not isinstance(value["sha256"],str) or not HEX.fullmatch(value["sha256"]):
        raise ValueError("file hash")
    if private and (not isinstance(value["drive_id"],str) or not DRIVE_ID.fullmatch(value["drive_id"])):
        raise ValueError("drive identity")
    return dict(value)

def release_id_for(selected, files):
    return hashlib.sha256(json.dumps({"selection":selection(selected),"files":files},
        sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")).hexdigest()

def load_catalog(path):
    with Path(path).open("rb") as handle:
        raw=handle.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:
        raise ValueError("catalog bound")
    data=json.loads(raw)
    if not isinstance(data,dict) or set(data)!={"schema","entries"} or type(data["schema"]) is not int or data["schema"]!=1 or not isinstance(data["entries"],list):
        raise ValueError("catalog")
    result={}
    releases=set()
    for entry in data["entries"]:
        if not isinstance(entry,dict):
            raise ValueError("entry")
        # Neither DRAF/HOLD nor unknown states are publication authority.
        if entry.get("status")!="READY":
            continue
        if set(entry)!={"selection","status","review","release_id","files"}:
            raise ValueError("entry shape")
        review=entry["review"]
        if not isinstance(review,dict) or set(review)!=REVIEW or not all(v is True for v in review.values()):
            continue
        key=identity(entry["selection"])
        rid=entry["release_id"]
        if not isinstance(rid,str) or not HEX.fullmatch(rid) or key in result or rid in releases:
            raise ValueError("ambiguous release")
        files=entry["files"]
        if not isinstance(files,dict) or set(files)!=set(FORMATS):
            raise ValueError("paired formats required")
        files={f:pin(files[f],private=True) for f in FORMATS}
        if not hmac.compare_digest(rid,release_id_for(entry["selection"],files)):
            raise ValueError("release identity mismatch")
        if files["word"]["drive_id"]==files["pdf"]["drive_id"]:
            raise ValueError("same drive object")
        result[key]={"selection":selection(entry["selection"]),"release_id":rid,"files":files}
        releases.add(rid)
    return result

def public_entry(entry):
    return {"selection":entry["selection"],"release_id":entry["release_id"],"status":"READY",
            "files":{f:{k:v for k,v in entry["files"][f].items() if k in ("size","sha256")}
                     for f in FORMATS}}

def verify_public(value, expected):
    if (not isinstance(value,dict) or set(value)!={"selection","release_id","status","files"}
            or value["status"]!="READY" or selection(value["selection"])!=selection(expected)
            or not isinstance(value["release_id"],str) or not HEX.fullmatch(value["release_id"])
            or not isinstance(value["files"],dict) or set(value["files"])!=set(FORMATS)):
        raise ValueError("release response")
    return {"selection":selection(expected),"status":"READY","release_id":value["release_id"],
            "files":{f:pin(value["files"][f]) for f in FORMATS}}

def checked_bytes(data, fmt, expected):
    if not isinstance(data,bytes) or len(data)!=expected["size"] or not hmac.compare_digest(hashlib.sha256(data).hexdigest(),expected["sha256"]):
        raise ValueError("file integrity")
    if fmt=="word":
        with ZipFile(BytesIO(data)) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or not {"[Content_Types].xml","word/document.xml"}.issubset(names):
                raise ValueError("word identity")
    elif fmt=="pdf":
        if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
            raise ValueError("pdf identity")
    else:
        raise ValueError("format")
    return data

def key_bytes(path=RELAY_KEY):
    with Path(path).open("rb") as handle:
        key=handle.read(128).strip()
    if not re.fullmatch(rb"[0-9a-f]{64}",key):
        raise ValueError("separate relay key missing")
    return key.decode("ascii")
