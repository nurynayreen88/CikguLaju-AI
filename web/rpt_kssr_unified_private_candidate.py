"""Private, opt-in KSSR release reader. No live route is changed by this module.
Use only after existing session/entitlement checks; fail closed on incomplete release.
"""
import os,json,re,hashlib
from urllib.request import Request,build_opener
from urllib.error import HTTPError,URLError
from zipfile import ZipFile,BadZipFile
from io import BytesIO
from pathlib import Path
from web.rpt_kssr_bm_private_storage import _server_settings, NoRedirects

PREFIX="rpt-premium/kssr-unified-2027"
BUCKET="cikgulaju-materials"
SCOPE={s:range(2,7) for s in ("bahasa_melayu","english","pendidikan_islam","bahasa_arab","matematik","sains","pendidikan_moral","pjpk","psv","muzik")}
SCOPE.update({"rbt":range(4,7),"sejarah":range(4,7)})
KEYS={f"{s}:{y}" for s,years in SCOPE.items() for y in years}
assert len(KEYS)==56
MIME={"docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","pdf":"application/pdf"}
class ReleaseUnavailable(Exception):pass
def digest(b):return hashlib.sha256(b).hexdigest()
def valid_sha(s):return isinstance(s,str) and re.fullmatch(r"[0-9a-f]{64}",s) is not None
def enabled():return os.environ.get("CIKGULAJU_RPT_KSSR_UNIFIED_PRIVATE")=="1"
def manifest(root,subject=None):
    if not enabled():return None
    # A subject is activated only with a complete, separately pinned manifest.
    # Legacy all-56 mode stays compatible when no subject-specific pin is set.
    pin=os.environ.get("CIKGULAJU_RPT_KSSR_UNIFIED_MANIFEST_SHA256")
    filename="manifest.json"
    expected=KEYS
    try:
        pins=json.loads(os.environ.get("CIKGULAJU_RPT_KSSR_SUBJECT_MANIFEST_PINS","{}"))
        if not isinstance(pins,dict) or any(s not in SCOPE or not valid_sha(v) for s,v in pins.items()):return None
        if subject is not None and subject in pins:
            pin=pins[subject]
            filename=subject+".json"
            expected={f"{subject}:{year}" for year in SCOPE[subject]}
        if not valid_sha(pin):return None
        path=Path(root)/"kssr_unified_private_2027"/filename
        if path.is_symlink() or path.stat().st_size>512000:return None
        raw=path.read_bytes()
        if digest(raw)!=pin:return None
        m=json.loads(raw)
        if m["status"]!="RELEASE_VERIFIED" or m["year"]!=2027 or m["groups"]!=["A","B"] or set(m["files"])!=expected:return None
        if filename!="manifest.json" and m.get("subject")!=subject:return None
        release=m["release_id"]
        if not isinstance(release,str) or not re.fullmatch(r"[a-z0-9-]{8,64}",release):return None
        for k,e in m["files"].items():
            if not valid_sha(e["source_sha256"]) or not valid_sha(e["cover_image_sha256"]):return None
            if e["academic_status"] not in ("DRAF","TERSEDIA"):return None
            s,y=k.split(":")
            for fmt in MIME:
                f=e[fmt]
                if f["path"]!=f"{release}/{s}/tahun_{y}.{fmt}" or not valid_sha(f["sha256"]):return None
                if type(f["bytes"]) is not int or not 8000<=f["bytes"]<=25*1024*1024:return None
        return m
    except (OSError,KeyError,TypeError,ValueError,AttributeError):return None

def entry(subject,year,source_sha256,*,root):
    if type(year) is not int or f"{subject}:{year}" not in KEYS:return None
    m=manifest(root,subject)
    if m is None:return None
    e=m["files"].get(f"{subject}:{year}")
    return e if e is not None and e["source_sha256"]==source_sha256 else None

def fetch(subject,year,fmt,source_sha256,account,config,*,root,opener=None):
    from web.english_rpt_2027_http import _has_paid_access
    if not account:raise PermissionError("Authenticated RPT only")
    if fmt=="docx" and not _has_paid_access(account):raise PermissionError("Paid RPT Word only")
    if fmt not in MIME:raise ReleaseUnavailable("Unknown format")
    e=entry(subject,year,source_sha256,root=root)
    if e is None:raise ReleaseUnavailable("Unverified or changed RPT source")
    return fetch_entry(e,fmt,account,config,opener=opener)

def fetch_entry(e,fmt,account,config,*,opener=None,internal_pdf_master=False):
    # Internal DOCX access is allowed only for a verified PDF request after
    # the route has authenticated the account; never expose it to free users.
    from web.english_rpt_2027_http import _has_paid_access
    if not account:raise PermissionError("Authenticated RPT only")
    if fmt=="docx" and not internal_pdf_master and not _has_paid_access(account):raise PermissionError("Paid RPT Word only")
    if fmt not in MIME:raise ReleaseUnavailable("Unknown format")
    f=e[fmt];base,key=_server_settings(config)
    headers={"apikey":key,"Accept":MIME[fmt],"Cache-Control":"no-store"}
    if not key.startswith("sb_secret_"):headers["Authorization"]="Bearer "+key
    req=Request(f"{base}/storage/v1/object/authenticated/{BUCKET}/{PREFIX}/{f['path']}",headers=headers,method="GET")
    try:
        with (opener or build_opener(NoRedirects()).open)(req,timeout=15) as r:
            if r.status!=200:raise ReleaseUnavailable("Private object unavailable")
            blob=r.read(f["bytes"]+1)
        if len(blob)!=f["bytes"] or digest(blob)!=f["sha256"]:raise ReleaseUnavailable("Private object hash mismatch")
        if fmt=="pdf":
            if not blob.startswith(b"%PDF-"):raise ReleaseUnavailable("Invalid PDF")
        else:
            with ZipFile(BytesIO(blob)) as z:
                if "word/document.xml" not in z.namelist():raise ReleaseUnavailable("Invalid DOCX")
        return blob,e
    except (HTTPError,URLError,OSError,ValueError,BadZipFile) as exc:
        raise ReleaseUnavailable("Private object read failed") from exc
