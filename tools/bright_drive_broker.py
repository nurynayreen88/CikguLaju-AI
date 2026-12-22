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

# Bright new-sale relay only; the historical and Rakan downloads are independent.
import time as _sale_time
_SALE_DRIVE_ID="1RbMLvUOyUMUQm6gPW_eo3d6Y_PP7bN9G"
_SALE_SIZE=8259286
_SALE_SHA="e28792e640c355d124ab2a4a9c5a5598742fd586e5a644d93b5cc92a4587b7dd"
_SALE_BUDGET=17.0
_SALE_CONNECT_TIMEOUT=3.0
_SALE_OAUTH_READ_TIMEOUT=6.0
_SALE_DRIVE_READ_TIMEOUT=8.0
_SALE_MIN_RETRY_BUDGET=10.0
_SALE_WARM_BUDGET=64.0
_SALE_WARM_DRIVE_READ_TIMEOUT=40.0
_SALE_WARM_TTL=300.0
_SALE_WARM_RETRY_AFTER=12
_SALE_WARM_FAILURE_BACKOFF=60.0
_sale_lock=Lock()
_sale_recent_verified=None  # Staging worker memory only; never written to disk.
_sale_warm_retry_at=0.0

def _sale_archive(trace=None,*,warming=False,archive_id=_SALE_DRIVE_ID,archive_size=_SALE_SIZE,archive_sha=_SALE_SHA):
    # On-demand only, after worker fork. No ZIP cache, partial response, or cross-scope credential.
    deadline=_sale_time.monotonic()+(_SALE_WARM_BUDGET if warming else _SALE_BUDGET)
    def phase(name,attempt=None):
        if trace is None:
            return
        trace["phase"]=name
        if attempt is not None:
            trace["attempts"]=attempt
    def remaining():
        budget=deadline-_sale_time.monotonic()
        if budget<=0:
            raise TimeoutError("sale archive deadline")
        return budget
    def timeouts(max_read):
        budget=remaining()
        if budget<1.0:
            raise TimeoutError("sale network budget")
        connect=min(_SALE_CONNECT_TIMEOUT,budget/3)
        return connect,min(max_read,budget-connect)
    phase("worker_import")
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    import requests
    phase("reader")
    with _READER.open("rb") as key:
        data=key.read(16385)
    if not 1<=len(data)<=16384:raise ValueError("Invalid credential length")
    info=json.loads(data)
    if (not isinstance(info,dict) or info.get("type")!="service_account" or info.get("token_uri")!=_TOKEN
            or info.get("client_email")!=os.environ.get("CIKGULAJU_DRIVE_READER_EMAIL")
            or info.get("universe_domain","googleapis.com")!="googleapis.com"):
        raise ValueError("Invalid Drive reader")
    cred=service_account.Credentials.from_service_account_info(info,scopes=["https://www.googleapis.com/auth/drive.readonly"])
    transport=Request()
    def auth(url,method="GET",body=None,headers=None,**kwargs):
        if url!=_TOKEN or method!="POST":raise ValueError("Untrusted token endpoint")
        kwargs.update(timeout=timeouts(_SALE_OAUTH_READ_TIMEOUT),allow_redirects=False)
        return transport(url,method=method,body=body,headers=headers,**kwargs)
    phase("oauth")
    cred.refresh(auth)
    if not cred.valid or not isinstance(cred.token,str) or not cred.token:
        raise ValueError("Drive access unavailable")
    file=bytearray()
    sha=hashlib.sha256()
    for attempt in ((1,) if warming else (1,2)):
        phase("drive_headers",attempt)
        try:
            response=requests.get(_DRIVE+archive_id,params={"alt":"media"},headers={
               "Authorization":"Bearer "+cred.token,"Accept-Encoding":"identity"},
               stream=True,timeout=timeouts(_SALE_WARM_DRIVE_READ_TIMEOUT if warming else _SALE_DRIVE_READ_TIMEOUT),allow_redirects=False)
        except (requests.exceptions.ConnectTimeout,requests.exceptions.ReadTimeout):
            # Retry only a quick opening failure, before exposing a Response or reading bytes.
            if warming or attempt!=1 or remaining()<_SALE_MIN_RETRY_BUDGET:
                raise
            continue
        with response as r:
            if r.status_code!=200 or r.headers.get("Content-Encoding","identity").lower()!="identity":
                raise ValueError("Drive archive unavailable")
            size=r.headers.get("Content-Length")
            if size is not None and size!=str(archive_size):
                raise ValueError("Unexpected upstream size")
            phase("drive_body")
            remaining()
            for block in r.iter_content(65536):
                remaining()
                if not isinstance(block,bytes) or len(block)+len(file)>archive_size:
                    raise ValueError("Unexpected archive size")
                if block:
                    file.extend(block)
                    sha.update(block)
                    if trace is not None:
                        trace["bytes"]=len(file)
        break
    phase("verify")
    remaining()
    if len(file)!=archive_size or not hmac.compare_digest(sha.hexdigest(),archive_sha):
        raise ValueError("Unexpected archive")
    return bytes(file)

