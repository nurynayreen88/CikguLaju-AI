"""Read exactly one authorized Drive ZIP through the staging service account."""
import os
import re
import hashlib
import hmac
import json
from pathlib import Path
from threading import Lock

from flask import Blueprint, Response, request

bp=Blueprint("bright_drive_broker",__name__)
_READER=Path("/etc/secrets/cikgulaju-drive-reader.json")
_TOKEN="https://oauth2.googleapis.com/token"
_DRIVE="https://www.googleapis.com/drive/v3/files/"
_SIZE=25488299
_SHA="40c9dfc981b93ef603355a9c1db33b03af38ae6081e4172baf7a68c4eb7379b6"
_MAX=_SIZE+1
_lock=Lock()
_zip=None


def _archive():
    global _zip
    if _zip is not None:
        return _zip
    with _lock:
        if _zip is not None:
            return _zip
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        import requests
        name=os.environ["CIKGULAJU_BRIGHT_DRIVE_FILE"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{18,128}",name):raise ValueError("Invalid file ID")
        with _READER.open("rb") as key:
            data=key.read(16385)
        if not 1<=len(data)<=16384:raise ValueError("Invalid credential length")
        info=json.loads(data)
        if (info.get("type")!="service_account" or info.get("token_uri")!=_TOKEN
                or info.get("client_email")!=os.environ.get("CIKGULAJU_DRIVE_READER_EMAIL")
                or info.get("universe_domain","googleapis.com")!="googleapis.com"):
            raise ValueError("Invalid Drive reader")
        cred=service_account.Credentials.from_service_account_info(info,scopes=["https://www.googleapis.com/auth/drive.readonly"])
        transport=Request()
        def auth(url,method="GET",body=None,headers=None,**kwargs):
            if url!=_TOKEN or method!="POST":raise ValueError("Untrusted token endpoint")
            kwargs.update(timeout=6,allow_redirects=False)
            return transport(url,method=method,body=body,headers=headers,**kwargs)
        cred.refresh(auth)
        if not cred.valid:raise ValueError("Drive access unavailable")
        file=bytearray()
        sha=hashlib.sha256()
        with requests.get(_DRIVE+name,params={"alt":"media"},headers={
               "Authorization":"Bearer "+cred.token,"Accept-Encoding":"identity"},
               stream=True,timeout=(6,14),allow_redirects=False) as r:
            if r.status_code!=200:raise ValueError("Drive archive unavailable")
            for block in r.iter_content(262144):
                if len(block)+len(file)>_SIZE:raise ValueError("Unexpected archive size")
                file.extend(block)
                sha.update(block)
        if len(file)!=_SIZE or not hmac.compare_digest(sha.hexdigest(),_SHA):
            raise ValueError("Unexpected archive")
        _zip=bytes(file)
        return _zip


@bp.post("/internal/bright-minds-v4")
def payload():
    token=os.environ.get("CIKGULAJU_BRIGHT_DRIVE_RELAY_KEY","")
    got=request.headers.get("Authorization","")
    if (os.environ.get("RENDER_SERVICE_NAME")!="cikgulaju-web-v1-api-test"
            or not re.fullmatch(r"[a-f0-9]{64}",token)
            or not re.fullmatch(r"Bearer [a-f0-9]{64}",got)
            or not hmac.compare_digest(got[7:],token)
            or request.query_string or request.content_length not in (None,0)):
        return Response(status=404)
    try:
        body=_archive()
    except (ValueError,ImportError,OSError,RuntimeError,KeyError):
        return Response(status=503)
    return Response(body, mimetype="application/zip",headers={
        "Cache-Control":"private, no-store",
        "X-Content-Type-Options":"nosniff",
        "X-Robots-Tag":"noindex, nofollow",
    })
