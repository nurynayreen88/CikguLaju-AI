"""Isolated in-memory checkout; contacts no real buyer, bank, database or mail provider."""
import io
import os
import sys
import types
from urllib.parse import urlparse
from flask import Flask, abort, request
import pytest
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__) + "/.."))

legacy = types.ModuleType("web.transisi_zip_sales")
legacy.BASE = "https://cikgulaju-web.onrender.com"
legacy.HOME = "/transisi-tahun-1/zip"
legacy.MAX_RECEIPT = 4*1024*1024
legacy.CONTENT_TYPES = {"application/pdf": ".pdf"}
legacy.REF = __import__("re").compile("[A-Z0-9]{6,64}\\Z")
legacy.ProfileUnavailable = type("ProfileUnavailable", (Exception,), {})
legacy._rest = lambda *args: []
legacy._rakan_receipt_exists = lambda *args: False
legacy.open_sales = lambda: True
legacy._delivery_pin = lambda: {}
legacy._download_file = lambda *args: io.BytesIO(b"FAKE PRIVATE ZIP")
legacy._validate_receipt = lambda raw,mime: ".pdf" if raw.startswith(b"%PDF-") else (_ for _ in ()).throw(ValueError())
legacy._shared_qr = lambda: (b"FIXTURE", "image/png")
legacy._current_qr_pin = lambda: __import__("hashlib").sha256(b"FIXTURE").hexdigest()
legacy.post_limit = lambda limit: None if request.headers.get("Origin")==legacy.BASE else abort(403)
legacy.gate = lambda admin: ({}, 1) if request.headers.get("X-Fixture-Admin")=="1" else abort(401)

fake = types.ModuleType("web.teacher_profile_routes")
fake._config = lambda: {"supabase_url":"test","supabase_key":"test"}
store = types.ModuleType("web.teacher_profile_store")
store.NoRedirect = __import__("urllib.request").request.HTTPRedirectHandler
sys.modules[legacy.__name__] = legacy
sys.modules[fake.__name__] = fake
sys.modules[store.__name__] = store
from web import transisi_guest_checkout as g
from web import transisi_guest_protocol as p

def test_protocol():
    order_id = __import__("uuid").uuid4()
    revision = "e"*32
    token = p.signed_token(b"s"*32,"verify",order_id,revision,1000)
    assert p.read_token(b"s"*32,"verify",token,now=1000) == (order_id,revision)
    for purpose, now, candidate in [("download", 1000, token), ("verify", 2801, token),
                                    ("verify", 1000, token[:-1] + ("A" if token[-1]!="A" else "B"))]:
        with pytest.raises(ValueError): p.read_token(b"s"*32,purpose,candidate,now=now)
    with pytest.raises(ValueError): p.normalize_email("one..two@example.test")
    assert p.normalize_email("One@Example.test") == "One@example.test"

@pytest.fixture
def app_fixture(monkeypatch):
    for k,v in {"CIKGULAJU_TRANSISI_GUEST_OPEN":"1","CIKGULAJU_TRANSISI_GMAIL_APP_PASSWORD":"abcdefghijklmnoq",
                "CIKGULAJU_TRANSISI_GMAIL_ADDRESS":"dedicatedfixture@gmail.com",
                "CIKGULAJU_TRANSISI_GUEST_SIGNING_KEY":"61"*32}.items():
        monkeypatch.setenv(k,v)
    db, files, deliveries = {}, {}, []
    def rest(config, resource, *, method="GET", where=None, data=None, limit=0):
        where = where or {}
        if resource.startswith("rpc/"):
            item={k[2:]:v for k,v in data.items()}
            if any(v["email"]==item["email"] for v in db.values()):return False
            item.update(status="email_pending", sent_at=None)
            db[item["id"]]=item
            return True
        rows=[v for v in db.values() if all(str(v.get(k))==value[3:] for k,value in where.items() if value.startswith("eq."))]
        if method=="PATCH":
            for item in rows:item.update(data)
        return [dict(x) for x in rows]
    def proof(config,method,path,raw=None,mime=None):
        if method=="POST":files[path]=raw; return b"{}"
        return files[path]
    monkeypatch.setattr(g,"rest",rest)
    monkeypatch.setattr(legacy,"_receipt",proof,raising=False)
    monkeypatch.setattr(g,"deliver",lambda key,sender,email,**kw: deliveries.append((email,kw)))
    app=Flask(__name__);app.register_blueprint(g.bp)
    return app.test_client(), db, deliveries

