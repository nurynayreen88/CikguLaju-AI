"""Read exactly one authorized Drive ZIP through the staging service account."""
import os
import re
import hashlib
import hmac
import json
import logging
from pathlib import Path
from threading import Lock, Thread
from tempfile import NamedTemporaryFile
from time import monotonic

from flask import Blueprint, Response, request

bp=Blueprint("bright_drive_broker",__name__)
_READER=Path("/etc/secrets/cikgulaju-drive-reader.json")
_TOKEN="https://oauth2.googleapis.com/token"
_DRIVE="https://www.googleapis.com/drive/v3/files/"
_SIZE=25488299
_SHA="40c9dfc981b93ef603355a9c1db33b03af38ae6081e4172baf7a68c4eb7379b6"
_MAX=_SIZE+1
_CACHE=Path('/tmp/cikgulaju-bright-minds-'+_SHA+'.zip')
_lock=Lock()
_zip=None
_log = logging.getLogger("gunicorn.error")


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
        if not re.fullmatch(r"[A-Za-z0-9_-]{18,128}",name):raise ValueError("invalid_file_pin")
        with _READER.open("rb") as key:
            data=key.read(16385)
        if not 1<=len(data)<=16384:raise ValueError("credential_length")
        info=json.loads(data)
        if (info.get("type")!="service_account" or info.get("token_uri")!=_TOKEN
                or info.get("client_email")!=os.environ.get("CIKGULAJU_DRIVE_READER_EMAIL")
                or info.get("universe_domain","googleapis.com")!="googleapis.com"):
            raise ValueError("credential_identity")
        cred=service_account.Credentials.from_service_account_info(info,scopes=["https://www.googleapis.com/auth/drive.readonly"])
        transport=Request()
        def auth(url,method="GET",body=None,headers=None,**kwargs):
            if url!=_TOKEN or method!="POST":raise ValueError("token_endpoint")
            kwargs.update(timeout=15,allow_redirects=False)
            return transport(url,method=method,body=body,headers=headers,**kwargs)
        try:
            cred.refresh(auth)
        except Exception as exc:
            _log.warning("BRIGHT_DRIVE_AUTH_FAIL reason=%s", type(exc).__name__)
            raise
        if not cred.valid:raise ValueError("no_reader_token")
        deadline=monotonic()+95
        file=bytearray()
        sha=hashlib.sha256()
        with requests.get(_DRIVE+name,params={"alt":"media"},headers={
               "Authorization":"Bearer "+cred.token,"Accept-Encoding":"identity"},
               stream=True,timeout=(12,35),allow_redirects=False) as r:
            if r.status_code!=200:
                _log.warning("BRIGHT_DRIVE_REJECTED upstream_status=%d", r.status_code)
                raise ValueError("upstream_status")
            for block in r.iter_content(262144):
                if monotonic()>deadline:
                    raise ValueError('time_bound')
                if len(block)+len(file)>_SIZE:raise ValueError("size_bound")
                file.extend(block)
                sha.update(block)
        if len(file)!=_SIZE or not hmac.compare_digest(sha.hexdigest(),_SHA):
            raise ValueError("digest_or_size")
        _zip=bytes(file)
        # The preload may run in the master while new workers are forked.
        # A private atomic cache makes the already-verified bytes available to them.
        part=None
        try:
            with NamedTemporaryFile(dir=_CACHE.parent,prefix="bright-drive-v4-",delete=False) as handle:
                part=Path(handle.name)
                handle.write(_zip)
            os.replace(part,_CACHE)
        finally:
            if part is not None:
                part.unlink(missing_ok=True)
        _log.info('BRIGHT_DRIVE_READY bytes=%d sha256_ok=1',len(_zip))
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
        body=_zip
        if body is None:
            if not _CACHE.is_file() or _CACHE.stat().st_size != _SIZE:
                return Response(status=503,headers={"Retry-After":"15"})
            with _CACHE.open("rb") as handle:
                body=handle.read(_MAX)
            if len(body)!=_SIZE or not hmac.compare_digest(hashlib.sha256(body).hexdigest(),_SHA):
                return Response(status=503)
    except Exception as exc:
        known={"invalid_file_pin","credential_length","credential_identity","token_endpoint","no_reader_token","upstream_status","size_bound","digest_or_size"}
        reason=exc.args[0] if type(exc) is ValueError and len(exc.args)==1 and isinstance(exc.args[0],str) and exc.args[0] in known else type(exc).__name__
        _log.warning("BRIGHT_DRIVE_UNAVAILABLE reason=%s", reason)
        return Response(status=503)
    return Response(body, mimetype="application/zip",headers={
        "Cache-Control":"private, no-store",
        "X-Content-Type-Options":"nosniff",
        "X-Robots-Tag":"noindex, nofollow",
    })


