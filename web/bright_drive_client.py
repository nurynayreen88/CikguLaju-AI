"""Delivery bridge for one fixed private Drive archive; no new account backend."""
import hashlib
import hmac
from io import BytesIO
import json
from pathlib import Path
import re
import time
from threading import Lock
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from urllib.parse import urlencode
from zipfile import ZipFile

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


_NATIVE_ENTRY = re.compile(
    r"03 - RPH Individu Ikut Unit/Unit [0-9]{2} [^/]+/"
    r"CikguLaju_BI_SK_Tahun_1_Bright_Minds_([0-9]{3})\.docx\Z"
)


def read_native_word(lesson):
    """Return a single original DOCX from the exact, existing private archive."""
    if type(lesson) is not int or not 1 <= lesson <= 150:
        raise ValueError("Invalid Bright Minds lesson")
    with ZipFile(BytesIO(read_archive())) as archive:
        rows = {}
        for entry in archive.infolist():
            match = _NATIVE_ENTRY.fullmatch(entry.filename)
            if match is None:
                continue
            number = int(match[1])
            if number in rows or not 1 <= number <= 150 or not 1 <= entry.file_size <= 262144:
                raise ValueError("Invalid Bright Minds archive inventory")
            rows[number] = entry
        if set(rows) != set(range(1, 151)):
            raise ValueError("Incomplete Bright Minds archive inventory")
        raw = archive.read(rows[lesson])
        if len(raw) != rows[lesson].file_size or not raw.startswith(b"PK\x03\x04"):
            raise ValueError("Invalid native Word")
        return raw
