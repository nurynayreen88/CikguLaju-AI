"""Delivery bridge for one fixed private Drive archive; no new account backend."""
import hashlib
import hmac
from io import BytesIO
import json
from pathlib import Path
import re
import time
from threading import Lock, Thread
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from urllib.parse import urlencode

SELECTION = ("kp2027", "1", "ENGLISH_SK_KP2027_V2")
PSEUDO = "drive-bright-minds-v4"
ROUTE = "/api/web/rph/bright-minds-drive.zip"
FILENAME = "CikguLaju_RPH_English_Year_1_Bright_Minds.zip"
SIZE = 25488299
DIGEST = "40c9dfc981b93ef603355a9c1db33b03af38ae6081e4172baf7a68c4eb7379b6"
SECRET_PATH = Path("/etc/secrets/cikgulaju-bright-drive-relay.key")
BROKER = "https://cikgulaju-web-v1-api-test.onrender.com/internal/bright-minds-v4"
_lock=Lock()
_archive=None
_prepare_lock=Lock()
_preparing=False
_retry_at=0.0
HEALTH=BROKER.rsplit('/internal/',1)[0]+'/health'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def enabled():
    return SECRET_PATH.is_file()


def _sign(ticket, secret, issued):
    message = ("bright-minds-v4\0" + str(issued) + "\0" + ticket).encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def link(ticket, secret, now=None):
    if not isinstance(ticket,str) or not ticket or not isinstance(secret,str) or not secret:
        raise ValueError("Invalid session")
    issued=int(time.time() if now is None else now)
    token=str(issued)+"."+_sign(ticket,secret,issued)
    return ROUTE+"?"+urlencode({"token":token})


def valid(ticket, secret, token, now=None):
    if not isinstance(ticket,str) or not ticket or not isinstance(secret,str) or not secret:
        return False
    if not isinstance(token,str) or not re.fullmatch(r"\d{10}\.[a-f0-9]{64}", token):
        return False
    issued,sig=token.split(".")
    delta = int(time.time() if now is None else now) - int(issued)
    return -2 <= delta <= 120 and hmac.compare_digest(sig,_sign(ticket,secret,int(issued)))


def read_archive():
    global _archive
    if _archive is not None:
        return _archive
    with _lock:
        if _archive is not None:
            return _archive
        key=SECRET_PATH.read_text().strip()
        if not re.fullmatch(r"[a-f0-9]{64}",key):
            raise ValueError("No authorized Drive link")
        opener=build_opener(HTTPSHandler(), NoRedirect())
        req=Request(BROKER, method="POST", data=b"", headers={
            "Authorization":"Bearer "+key, "Accept-Encoding":"identity",
        })
        with opener.open(req, timeout=24) as resp:
            if resp.status!=200 or str(resp.headers.get("Content-Length"))!=str(SIZE):
                raise ValueError("Archive size unavailable")
            data=resp.read(SIZE+1)
        if len(data)!=SIZE or not hmac.compare_digest(hashlib.sha256(data).hexdigest(),DIGEST):
            raise ValueError("Archive integrity failed")
        _archive=data
        return data

def _cooldown(exc):
    delay=120
    if isinstance(exc,HTTPError) and exc.code==429:
        delay=900
        try:
            value=exc.headers.get('Retry-After','').strip()
            if value.isdecimal():
                delay=max(delay,int(value))
            elif value:
                delay=max(delay,int(parsedate_to_datetime(value).timestamp()-time.time()))
        except (AttributeError,TypeError,ValueError,OverflowError):
            pass
    return delay


def _transient(exc):
    return ((isinstance(exc,HTTPError) and exc.code in {502,503,504})
            or isinstance(exc,TimeoutError)
            or (isinstance(exc,URLError) and isinstance(exc.reason,TimeoutError)))


def _wake():
    # One demand-based probe only, no credentials or periodic keepalive.
    opener=build_opener(HTTPSHandler(),NoRedirect())
    with opener.open(Request(HEALTH,method='GET'),timeout=24) as response:
        if response.status!=200:
            raise ValueError("Relay unavailable")


def _prepare_worker():
    global _preparing,_retry_at
    delay=120
    try:
        if not enabled():
            return
        try:
            _wake()
        except (OSError,ValueError) as exc:
            if not _transient(exc):
                delay=_cooldown(exc)
                return
        try:
            read_archive()
        except (OSError,ValueError) as exc:
            if not _transient(exc):
                delay=_cooldown(exc)
                return
            time.sleep(10)
            # One retry of the immutable read, never a quota action.
            try:
                read_archive()
            except (OSError,ValueError) as retry_exc:
                delay=_cooldown(retry_exc)
                return
    finally:
        with _prepare_lock:
            _retry_at=0.0 if _archive is not None else time.monotonic()+delay
            _preparing=False


def preparation(start=False):
    """Inspect cache or schedule one bounded demand read.
    Only an already-authorized route may call with start=True.
    """
    global _preparing,_retry_at
    with _prepare_lock:
        if not enabled():
            return 'unavailable'
        if _archive is not None:
            return 'ready'
        if _preparing:
            return 'preparing'
        if time.monotonic()<_retry_at:
            return 'unavailable'
        if not start:
            return 'idle'
        _preparing=True
        try:
            Thread(target=_prepare_worker,name='bright-drive-demand',daemon=True).start()
        except RuntimeError:
            _preparing=False
            _retry_at=time.monotonic()+120
            return 'unavailable'
        return 'preparing'