def _preload():
    for _attempt in range(2):
        try:
            if _archive() is not None:
                return
        except Exception as exc:
            safe={"invalid_file_pin","credential_length","credential_identity","token_endpoint","no_reader_token","upstream_status","size_bound","digest_or_size","time_bound"}
            reason=exc.args[0] if type(exc) is ValueError and len(exc.args)==1 and isinstance(exc.args[0],str) and exc.args[0] in safe else type(exc).__name__
            _log.warning("BRIGHT_DRIVE_PRELOAD_FAIL reason=%s", reason)
            from time import sleep
            sleep(4)


_preload_start_lock=Lock()
_preload_started=False


@bp.before_app_request
def _start_legacy_preload_after_fork():
    # Flask calls this in the serving WSGI worker, never at module import in
    # Gunicorn's master. Do not leave a parent thread holding a Python import lock.
    global _preload_started
    if (_preload_started
            or os.environ.get("RENDER_SERVICE_NAME")!="cikgulaju-web-v1-api-test"
            or not re.fullmatch(r"[a-f0-9]{64}",os.environ.get("CIKGULAJU_BRIGHT_DRIVE_RELAY_KEY",""))):
        return
    with _preload_start_lock:
        if _preload_started:
            return
        try:
            Thread(target=_preload,name="bright-minds-drive-preload",daemon=True).start()
        except RuntimeError:
            _log.warning("BRIGHT_DRIVE_PRELOAD_START_FAIL")
            return
        _preload_started=True

# Add only to existing tools/bright_drive_broker.py, no changes to historical alias.
import time as _sale_time
_SALE_DRIVE_ID="1TRJjaZkB2AVR91cMRngZlzfVaYo7yu6O"
_SALE_SIZE=12765240
_SALE_SHA="3e88571db9e8b8abc84a829e94865b2141961c81ff41b7eaaa20df53c4a4b15a"
_sale_lock=Lock()

def _sale_archive():
    # No persistent ZIP cache. Verify full bytes before sending.
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    import requests
    deadline=_sale_time.monotonic()+35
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
        if _sale_time.monotonic()>=deadline:raise ValueError("Timed out")
        kwargs.update(timeout=6,allow_redirects=False)
        return transport(url,method=method,body=body,headers=headers,**kwargs)
    cred.refresh(auth)
    if not cred.valid:raise ValueError("Drive access unavailable")
    file=bytearray()
    sha=hashlib.sha256()
    with requests.get(_DRIVE+_SALE_DRIVE_ID,params={"alt":"media"},headers={
           "Authorization":"Bearer "+cred.token,"Accept-Encoding":"identity"},
           stream=True,timeout=(6,10),allow_redirects=False) as r:
        if r.status_code!=200:raise ValueError("Drive archive unavailable")
        for block in r.iter_content(262144):
            if _sale_time.monotonic()>=deadline:raise ValueError("Timed out")
            if len(block)+len(file)>_SALE_SIZE:raise ValueError("Unexpected archive size")
            file.extend(block)
            sha.update(block)
    if len(file)!=_SALE_SIZE or not hmac.compare_digest(sha.hexdigest(),_SALE_SHA):
        raise ValueError("Unexpected archive")
    return bytes(file)

@bp.post("/internal/bright-minds-sale")
def sale_payload():
    # Separate route-specific secret, not the old relay secret. Fail closed by default.
    token=os.environ.get("CIKGULAJU_BRIGHT_SALE_RELAY_KEY","")
    got=request.headers.get("Authorization","")
    if (os.environ.get("RENDER_SERVICE_NAME")!="cikgulaju-web-v1-api-test"
            or os.environ.get("CIKGULAJU_BRIGHT_SALE_RELAY_ENABLED")!="yes"
            or not re.fullmatch(r"[a-f0-9]{64}",token)
            or not re.fullmatch(r"Bearer [a-f0-9]{64}",got)
            or not hmac.compare_digest(got[7:],token)
            or request.query_string or request.headers.get("Transfer-Encoding")
            or request.content_length not in (None,0)):
        return Response(status=404)
    if not _sale_lock.acquire(blocking=False):
        return Response(status=503,headers={"Retry-After":"20","Cache-Control":"private, no-store"})
    try:
        body=_sale_archive()
    except Exception:  # No credential details in error response; Google refresh errors also fail closed.
        return Response(status=503,headers={"Retry-After":"20","Cache-Control":"private, no-store"})
    finally:
        _sale_lock.release()
    return Response(body,mimetype="application/zip",headers={
        "Cache-Control":"private, no-store",
        "X-Archive-SHA256":_SALE_SHA,
        "X-Content-Type-Options":"nosniff",
        "X-Robots-Tag":"noindex, nofollow",
    })

# Flask 3.1 nests the private Rakan blueprint without changing the existing URL prefix.
from tools.rakan_rph_drive_broker import bp as _rakan_rph_bp
bp.register_blueprint(_rakan_rph_bp)