def _sale_warm_enabled(env):
    return (env.get("RENDER_SERVICE_NAME")=="cikgulaju-web-v1-api-test"
            and env.get("CIKGULAJU_BRIGHT_SALE_EPHEMERAL_CACHE_ENABLED")=="yes")


def _sale_cached(now):
    value=_sale_recent_verified
    if value is None or now>=value[0]:
        return None
    return value[1]


def _sale_fill_staging_warm_once():
    # Exactly one authorized post-fork fill per worker. No Flask request context, retry timer or disk.
    global _sale_recent_verified,_sale_warm_retry_at
    trace={"phase":"start","bytes":0,"attempts":0}
    started=_sale_time.monotonic()
    try:
        body=_sale_archive(trace,warming=True)
        _sale_recent_verified=(_sale_time.monotonic()+_SALE_WARM_TTL,body)
        _sale_warm_retry_at=0.0
        _log.info("BRIGHT_SALE_WARM_READY elapsed_ms=%d bytes=%d drive_attempts=%d",
                  int((_sale_time.monotonic()-started)*1000),len(body),trace["attempts"])
    except Exception as exc:
        _sale_recent_verified=None
        _sale_warm_retry_at=_sale_time.monotonic()+_SALE_WARM_FAILURE_BACKOFF
        _log.warning("BRIGHT_SALE_WARM_UNAVAILABLE phase=%s elapsed_ms=%d bytes=%d drive_attempts=%d class=%s",
                     trace["phase"],int((_sale_time.monotonic()-started)*1000),trace["bytes"],trace["attempts"],type(exc).__name__)
    finally:
        _sale_lock.release()


def _sale_staging_warm_response():
    global _sale_recent_verified,_sale_warm_retry_at

    def pending(seconds):
        return Response(status=503,headers={"Retry-After":str(seconds),"Cache-Control":"private, no-store"})

    def available(body):
        _log.info("BRIGHT_SALE_WARM_HIT bytes=%d drive_attempts=0",len(body))
        return Response(body,mimetype="application/zip",headers={
            "Cache-Control":"private, no-store",
            "Content-Length":str(_SALE_SIZE),
            "X-Archive-SHA256":_SALE_SHA,
            "X-Content-Type-Options":"nosniff",
            "X-Robots-Tag":"noindex, nofollow",
        })

    body=_sale_cached(_sale_time.monotonic())
    if body is not None:
        return available(body)
    if not _sale_lock.acquire(blocking=False):
        return pending(_SALE_WARM_RETRY_AFTER)
    launched=False
    try:
        now=_sale_time.monotonic()
        body=_sale_cached(now)
        if body is not None:
            return available(body)
        _sale_recent_verified=None
        if now<_sale_warm_retry_at:
            return pending(max(1,int(_sale_warm_retry_at-now+.999)))
        try:
            Thread(target=_sale_fill_staging_warm_once,name="bright-minds-sale-warm",daemon=True).start()
            launched=True
        except RuntimeError:
            _sale_warm_retry_at=_sale_time.monotonic()+_SALE_WARM_FAILURE_BACKOFF
            _log.warning("BRIGHT_SALE_WARM_START_UNAVAILABLE")
            return pending(int(_SALE_WARM_FAILURE_BACKOFF))
        return pending(_SALE_WARM_RETRY_AFTER)
    finally:
        if not launched:
            _sale_lock.release()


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
    if _sale_warm_enabled(os.environ):
        return _sale_staging_warm_response()
    if not _sale_lock.acquire(blocking=False):
        return Response(status=503,headers={"Retry-After":"20","Cache-Control":"private, no-store"})
    trace={"phase":"start","bytes":0,"attempts":0}
    started=_sale_time.monotonic()
    try:
        body=_sale_archive(trace)
    except Exception as exc:
        _log.warning("BRIGHT_SALE_UNAVAILABLE phase=%s elapsed_ms=%d bytes=%d drive_attempts=%d class=%s",
                     trace["phase"],int((_sale_time.monotonic()-started)*1000),trace["bytes"],trace["attempts"],type(exc).__name__)
        return Response(status=503,headers={"Retry-After":"20","Cache-Control":"private, no-store"})
    finally:
        _sale_lock.release()
    _log.info("BRIGHT_SALE_READY elapsed_ms=%d bytes=%d drive_attempts=%d",
              int((_sale_time.monotonic()-started)*1000),len(body),trace["attempts"])
    return Response(body,mimetype="application/zip",headers={
        "Cache-Control":"private, no-store",
        "Content-Length":str(_SALE_SIZE),
        "X-Archive-SHA256":_SALE_SHA,
        "X-Content-Type-Options":"nosniff",
        "X-Robots-Tag":"noindex, nofollow",
    })


