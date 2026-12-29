"""Staging-only private delivery v1, separate from Bright Minds and Math canary.

Never log the private Drive map, access token, key JSON or server relay secret.
All actual Drive IDs are provided by an operator in a private runtime env map.
The map must cover exactly the pinned aliases, no caller-supplied Drive IDs.
"""
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
from tempfile import SpooledTemporaryFile
from threading import Lock
from time import monotonic

from flask import Blueprint, Response, request, send_file

from tools.drive_delivery_v1_pins import PINS

SERVICE="cikgulaju-web-v1-api-test"
FLAG="CIKGULAJU_DRIVE_DELIVERY_V1_ENABLED"
RELAY_KEY="CIKGULAJU_DRIVE_DELIVERY_V1_RELAY_KEY"
FILE_MAP="CIKGULAJU_DRIVE_DELIVERY_V1_FILE_IDS"
READER_EMAIL="CIKGULAJU_DRIVE_READER_EMAIL"
READER_PATH=Path("/etc/secrets/cikgulaju-drive-reader.json")
TOKEN_URL="https://oauth2.googleapis.com/token"
DRIVE_URL="https://www.googleapis.com/drive/v3/files/"
ROUTE="/internal/drive-delivery-v1/"
_HEX=re.compile(r"[a-f0-9]{64}\Z")
_FILE_ID=re.compile(r"[A-Za-z0-9_-]{18,128}\Z")
_lock=Lock()

class Unavailable(Exception):pass

@dataclass(frozen=True)
class Asset:
    alias:str
    drive_id:str
    size:int
    digest:str
    filename:str

def enabled(env=os.environ):
    return env.get("RENDER_SERVICE_NAME")==SERVICE and env.get(FLAG)=="1"

def asset_map(env=os.environ):
    raw=env.get(FILE_MAP,"")
    if not 1<=len(raw)<=4096:raise Unavailable()
    try:
        ids=json.loads(raw)
        if type(ids) is not dict or set(ids)!=set(PINS):raise ValueError()
        if any(type(i) is not str or not _FILE_ID.fullmatch(i) for i in ids.values()):raise ValueError()
        if len(set(ids.values()))!=len(PINS):raise ValueError()
        return {key:Asset(key,ids[key],p["bytes"],p["sha256"],p["filename"])
                for key,p in PINS.items()}
    except (ValueError,TypeError,KeyError) as exc:raise Unavailable() from None

def valid_relay(auth,env=os.environ):
    token=env.get(RELAY_KEY,"")
    return (enabled(env) and isinstance(token,str) and _HEX.fullmatch(token)
            and isinstance(auth,str) and auth.startswith("Bearer ")
            and _HEX.fullmatch(auth[7:]) and hmac.compare_digest(auth[7:],token))

def drive_blocks(asset,env=os.environ):
    """Reads from existing credential inside staging only; no key copied."""
    if not enabled(env):raise Unavailable()
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    import requests
    reader=env.get(READER_EMAIL,"")
    if not reader.endswith(".iam.gserviceaccount.com"):raise Unavailable()
    # Limit the secured credential file; do not serialize or display it.
    with READER_PATH.open("rb") as key:
        raw=key.read(16385)
    if not 1<=len(raw)<=16384:raise Unavailable()
    try:
        info=json.loads(raw)
        if (info.get("type")!="service_account" or info.get("client_email")!=reader
                or info.get("token_uri")!=TOKEN_URL or info.get("universe_domain","googleapis.com")!="googleapis.com"):
            raise Unavailable()
        cred=service_account.Credentials.from_service_account_info(info,scopes=["https://www.googleapis.com/auth/drive.readonly"])
        transport=Request()
        def auth(url,method="GET",body=None,headers=None,**kwargs):
            if url!=TOKEN_URL or method!="POST":raise Unavailable()
            kwargs.update(timeout=15,allow_redirects=False)
            return transport(url,method=method,body=body,headers=headers,**kwargs)
        cred.refresh(auth)
        if not cred.valid:raise Unavailable()
        deadline=monotonic()+95
        with requests.get(DRIVE_URL+asset.drive_id,params={"alt":"media"},headers={
                "Authorization":"Bearer "+cred.token,"Accept-Encoding":"identity"},
                stream=True,timeout=(12,25),allow_redirects=False) as resp:
            if resp.status_code!=200:raise Unavailable()
            length=resp.headers.get("Content-Length")
            if length and length!=str(asset.size):raise Unavailable()
            for block in resp.iter_content(262144):
                if not isinstance(block,bytes) or monotonic()>deadline:raise Unavailable()
                if block:yield block
    except Exception:raise Unavailable() from None

def verified_spool(asset,reader):
    f=SpooledTemporaryFile(max_size=1024*1024,mode="w+b")
    n=0;digest=sha256();deadline=monotonic()+120
    try:
        for block in reader(asset):
            if not isinstance(block,bytes) or monotonic()>deadline:raise Unavailable()
            n+=len(block)
            if n>asset.size:raise Unavailable()
            digest.update(block);f.write(block)
        if n!=asset.size or not hmac.compare_digest(digest.hexdigest(),asset.digest):raise Unavailable()
        f.seek(0);return f
    except Exception:
        f.close();raise Unavailable() from None

def install(app,env=os.environ,reader=None):
    if not enabled(env):return False
    bp=Blueprint("drive_delivery_v1_broker",__name__)
    source=reader or (lambda asset:drive_blocks(asset,env))
    @bp.post(ROUTE+"<alias>")
    def relay(alias):
        if (not valid_relay(request.headers.get("Authorization",""),env) or
            alias not in PINS or request.query_string or request.content_length not in (None,0)):
            return Response(status=404)
        if not _lock.acquire(blocking=False):
            return Response(status=503,headers={"Retry-After":"10"})
        try:
            asset=asset_map(env)[alias]
            spool=verified_spool(asset,source)
        except (Unavailable,KeyError,OSError,ValueError,TypeError):
            return Response(status=503,headers={"Retry-After":"15"})
        finally:
            _lock.release()
        response=send_file(spool,mimetype="application/zip",as_attachment=True,
                           download_name=asset.filename,conditional=False,etag=False)
        response.content_length=asset.size
        response.call_on_close(spool.close)
        response.headers.update({"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff",
                                 "X-Robots-Tag":"noindex, nofollow","Referrer-Policy":"no-referrer"})
        return response
    app.register_blueprint(bp)
    return True
