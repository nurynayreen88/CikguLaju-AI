"""Isolated in-memory checkout; contacts no real buyer, bank, database or mail provider."""
import io
import os
import sys
import types
from urllib.parse import parse_qs, urlparse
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
legacy.notify_zip_receipt_saved = lambda product: False
legacy.open_sales = lambda: True
legacy.ready = lambda: True
legacy._delivery_pin = lambda: {"bytes": len(b"FAKE PRIVATE ZIP")}
legacy.append_schedules = lambda _conf, archive, size: (archive, size)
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

def test_receipt_notice_only_after_guest_save(app_fixture, monkeypatch):
    client, db, _ = app_fixture
    origin = {"Origin": legacy.BASE}
    notices = []
    def failed_notice(product):
        order = next(iter(db.values()))
        assert order["status"] == "review_pending" and order["receipt_sha"]
        notices.append(product)
        return False
    monkeypatch.setattr(legacy, "notify_zip_receipt_saved", failed_notice)
    assert client.post(g.HOME, data={"action": "start"}, headers=origin).status_code == 303
    assert client.post(g.HOME+"/resit", data={"contact_email": "teacher@example.test", "receipt": (io.BytesIO(b"bad"), "bad.pdf")}, headers=origin).status_code == 400
    assert not notices
    for expected in (303, 409):
        assert client.post(g.HOME+"/resit", data={"contact_email": "teacher@example.test", "receipt": (io.BytesIO(b"%PDF-"+b"x"*1000), "proof.pdf")}, headers=origin).status_code == expected
    assert notices == ["transisi_guest"]


def test_protocol():
    order_id = __import__("uuid").uuid4()
    revision = "e"*32
    token = p.signed_token(b"s"*32,order_id,revision,1000)
    assert p.read_token(b"s"*32,token,now=1000) == (order_id,revision)
    for now, candidate in [(1001+p.SECONDS, token),
                           (1000, token[:-1] + ("A" if token[-1]!="A" else "B"))]:
        with pytest.raises(ValueError): p.read_token(b"s"*32,candidate,now=now)
    with pytest.raises(ValueError): p.read_token(b"wrong"*9,token,now=1000)

@pytest.fixture
def app_fixture(monkeypatch):
    monkeypatch.setenv("CIKGULAJU_WEB_SESSION_SECRET", "fixture-only-" * 5)
    db, files, mode = {}, {}, {"state":"open"}
    def rest(config, resource, *, method="GET", where=None, data=None, limit=0):
        where = where or {}
        if resource=="transisi_guest_release":
            return [mode]
        if resource.startswith("rpc/"):
            item={k[2:]:v for k,v in data.items()}
            if len(db)>=4:return False
            item.update(status="open",amount_sen=g.displayed_price(mode))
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
    g.release_settings.cache_clear()
    app=Flask(__name__);app.register_blueprint(g.bp)
    yield app.test_client(), db, mode
    g.release_settings.cache_clear()