# An additive sale edition. Existing Bright orders keep their immutable route and archive.
_PRESERVED_DRIVE_ID="1IaQmfq5uB2kyaseAduEi16SAho_EmjWX"
_PRESERVED_SIZE=43417150
_PRESERVED_SHA="bc285d47907b0c4bec1254e7110b0017e2988831f75196dbc7d9b577dca9bbe5"
_preserved_lock=Lock()
_preserved_cache=None
_preserved_retry_at=0.0


def _preserved_fill():
    global _preserved_cache,_preserved_retry_at
    trace={"phase":"start","bytes":0,"attempts":0}
    try:
        body=_sale_archive(trace,warming=True,archive_id=_PRESERVED_DRIVE_ID,
                           archive_size=_PRESERVED_SIZE,archive_sha=_PRESERVED_SHA)
        _preserved_cache=(_sale_time.monotonic()+_SALE_WARM_TTL,body)
        _preserved_retry_at=0.0
        _log.info("BRIGHT_PRESERVED_WARM_READY bytes=%d",len(body))
    except Exception as exc:
        _preserved_cache=None
        _preserved_retry_at=_sale_time.monotonic()+_SALE_WARM_FAILURE_BACKOFF
        _log.warning("BRIGHT_PRESERVED_WARM_UNAVAILABLE phase=%s bytes=%d class=%s",
                     trace["phase"],trace["bytes"],type(exc).__name__)
    finally:
        _preserved_lock.release()


@bp.post("/internal/bright-minds-sale-preserved")
def preserved_sale_payload():
    # Same Bright sale reader authority, same private interaction; no URL input or order data.
    global _preserved_cache,_preserved_retry_at
    token=os.environ.get("CIKGULAJU_BRIGHT_SALE_RELAY_KEY","")
    got=request.headers.get("Authorization","")
    if (not _sale_warm_enabled(os.environ)
            or os.environ.get("CIKGULAJU_BRIGHT_SALE_RELAY_ENABLED")!="yes"
            or not re.fullmatch(r"[a-f0-9]{64}",token)
            or not re.fullmatch(r"Bearer [a-f0-9]{64}",got)
            or not hmac.compare_digest(got[7:],token)
            or request.query_string or request.headers.get("Transfer-Encoding")
            or request.content_length not in (None,0)):
        return Response(status=404)

    def pending(seconds):
        return Response(status=503,headers={"Retry-After":str(seconds),
                                           "Cache-Control":"private, no-store"})

    def available(body):
        return Response(body,mimetype="application/zip",headers={
            "Cache-Control":"private, no-store","Content-Length":str(_PRESERVED_SIZE),
            "X-Archive-SHA256":_PRESERVED_SHA,"X-Content-Type-Options":"nosniff",
            "X-Robots-Tag":"noindex, nofollow",
        })

    value=_preserved_cache
    if value and _sale_time.monotonic()<value[0]:
        return available(value[1])
    if not _preserved_lock.acquire(blocking=False):
        return pending(_SALE_WARM_RETRY_AFTER)
    launched=False
    try:
        now=_sale_time.monotonic()
        value=_preserved_cache
        if value and now<value[0]:
            return available(value[1])
        _preserved_cache=None
        if now<_preserved_retry_at:
            return pending(max(1,int(_preserved_retry_at-now+.999)))
        try:
            Thread(target=_preserved_fill,name="bright-sale-preserved-warm",daemon=True).start()
            launched=True
        except RuntimeError:
            _preserved_retry_at=_sale_time.monotonic()+_SALE_WARM_FAILURE_BACKOFF
            return pending(int(_SALE_WARM_FAILURE_BACKOFF))
        return pending(_SALE_WARM_RETRY_AFTER)
    finally:
        if not launched:
            _preserved_lock.release()


