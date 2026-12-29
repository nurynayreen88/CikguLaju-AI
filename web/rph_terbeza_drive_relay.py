"""Private staging relay for reviewed future RPH Terbeza binary files; no public Drive URLs."""
import hmac
import json
import os
from pathlib import Path
from time import monotonic
from flask import Blueprint, Response, jsonify, request
from web.rph_terbeza_contract import (
    FORMATS, HEX, checked_bytes, identity, key_bytes, load_catalog, public_entry, selection,
)

MANIFEST = Path("/etc/secrets/cikgulaju-rph-terbeza-release.json")
READER = Path("/etc/secrets/cikgulaju-drive-reader.json")
SERVICE = "cikgulaju-web-v1-api-test"
TOKEN = "https://oauth2.googleapis.com/token"
DRIVE = "https://www.googleapis.com/drive/v3/files/"
ROOT = "/internal/rph-terbeza-drive"

class DriveReader:
    """Only the existing read-only Drive service account; bounded, no redirects."""
    def __init__(self, env):
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        import requests
        self.requests=requests
        with READER.open("rb") as handle:
            raw=handle.read(16385)
        if not 1<=len(raw)<=16384:
            raise ValueError("reader size")
        info=json.loads(raw)
        expected=env.get("CIKGULAJU_DRIVE_READER_EMAIL")
        if (not expected or not isinstance(info,dict) or info.get("type")!="service_account"
                or info.get("client_email")!=expected or info.get("token_uri")!=TOKEN
                or info.get("universe_domain","googleapis.com")!="googleapis.com"):
            raise ValueError("reader identity")
        cred=service_account.Credentials.from_service_account_info(
            info,scopes=["https://www.googleapis.com/auth/drive.readonly"])
        transport=Request()
        self.deadline=monotonic()+17
        def auth(url,method="GET",body=None,headers=None,**kwargs):
            if url!=TOKEN or method!="POST":
                raise ValueError("OAuth endpoint")
            kwargs.update(timeout=self.timeouts(5),allow_redirects=False)
            result=transport(url,method=method,body=body,headers=headers,**kwargs)
            if result.status!=200:
                raise ValueError("OAuth response")
            return result
        cred.refresh(auth)
        if not cred.valid or not isinstance(cred.token,str) or not cred.token:
            raise ValueError("OAuth token")
        self.headers={"Authorization":"Bearer "+cred.token,"Accept-Encoding":"identity"}

    def timeouts(self,cap):
        remain=self.deadline-monotonic()
        if remain<=1:
            raise TimeoutError("Drive deadline")
        conn=min(2.0,remain/3)
        return (conn,min(cap,remain-conn))

    def get(self,pin,params,*,stream=True):
        return self.requests.get(DRIVE+pin["drive_id"],params=params,headers=self.headers,
                                 stream=stream,timeout=self.timeouts(7),allow_redirects=False)

    def confirm(self,fmt,pin):
        with self.get(pin,{"fields":"id,mimeType,size,sha256Checksum,trashed"}) as r:
            if r.status_code!=200 or r.headers.get("Content-Encoding","identity").lower()!="identity":
                raise ValueError("metadata response")
            raw=r.raw.read(8193)
            if len(raw)>8192:
                raise ValueError("metadata bound")
            meta=json.loads(raw)
            if (not isinstance(meta,dict) or meta.get("id")!=pin["drive_id"]
                    or meta.get("mimeType")!=FORMATS[fmt] or str(meta.get("size"))!=str(pin["size"])
                    or meta.get("sha256Checksum")!=pin["sha256"] or meta.get("trashed") is not False):
                raise ValueError("Drive metadata mismatch")
        self.timeouts(7)

    def download(self,fmt,pin):
        with self.get(pin,{"alt":"media"}) as r:
            if (r.status_code!=200 or r.headers.get("Content-Encoding","identity").lower()!="identity"
                    or (r.headers.get("Content-Length") is not None and r.headers["Content-Length"]!=str(pin["size"]))):
                raise ValueError("media response")
            output=bytearray()
            for chunk in r.iter_content(65536):
                self.timeouts(7)
                if len(output)+len(chunk)>pin["size"]:
                    raise ValueError("media bound")
                output.extend(chunk)
        return checked_bytes(bytes(output),fmt,pin)

def make_relay(*, env=os.environ, load=lambda: load_catalog(MANIFEST),
               key=key_bytes, reader=DriveReader):
    bp=Blueprint("private_rph_terbeza_drive",__name__)
    @bp.after_request
    def private(resp):
        resp.headers.update({"Cache-Control":"private, no-store","X-Robots-Tag":"noindex, nofollow",
                             "Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff"})
        return resp

    def admit():
        if (env.get("RENDER_SERVICE_NAME")!=SERVICE or request.method!="POST"
                or request.args or request.headers.get("Range") or request.headers.get("Transfer-Encoding")):
            return False
        try:
            token=key()
            # Never reuse the fixed Bright/Rakan relay scope or Telegram backup secret.
            legacy=("CIKGULAJU_BRIGHT_DRIVE_RELAY_KEY","CIKGULAJU_BRIGHT_SALE_RELAY_KEY",
                    "CIKGULAJU_RAKAN_RPH_RELAY_KEY","CIKGULAJU_D1_AUTH_APP_SECRET")
            if not isinstance(token,str) or not HEX.fullmatch(token) or any(
                    hmac.compare_digest(token,env.get(name,"")) for name in legacy):
                return False
            return hmac.compare_digest(request.headers.get("Authorization",""),"Bearer "+token)
        except Exception:
            return False

    def select(extra):
        if not request.is_json or not 0<(request.content_length or 0)<=8192:
            raise ValueError("request size")
        j=request.get_json(silent=True)
        if not isinstance(j,dict) or set(j)!={"selection"}|extra:
            raise ValueError("request shape")
        entry=load().get(identity(j["selection"]))
        return j,entry

    @bp.post(ROOT+"/availability")
    def availability():
        if not admit():
            return Response(status=404)
        try:
            j,entry=select(set())
            if not entry:
                return Response(status=404)
            source=reader(env)
            for fmt,pin in entry["files"].items():
                source.confirm(fmt,pin)
            return jsonify(public_entry(entry))
        except Exception:
            return Response(status=503)

    @bp.post(ROOT+"/download")
    def download():
        if not admit():
            return Response(status=404)
        try:
            j,entry=select({"format","release_id"})
            fmt=j["format"]
            if (not entry or not isinstance(fmt,str) or fmt not in FORMATS
                    or j["release_id"]!=entry["release_id"]):
                return Response(status=404)
            source=reader(env)
            pin=entry["files"][fmt]
            source.confirm(fmt,pin)
            raw=checked_bytes(source.download(fmt,pin),fmt,pin)
            return Response(raw,mimetype=FORMATS[fmt],headers={"X-RPH-Release":entry["release_id"],
                            "X-RPH-SHA256":pin["sha256"]})
        except Exception:
            return Response(status=503)
    return bp