def test_end_to_end_guest_with_manual_email(app_fixture):
    client, db, mode=app_fixture
    origin={"Origin":legacy.BASE}
    admin=dict(origin, **{"X-Fixture-Admin":"1"})
    assert client.get(g.HOME).status_code==200
    assert client.get(g.HOME+"/qr").status_code==403
    assert client.get(g.HOME+"/admin").status_code==401
    assert client.post(g.HOME,data={"action":"start"}).status_code==403
    r=client.post(g.HOME,data={"action":"start"},headers=origin)
    assert r.status_code==303 and "HttpOnly" in r.headers["Set-Cookie"]
    assert b"RM10.00" in client.get(g.HOME+"/pesanan").data
    assert b"Salin Pautan Pesanan" in client.get(g.HOME+"/pesanan").data
    assert client.get(g.HOME+"/qr").data == b"FIXTURE"
    assert client.post(g.HOME+"/muat-turun",data={"action":"download"},headers=origin).status_code==403
    assert b"Jangan tutup halaman ini" in client.get(g.HOME+"/pesanan").data
    assert b"Sambung di Peranti Ini" in client.get(g.HOME+"/status").data
    assert client.post(g.HOME+"/resit",data={"receipt":(io.BytesIO(b"%PDF-"+b"x"*1000),"receipt.pdf")},headers=origin).status_code==400
    assert next(iter(db.values()))["status"]=="open"
    assert client.post(g.HOME+"/resit",data={"contact_email":"teacher@example.test","receipt":(io.BytesIO(b"bad"),"receipt.pdf")},headers=origin).status_code==400
    assert client.post(g.HOME+"/resit",data={"contact_email":"teacher@example.test","receipt":(io.BytesIO(b"%PDF-"+b"x"*1000),"receipt.pdf")},headers=origin).status_code==303
    record=next(iter(db.values()))
    assert record["contact_email"] == "teacher@example.test"
    pending = client.get(g.HOME+"/pesanan").data
    assert b"Semak Status Bayaran" in pending and b"teacher@example.test" not in pending
    link_admin = g.HOME+"/admin/"+record["id"]+"/pautan"
    pending_admin = client.post(link_admin,data={"action":"show_order_link"},headers=admin).data
    assert b"mailto:" not in pending_admin and b"Mesej untuk pembeli" not in pending_admin
    review=g.HOME+"/admin/"+record["id"]+"/semak"
    payload=dict(decision="approved",confirm="1",bank_ref="BANK-01234",proof=record["receipt_sha"])
    assert b"Tanpa akaun" in client.get(g.HOME+"/admin",headers=admin).data
    assert client.get(g.HOME+"/admin/"+record["id"]+"/resit").status_code==401
    assert client.post(review,data=payload,headers=origin).status_code==401
    assert client.post(review,data=payload,headers=admin).status_code==303
    assert client.post(review,data=payload,headers=admin).status_code==409
    assert client.post(link_admin,data={"action":"show_order_link"},headers=origin).status_code==401
    handoff = client.post(link_admin,data={"action":"show_order_link"},headers=admin).data
    assert b"mailto:teacher@example.test?subject=" in handoff
    assert b"Salin Pautan Pesanan" in handoff and b"Buka E-mel" in handoff
    assert b"Salin Mesej dan Pautan" in handoff
    from html import unescape
    import re
    handoff_text = handoff.decode()
    href = unescape(re.search(r'id="openBuyerEmail" href="([^"]+)"', handoff_text).group(1))
    compose = urlparse(href)
    assert compose.scheme == "mailto" and compose.path == "teacher@example.test" and not compose.fragment
    preview = unescape(re.search(r'<textarea id="buyerMessage"[^>]*>(.*?)</textarea>', handoff_text, re.S).group(1))
    body_draft = parse_qs(compose.query)["body"][0].replace("\r\n", "\n")
    assert body_draft == preview and "Terima kasih, cikgu" in body_draft
    with client.application.test_request_context():
        assert g.order_link(record) in body_draft
    record.pop("contact_email")
    old_handoff = client.post(link_admin,data={"action":"show_order_link"},headers=admin).data
    assert b"mailto:" not in old_handoff and b"Salin Mesej dan Pautan" in old_handoff
    body=client.get(g.HOME+"/pesanan").get_data(as_text=True)
    link=__import__("re").search(r'id=orderLink value="([^"]+)"',body).group(1)
    order_link=urlparse(link)
    assert not order_link.query and order_link.fragment
    no_session=client.application.test_client()
    assert no_session.post(g.HOME+"/muat-turun",data={"action":"download"},headers=origin).status_code==403
    assert no_session.post(order_link.path,data={"token":order_link.fragment},headers=origin).status_code==303
    assert b"Muat Turun ZIP" in no_session.get(g.HOME+"/pesanan").data
    assert no_session.post(g.HOME+"/muat-turun",data={"action":"download"},headers=origin).data==b"FAKE PRIVATE ZIP"
    second=client.application.test_client()
    assert second.post(g.HOME,data={"action":"start"},headers=origin).status_code==303
    assert second.post(g.HOME+"/muat-turun",data={"action":"download"},headers=origin).status_code==403

def test_release_defaults_and_fulfil_only(app_fixture):
    client,_,mode=app_fixture
    origin={"Origin":legacy.BASE}
    assert client.post(g.HOME,data={"action":"start"},headers=origin).status_code==303
    mode["state"]="fulfil_only";g.release_settings.cache_clear()
    assert client.post(g.HOME,data={"action":"start"},headers=origin).status_code==404
    assert client.get(g.HOME+"/pesanan").status_code==200
    mode["state"]="off";g.release_settings.cache_clear()
    assert client.get(g.HOME).status_code==302
    assert client.get(g.HOME+"/pesanan").status_code==404

def test_promo_is_displayed_and_existing_order_does_not_change(app_fixture):
    from datetime import datetime, timedelta, timezone
    client, db, mode = app_fixture
    now = datetime.now(timezone.utc)
    start, end = now - timedelta(hours=1), now + timedelta(hours=47)
    mode.update(promo_starts_at=start.isoformat(), promo_ends_at=end.isoformat())
    g.release_settings.cache_clear()
    assert b"RM5 sekali bayar" in client.get(g.HOME).data
    assert g.displayed_price(mode, now=start) == 500
    assert g.displayed_price(mode, now=end) == 1000
    assert client.post(g.HOME, data={"action":"start","amount_sen":"5"},
                       headers={"Origin":legacy.BASE}).status_code == 303
    assert next(iter(db.values()))["amount_sen"] == 500
    assert b"RM5.00" in client.get(g.HOME+"/pesanan").data
    mode.update(promo_starts_at=(now-timedelta(hours=49)).isoformat(),
                promo_ends_at=(now-timedelta(hours=1)).isoformat())
    g.release_settings.cache_clear()
    assert b"RM10 sekali bayar" in client.get(g.HOME).data
    assert b"RM5.00" in client.get(g.HOME+"/pesanan").data

def test_guest_forms_keep_same_origin_policy(app_fixture):
    client, _, _ = app_fixture
    assert client.get(g.HOME).headers["Referrer-Policy"] == "same-origin"
    assert client.get(g.HOME+"/status").headers["Referrer-Policy"] == "same-origin"