# Flask 3.1 nests the private Rakan blueprint without changing the existing URL prefix.
from tools.rakan_rph_drive_broker import bp as _rakan_rph_bp
bp.register_blueprint(_rakan_rph_bp)


# Exact title-only guide revision; retain both historical release routes.
_TITLEONLY_DRIVE_ID="15gnKMGYjCrIhH-6PhLlpEI6T680eLMzh"
_TITLEONLY_SIZE=42697028
_TITLEONLY_SHA="bd59a73235cf06c659ffd133bce87d4088cd74148d436b67b92c78a8c4161b3d"
_titleonly_lock=Lock()
_titleonly_cache=None
_titleonly_retry_at=0.0


def _titleonly_fill():
    global _titleonly_cache,_titleonly_retry_at
    trace={"phase":"start","bytes":0,"attempts":0}
    try:
        body=_sale_archive(trace,warming=True,archive_id=_TITLEONLY_DRIVE_ID,
                           archive_size=_TITLEONLY_SIZE,archive_sha=_TITLEONLY_SHA)
        _titleonly_cache=(_sale_time.monotonic()+_SALE_WARM_TTL,body)
        _titleonly_retry_at=0.0
        _log.info("BRIGHT_TITLEONLY_WARM_READY bytes=%d",len(body))
    except Exception as exc:
        _titleonly_cache=None
        _titleonly_retry_at=_sale_time.monotonic()+_SALE_WARM_FAILURE_BACKOFF
        _log.warning("BRIGHT_TITLEONLY_WARM_UNAVAILABLE phase=%s bytes=%d class=%s",
                     trace["phase"],trace["bytes"],type(exc).__name__)
    finally:
        _titleonly_lock.release()


@bp.post("/internal/bright-minds-sale-titleonly")
def titleonly_sale_payload():
    # Same Bright sale reader authority, same private interaction; no URL input or order data.
    global _titleonly_cache,_titleonly_retry_at
    token=os.environ.get("CIKGULAJU_BRIGHT_SALE_RELAY_KEY","")
    got=request.headers.get("Authorization","")
    if (not _sale_warm_enabled(os.environ)
            or os.environ.get("CIKGULAJU_BRIGHT_SALE_RELAY_ENABLED")!="yes"
            or not re.fullmatch(r"[a-f0-9]{64}",token)
            or not re.fullmatch(r"Bearer [a-f0-9]{64}",got)
            or not hmac.compare_digest(got[7:],token)
            or request.query_string or request.headers.get("Transfer-Encoding")
            or request.content_length not in (None,0)):
        return Response(status=404)

    def pending(seconds):
        return Response(status=503,headers={"Retry-After":str(seconds),
                                           "Cache-Control":"private, no-store"})

    def available(body):
        return Response(body,mimetype="application/zip",headers={
            "Cache-Control":"private, no-store","Content-Length":str(_TITLEONLY_SIZE),
            "X-Archive-SHA256":_TITLEONLY_SHA,"X-Content-Type-Options":"nosniff",
            "X-Robots-Tag":"noindex, nofollow",
        })

    value=_titleonly_cache
    if value and _sale_time.monotonic()<value[0]:
        return available(value[1])
    if not _titleonly_lock.acquire(blocking=False):
        return pending(_SALE_WARM_RETRY_AFTER)
    launched=False
    try:
        now=_sale_time.monotonic()
        value=_titleonly_cache
        if value and now<value[0]:
            return available(value[1])
        _titleonly_cache=None
        if now<_titleonly_retry_at:
            return pending(max(1,int(_titleonly_retry_at-now+.999)))
        try:
            Thread(target=_titleonly_fill,name="bright-sale-titleonly-warm",daemon=True).start()
            launched=True
        except RuntimeError:
            _titleonly_retry_at=_sale_time.monotonic()+_SALE_WARM_FAILURE_BACKOFF
            return pending(int(_SALE_WARM_FAILURE_BACKOFF))
        return pending(_SALE_WARM_RETRY_AFTER)
    finally:
        if not launched:
            _titleonly_lock.release()


# Flask 3.1 nests the private Rakan blueprint without changing the existing URL prefix.
from tools.rakan_rph_drive_broker import bp as _rakan_rph_bp
bp.register_blueprint(_rakan_rph_bp)