def test_end_to_end(app_fixture):
    client, db, mail=app_fixture
    origin={"Origin":legacy.BASE}
    admin=dict(origin, **{"X-Fixture-Admin":"1"})
    assert client.get(g.HOME).status_code==200
    assert client.get(g.HOME+"/qr").status_code==403
    assert client.get(g.HOME+"/admin").status_code==401
    assert client.post(g.HOME,data={"email":"one@example.test"}).status_code==403
    r=client.post(g.HOME,data={"email":"one@example.test"},headers=origin)
    assert r.status_code==200 and len(mail)==1
    assert client.post(g.HOME,data={"email":"one@example.test"},headers=origin).status_code==429
    assert next(iter(db.values()))["status"]=="email_pending"
    verify=urlparse(mail[0][1]["url"])
    assert client.get(verify.path).status_code==200
    assert next(iter(db.values()))["status"]=="email_pending"
    assert client.post(verify.path,data={"token":verify.fragment},headers=origin).status_code==303
    assert b"RM10.00" in client.get(g.HOME+"/pesanan").data
    assert client.get(g.HOME+"/qr").data == b"FIXTURE"
    assert client.post(g.HOME+"/muat-turun",data={"token":verify.fragment},headers=origin).status_code==403
    assert client.post(g.HOME+"/resit",data={"receipt":(io.BytesIO(b"bad"),"receipt.pdf")},headers=origin).status_code==400
    assert client.post(g.HOME+"/resit",data={"receipt":(io.BytesIO(b"%PDF-"+b"x"*1000),"receipt.pdf")},headers=origin).status_code==303
    record=next(iter(db.values()))
    review=g.HOME+"/admin/"+record["id"]+"/semak"
    payload=dict(decision="approved",confirm="1",bank_ref="BANK-01234",proof=record["receipt_sha"])
    assert b"Tanpa akaun" in client.get(g.HOME+"/admin",headers=admin).data
    assert client.get(g.HOME+"/admin/"+record["id"]+"/resit").status_code==401
    assert client.post(review,data=payload,headers=origin).status_code==401
    assert client.post(review,data=payload,headers=admin).status_code==303
    assert client.post(review,data=payload,headers=admin).status_code==409
    assert len(mail)==2 and mail[1][0]=="one@example.test"
    download=urlparse(mail[1][1]["url"])
    no_session=client.application.test_client()
    assert no_session.get(download.path).status_code==200
    assert no_session.post(download.path,data={"token":download.fragment},headers=origin).data==b"FAKE PRIVATE ZIP"
    assert b"Gmail menerima e-mel" in client.get(g.HOME+"/admin?status=approved",headers=admin).data

def test_closed_falls_back(app_fixture, monkeypatch):
    client,_,_=app_fixture
    monkeypatch.delenv("CIKGULAJU_TRANSISI_GMAIL_APP_PASSWORD")
    assert client.get(g.HOME).status_code==302
    assert client.post(g.HOME).status_code==404

def test_gmail_transport_uses_one_envelope_and_tls():
    saved = {}
    class SMTP:
        def __init__(self, host, port, **kwargs):
            assert (host, port) == ("smtp.gmail.com", 465)
            assert kwargs["context"].check_hostname
        def login(self, user, password):
            assert user == "dedicatedfixture@gmail.com"
        def send_message(self, msg, *, from_addr, to_addrs):
            saved.update(msg=msg, sender=from_addr, recipient=to_addrs)
            return {}
        def close(self):
            pass
    p.deliver("abcdefghijklmnoq","dedicatedfixture@gmail.com","order@example.test",
              kind="download", order_id=__import__("uuid").uuid4(), revision="c"*32,
              url="https://cikgulaju-web.onrender.com/transisi-tahun-1/beli/muat-turun#fixture",
              smtp_factory=SMTP)
    assert saved["recipient"] == ["order@example.test"]
    assert saved["sender"] == "dedicatedfixture@gmail.com"
    assert saved["msg"].get_body(("html",)).get_content().count("<a href=")==1
    assert "Muat Turun ZIP" in saved["msg"].get_body(("plain",)).get_content()


def test_render_secret_file_needs_no_new_env_variables(app_fixture, monkeypatch, tmp_path):
    client, _, _ = app_fixture
    for key in ("CIKGULAJU_TRANSISI_GMAIL_ADDRESS", "CIKGULAJU_TRANSISI_GMAIL_APP_PASSWORD",
                "CIKGULAJU_TRANSISI_GUEST_OPEN", "CIKGULAJU_TRANSISI_GUEST_SIGNING_KEY"):
        monkeypatch.delenv(key)
    monkeypatch.setenv("CIKGULAJU_WEB_SESSION_SECRET", "fixture-not-an-actual-secret-value" * 2)
    fake_file = tmp_path / "cikgulaju-transisi-gmail.conf"
    monkeypatch.setattr(g, "MAIL_FILE", fake_file)
    creds = "GMAIL_ADDRESS=fixture@gmail.com\nGMAIL_APP_PASSWORD=abcd efgh ijkl mnop\n"
    fake_file.write_text(creds)
    assert g.mail_settings()[:2] == ("abcdefghijklmnop", "fixture@gmail.com")
    assert g.mail_settings()[2] != __import__("os").environ["CIKGULAJU_WEB_SESSION_SECRET"].encode()
    assert client.get(g.HOME).status_code == 302
    fake_file.write_text(creds + "GUEST_OPEN=1\n")
    assert client.get(g.HOME).status_code == 200
    fake_file.write_text(creds + "GUEST_OPEN=1\nGUEST_OPEN=0\n")
    assert client.get(g.HOME).status_code == 302
    fake_file.write_bytes(b"\xff" * 1025)
    assert g.mail_settings() is None