def test_guest_admin_can_find_open_order_and_recover_only_its_link(app_fixture):
    import re
    from html import unescape
    client, db, _ = app_fixture
    origin = {"Origin": legacy.BASE}
    admin = dict(origin, **{"X-Fixture-Admin": "1"})
    for _ in range(2):
        assert client.post(g.HOME, data={"action": "start"}, headers=origin).status_code == 303
    wanted, other = tuple(db.values())
    path = g.HOME + "/admin"
    response = client.get(path + "?status=open", headers=admin)
    assert response.status_code == 200
    assert b"Belum hantar resit" in response.data and b"id=adminOrderLink" not in response.data
    assert b'/resume#' not in response.data
    found = client.get(path, query_string={"reference": wanted["reference"].lower()}, headers=admin)
    assert found.status_code == 200 and wanted["reference"].encode() in found.data
    assert other["reference"].encode() not in found.data
    link_path = path + "/" + wanted["id"] + "/pautan"
    assert client.post(link_path, data={"action": "show_order_link"}, headers=origin).status_code == 401
    assert client.post(link_path, data={"action": "show_order_link"}, headers={"Origin": "https://example.invalid", "X-Fixture-Admin": "1"}).status_code == 403
    assert client.get(link_path, headers=admin).status_code == 405
    assert client.post(link_path, data={"action": "wrong"}, headers=admin).status_code == 400
    link_page = client.post(link_path, data={"action": "show_order_link"}, headers=admin)
    assert link_page.status_code == 200 and link_page.headers["Cache-Control"] == "private, no-store"
    token = unescape(re.search(r'id=adminOrderLink readonly value="([^"]+)"', link_page.text)[1]).split("#")[-1]
    assert str(p.read_token(g.signing_key(), token)[0]) == wanted["id"]
    assert wanted["status"] == "open"
    wanted["status"] = "rejected"
    assert client.post(link_path, data={"action": "show_order_link"}, headers=admin).status_code == 410
    wanted["issued_at"] -= p.SECONDS + 10
    wanted["status"] = "approved"
    recovered = client.post(link_path, data={"action": "show_order_link"}, headers=admin)
    assert recovered.status_code == 200
    assert recovered.headers["Cache-Control"] == "private, no-store"
    recovered_token = unescape(re.search(r'id=adminOrderLink readonly value="([^"]+)"', recovered.text)[1]).split("#")[-1]
    assert str(g.paid.decode(g.signing_key(), recovered_token)[0]) == wanted["id"]
    assert other["reference"].encode() not in recovered.data



def test_permanent_link_is_only_for_paid_order_and_can_be_revoked(app_fixture, monkeypatch):
    client, db, _ = app_fixture
    origin = {"Origin": legacy.BASE}
    admin = dict(origin, **{"X-Fixture-Admin":"1"})
    assert client.post(g.HOME, data={"action":"start"}, headers=origin).status_code == 303
    item = next(iter(db.values()))
    with pytest.raises(ValueError):
        g.paid.encode(g.signing_key(), item)
    base = item["issued_at"]
    with client.application.test_request_context():
        old = g.order_link(item).split("#",1)[1]
    monkeypatch.setattr(g, "time", lambda: base + 45 * 86400)
    monkeypatch.setattr(p.time, "time", lambda: base + 45 * 86400)
    assert client.post(g.HOME+"/status",data={"token":old},headers=origin).status_code==403
    assert client.post(g.HOME+f"/admin/{item['id']}/pautan",
                       data={"action":"show_order_link"},headers=admin).status_code==410
    item["status"]="approved"  # synthetic database state, not a payment
    assert client.post(g.HOME+f"/admin/{item['id']}/pautan",
                       data={"action":"show_order_link"},headers=origin).status_code==401
    admin_page = client.post(g.HOME+f"/admin/{item['id']}/pautan",
                             data={"action":"show_order_link"},headers=admin)
    assert admin_page.status_code==200
    assert b"tidak luput" in admin_page.data
    cap = g.paid.encode(g.signing_key(), item)
    assert cap.encode() in admin_page.data
    other = client.application.test_client()
    assert other.post(g.HOME+"/status",data={"token":cap},headers={}).status_code==403
    assert other.post(g.HOME+"/status",data={"token":cap+"x"},headers=origin).status_code==403
    resp=other.post(g.HOME+"/status",data={"token":cap},headers=origin)
    assert resp.status_code==303
    assert "Max-Age=604800" in resp.headers["Set-Cookie"]
    assert other.post(g.HOME+"/muat-turun",data={"action":"download"},headers=origin).data==b"FAKE PRIVATE ZIP"
    assert other.post(g.HOME+"/resit", data={},headers=origin).status_code in (400,403,409)
    # Live status is checked even when the browser already has its cookie.
    item["status"]="rejected"
    assert other.post(g.HOME+"/muat-turun",data={"action":"download"},headers=origin).status_code==403
    item["status"]="approved"
    item["revision"]="8"*32
    assert other.post(g.HOME+"/status",data={"token":cap},headers=origin).status_code==403
