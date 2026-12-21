"""Unwired draft: exact-pinned, same-origin delivery for authenticated CikguLaju assets.

Do not deploy without explicit authorized reader access + integration tests against the
real auth, paid-order, quota, and download entrypoints. No credentials embedded.
"""
from __future__ import annotations
import base64, hashlib, hmac, json, re, secrets, tempfile, time
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from flask import Blueprint, jsonify, request, send_file

class Unavailable(Exception): pass
class Denied(Exception): pass
class LimitReached(Exception): pass
HEX = re.compile(r"[a-f0-9]{64}\Z")

@dataclass(frozen=True)
class Asset:
    alias: str
    name: str
    bytes: int
    sha256: str
    mime: str = "application/zip"
    def __post_init__(self):
        if not re.fullmatch(r"[a-z0-9-]{8,80}",self.alias):
            raise ValueError("bad asset ID")
        if not 0 < self.bytes <= 100_000_000 or not HEX.fullmatch(self.sha256):
            raise ValueError("bad pin")
        if "/" in self.name or "\\" in self.name or not self.name or "\r" in self.name or "\n" in self.name:
            raise ValueError("bad filename")
        if self.mime not in ("application/zip","application/pdf","application/vnd.openxmlformats-officedocument.wordprocessingml.document"):
            raise ValueError("bad MIME")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None

STAGING_ROOT="https://cikgulaju-web-v1-api-test.onrender.com"
BROKER_ROUTE="/internal/drive-delivery-v1/"
def relay_reader(asset,get_relay_key):
    """Only the configured first-party broker origin, no arbitrary redirect."""
    key=get_relay_key()
    if not isinstance(key,str) or not HEX.fullmatch(key):raise Unavailable()
    req=Request(STAGING_ROOT+BROKER_ROUTE+asset.alias,method="POST",data=b"",
                headers={"Authorization":"Bearer "+key,"Accept-Encoding":"identity"})
    with build_opener(HTTPSHandler(),NoRedirect()).open(req,timeout=30) as r:
        if r.status!=200 or r.headers.get("Content-Length")!=str(asset.bytes):raise Unavailable()
        n=0;deadline=time.monotonic()+120
        while True:
            if time.monotonic()>deadline:raise Unavailable()
            block=r.read(262144)
            if not block:break
            n+=len(block)
            if n>asset.bytes:raise Unavailable()
            yield block
        if n!=asset.bytes:raise Unavailable()

def verified_spool(asset, reader):
    f=tempfile.SpooledTemporaryFile(max_size=1024*1024,mode="w+b")
    digest=hashlib.sha256();n=0;deadline=time.monotonic()+120
    try:
        for b in reader(asset):
            if time.monotonic()>deadline or not isinstance(b,bytes):raise Unavailable()
            n+=len(b)
            if n>asset.bytes:raise Unavailable()
            f.write(b);digest.update(b)
        if n!=asset.bytes or not hmac.compare_digest(digest.hexdigest(),asset.sha256):raise Unavailable()
        f.seek(0);return f
    except Exception:
        f.close();raise Unavailable("verified archive unavailable") from None

def _encode(b):return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _decode(s):return base64.b64decode(s+"="*((-len(s))%4),altchars=b"-_",validate=True)

class Delivery:
    """Inject only known production auth and quota handlers; auth must be fail-closed.
    `authorize(alias, scope, ref, session)` must independently verify that the
    current authenticated principal is entitled to the exact selected asset:
      member: active Rakan Pembangun for this selection
      sale: the exact order owner, approved status, correct price and selection
    Never grant solely on the signed token.
    `reserve_member(alias,session)` must call production atomic 5/day quota logic.
    """
    def __init__(self, assets, secret, reader, authorize, reserve_member, ttl=120, clock=time.time):
        self.assets={a.alias:a for a in assets}
        if not isinstance(secret,bytes) or len(secret)<32:raise ValueError("invalid secret")
        self.secret=secret;self.reader=reader;self.authorize=authorize
        self.reserve_member=reserve_member;self.ttl=ttl;self.clock=clock
    def _mac(self,session,payload):
        if not isinstance(session,str) or not session or len(session)>8192:raise Denied()
        # Length-separated, domain-specific MAC, session cookie not exposed in URL.
        s=session.encode();return hmac.new(self.secret,b"cikgulaju-drive-v1\0"+len(s).to_bytes(4,"big")+s+payload,hashlib.sha256).hexdigest()
    def issue(self,alias,scope,ref,session):
        asset=self.assets.get(alias)
        if not asset or scope not in ("member","sale") or not isinstance(ref,str) or len(ref)>128:
            raise Denied()
        if not self.authorize(alias,scope,ref,session):raise Denied()
        # Preserve semantics: no quota reservation before an exact artifact is
        # confirmed readable. Each issue corresponds to one member reservation;
        # fetching/refreshing signed attachment URL itself does not spend again.
        with verified_spool(asset,self.reader):pass
        if scope=="member" and self.reserve_member(alias,session) is not True:raise LimitReached()
        payload=json.dumps({"a":alias,"s":scope,"r":ref,"iat":int(self.clock()),"n":secrets.token_hex(8)},
                           sort_keys=True,separators=(",",":")).encode()
        return "/api/web/rph/delivery.zip?"+urlencode({"ticket":_encode(payload)+"."+self._mac(session,payload)})
    def open(self,ticket,session):
        if not isinstance(ticket,str) or len(ticket)>2000:raise Denied()
        try:
            raw,mac=ticket.split(".")
            payload=_decode(raw)
            if not HEX.fullmatch(mac) or not hmac.compare_digest(mac,self._mac(session,payload)):raise Denied()
            claim=json.loads(payload)
            if set(claim)!={"a","s","r","iat","n"} or type(claim["iat"]) is not int:raise Denied()
            age=self.clock()-claim["iat"]
            if age< -2 or age>self.ttl:raise Denied()
            a=self.assets.get(claim["a"])
            if not a or claim["s"] not in ("member","sale"):raise Denied()
            if not self.authorize(a.alias,claim["s"],claim["r"],session):raise Denied()
            return a,verified_spool(a,self.reader)
        except Unavailable:raise
        except Exception:raise Denied() from None
    def blueprint(self,cookie_name):
        bp=Blueprint("private_drive_delivery",__name__)
        @bp.get("/api/web/rph/delivery.zip")
        def receive():
            if set(request.args)!={"ticket"} or len(request.args.getlist("ticket"))!=1:
                return jsonify(error="Pautan tidak sah."),404
            try:a,f=self.open(request.args["ticket"],request.cookies.get(cookie_name))
            except Denied:return jsonify(error="Akses tidak dibenarkan atau pautan tamat."),403
            except Unavailable:return jsonify(error="Muat turun belum tersedia."),503
            response=send_file(f,mimetype=a.mime,as_attachment=True,download_name=a.name,conditional=False,etag=False)
            response.content_length=a.bytes;response.call_on_close(f.close)
            return response
        @bp.after_request
        def private(response):
            response.headers.update({"Cache-Control":"private, no-store","Vary":"Cookie","Referrer-Policy":"no-referrer",
                                     "X-Content-Type-Options":"nosniff","X-Robots-Tag":"noindex, nofollow"})
            return response
        return bp
