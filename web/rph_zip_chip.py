"""CHIP Collect adapter for standalone RM5 Set ZIP RPH; no payment on import.

Provider spec: https://docs.chip-in.asia/chip-collect/api-reference/purchases/create
Signature: https://docs.chip-in.asia/chip-collect/overview/webhook-signatures
"""
from base64 import b64decode
from binascii import Error
from dataclasses import dataclass
import json
import re
from typing import Callable
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

GATE="https://gate.chip-in.asia"
PRICE=500
PAID=frozenset(("paid","cleared","settled"))
METHODS=frozenset(("duitnow_qr","dnqr"))
EMAIL=re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9.-]{3,185}\Z")

class PaymentMismatch(ValueError):
    """Do not grant entitlement on a mismatching or unverifiable payment."""

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None

def _uuid(value):
    if not isinstance(value,str):
        raise PaymentMismatch("Missing purchase identifier")
    try:
        result=str(UUID(value))
    except ValueError as e:
        raise PaymentMismatch("Malformed purchase identifier") from e
    if result!=value:
        raise PaymentMismatch("Noncanonical purchase identifier")
    return result

@dataclass(frozen=True)
class Order:
    id: str
    brand: str
    is_test: bool
    purchase_id: str|None=None

    def __post_init__(self):
        _uuid(self.id)
        _uuid(self.brand)
        if type(self.is_test) is not bool:
            raise PaymentMismatch("Missing payment mode")
        if self.purchase_id is not None:
            _uuid(self.purchase_id)

    @property
    def reference(self):
        return "cikgulaju-zip-"+self.id

def checkout_target(url, purchase_id):
    if not isinstance(url,str) or len(url)>300:
        raise PaymentMismatch("Missing checkout URL")
    path=urlsplit(url)
    if (path.scheme,path.netloc,path.path,path.query,path.fragment) != (
            "https","gate.chip-in.asia","/p/"+_uuid(purchase_id)+"/","",""):
        raise PaymentMismatch("Unexpected checkout host or purchase")
    return url

def create_payload(order,email,origin,method):
    if origin!="https://cikgulaju-web.onrender.com" or method not in METHODS:
        raise PaymentMismatch("Unsupported destination or method")
    if not isinstance(email,str) or not EMAIL.fullmatch(email):
        raise PaymentMismatch("Email required for checkout")
    return_url=origin+"/menu/set-zip-rph?zip_order="+order.id
    return {
        "client":{"email":email},
        "brand_id":order.brand,
        "purchase":{"currency":"MYR","timezone":"Asia/Kuala_Lumpur",
                    "products":[{"name":"Set ZIP RPH CikguLaju","quantity":1,"price":PRICE}]},
        "reference":order.reference,
        "success_redirect":return_url, "failure_redirect":return_url, "cancel_redirect":return_url,
        "success_callback":origin+"/api/web/rph/zip-chip/callback",
        "send_receipt":False,"skip_capture":False,"force_recurring":False,
        "payment_method_whitelist":[method],
    }

def _unique(items):
    data={}
    for key,value in items:
        if key in data:
            raise PaymentMismatch("Duplicate gateway property")
        data[key]=value
    return data

def _decode(raw):
    try:
        data=json.loads(raw,object_pairs_hook=_unique)
    except (ValueError,UnicodeError,RecursionError) as e:
        raise PaymentMismatch("Invalid provider payload") from e
    if not isinstance(data,dict):
        raise PaymentMismatch("Unexpected response shape")
    return data

def request_json(token, *, purchase_id=None, payload=None):
    if not isinstance(token,str) or not 20<=len(token)<=1024 or not token.isascii() or not token.isprintable() or any(c.isspace() for c in token):
        raise PaymentMismatch("Missing server configuration")
    write=payload is not None
    if write==(purchase_id is not None):
        raise ValueError("Choose creation or lookup")
    path="/api/v1/purchases/"+("" if write else _uuid(purchase_id)+"/")
    request=Request(GATE+path,headers={
        "Authorization":"Bearer "+token,"Accept":"application/json",
        "Content-Type":"application/json","Cache-Control":"no-store",
    },method="POST" if write else "GET",
        data=json.dumps(payload,separators=(",",":")).encode() if write else None)
    with build_opener(NoRedirect()).open(request,timeout=7) as response:
        if response.status!=(201 if write else 200):
            raise PaymentMismatch("Unexpected gateway status")
        raw=response.read(65537)
    if not raw or len(raw)>65536:
        raise PaymentMismatch("Unexpected gateway response size")
    return _decode(raw)

def authenticated_callback(raw, signature, public_pem):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    if (not isinstance(raw,bytes) or not 1<=len(raw)<=65536 or
        not isinstance(signature,str) or not 128<=len(signature)<=1500 or
        not isinstance(public_pem,bytes) or not 200<=len(public_pem)<=8192):
        raise PaymentMismatch("Invalid callback input")
    try:
        key=serialization.load_pem_public_key(public_pem)
        if not isinstance(key,rsa.RSAPublicKey) or key.key_size<2048:
            raise PaymentMismatch("Invalid callback key")
        key.verify(b64decode(signature,validate=True),raw,padding.PKCS1v15(),hashes.SHA256())
    except (InvalidSignature, ValueError, TypeError, Error) as e:
        raise PaymentMismatch("Invalid callback signature") from e
    return _decode(raw)

def _match(order,data):
    if not isinstance(data,dict):
        raise PaymentMismatch("Invalid provider response")
    purchase=data.get("purchase")
    pid=_uuid(data.get("id"))
    if (data.get("type")!="purchase" or
            (order.purchase_id is not None and pid!=order.purchase_id) or
            data.get("brand_id")!=order.brand or data.get("reference")!=order.reference or
            data.get("is_test") is not order.is_test or not isinstance(purchase,dict) or
            purchase.get("currency")!="MYR" or type(purchase.get("total")) is not int or
            purchase["total"]!=PRICE):
        raise PaymentMismatch("Wrong purchase, brand, mode, currency, or total")
    return pid

def checkout_for(order,data):
    pid=_match(order,data)
    if data.get("status")!="created":
        raise PaymentMismatch("Expected a new unpaid purchase")
    return pid,checkout_target(data.get("checkout_url"),pid)

def confirmed_payment(order,data):
    if order.purchase_id is None:
        raise PaymentMismatch("Purchase is not linked to an order")
    pid=_match(order,data)
    payment=data.get("payment")
    if (data.get("status") not in PAID or data.get("marked_as_paid") is not False or
            not isinstance(payment,dict) or type(payment.get("amount")) is not int or
            payment["amount"]!=PRICE or payment.get("currency")!="MYR" or
            type(payment.get("paid_on")) is not int or payment["paid_on"]<=0):
        raise PaymentMismatch("No matching gateway-captured payment")
    return pid

def confirm_callback(order,raw,signature,public_key,lookup: Callable):
    # The browser's success redirect is not a credential. Both callback and
    # fresh server-side retrieval must independently match the booked order.
    payload=authenticated_callback(raw,signature,public_key)
    pid=confirmed_payment(order,payload)
    return confirmed_payment(order,lookup(pid))
