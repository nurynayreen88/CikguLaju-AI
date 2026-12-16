import io
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from flask import Flask, abort

from web import transisi_guest_checkout as guest
from web import transisi_guest_support as support


class TestGuestSupport(TestCase):
    base = "https://cikgulaju-web.onrender.com"
    image = b"\x89PNG\r\n\x1a\n" + b"fixture" * 150

    def setUp(self):
        app = Flask(__name__)
        app.register_blueprint(guest.bp)
        self.app, self.client = app, app.test_client()
        self.threads, self.msg, self.files, self.calls = {}, {}, {}, []
        self.actor = False
        cfg = {"supabase_url":"fixture","supabase_key":"fixture"}
        def gate(*,admin=False):
            assert admin
            if not self.actor:
                abort(401)
            return cfg,99
        def storage(_cfg,method,path,raw=None,mime=None):
            assert path.startswith("transisi-support/")
            self.calls.append((method,path))
            if method=="POST":
                assert len(self.msg) and self.msg[next(reversed(self.msg))]["state"]=="pending"
                self.files[path]=raw
                return b"{}"
            return self.files[path]
        def rest(_cfg,resource,where=None,method="GET",data=None,**kwargs):
            self.calls.append((method,resource))
            if resource in ("rpc/reserve_transisi_support", "rpc/reserve_transisi_support_with_email"):
                key,msg=data["p_thread"],data["p_id"]
                if data["p_revision"]:
                    self.threads[key]={"id":key,"issued_at":data["p_issued"],"revision":data["p_revision"],
                                       "order_ref":data["p_ref"],"first_sent":False,"reply_email":data.get("p_email")}
                state="pending" if data["p_mime"] else "sent"
                self.msg[msg]={"thread_id":key,"id":msg,"body":data["p_body"],"file_mime":data["p_mime"],
                               "file_sha":data["p_sha"],"state":state,"author":data["p_author"]}
                if state=="sent":
                    self.threads[key].update(first_sent=True,waiting_admin=(data["p_author"]=="guest"))
                return True
            if resource=="rpc/finish_transisi_support":
                self.msg[data["p_id"]]["state"]="sent" if data["p_ok"] else "failed"
                if data["p_ok"]:
                    self.threads[data["p_thread"]].update(first_sent=True,waiting_admin=True)
                return True
            if resource==support.THREADS:
                items=list(self.threads.values())
                filters=("id","first_sent")
            elif resource==support.MESSAGES:
                items=list(self.msg.values())
                filters=("id","thread_id","state")
            else:
                raise AssertionError("Unexpected database resource")
            for name in filters:
                if name in where:
                    items=[row for row in items if str(row[name]).lower()==where[name][3:].lower()]
            cols = where.get("select","").split(",")
            return [{k:v for k,v in row.items() if k in cols} for row in items]
        scope = [patch.dict(os.environ,CIKGULAJU_WEB_SESSION_SECRET="fixture-key-"*8),
                 patch.object(support,"_config",return_value=cfg),
                 patch.object(support,"LIMITS",{}),patch.object(support,"throttle"),
                 patch.object(support,"rest",side_effect=rest),
                 patch.object(support,"_send_optional_admin_receipt_notice",return_value=False),
                 patch.object(support.legacy,"gate",side_effect=gate),
                 patch.object(support.legacy,"_receipt",side_effect=storage)]
        for one in scope:
            one.start();self.addCleanup(one.stop)

    def post(self,path,data,client=None,origin=None):
        return (client or self.client).post(path,base_url=self.base,data=data,
             headers={"Origin":self.base if origin is None else origin})

    def test_support_flow_cross_ticket_no_order_recovery(self):
        begin=self.post(support.HOME,{"body":"Lupa pautan <script>test</script>",
                "order_ref":"TR-1234567890ABCDEF",
                "attachment":(io.BytesIO(self.image),"example.png")})
        self.assertEqual(begin.status_code,303)
        self.assertIn("HttpOnly",begin.headers["Set-Cookie"])
        self.assertIn("Secure",begin.headers["Set-Cookie"])
        self.assertIn("SameSite=Strict",begin.headers["Set-Cookie"])
        self.assertEqual(begin.location,support.HOME+"/chat")
        first=next(iter(self.threads));msg=next(iter(self.msg))
        thread_url=support.HOME+"/chat"
        guest_page=self.client.get(thread_url,base_url=self.base)
        self.assertIn(b'&lt;script&gt;',guest_page.data)
        self.assertNotIn(b'<script>test</script>',guest_page.data)
        self.assertIn(b'#'+support.cap(self.threads[first]).encode(),guest_page.data)
        self.assertEqual(guest_page.headers["Cache-Control"],"private, no-store")
        self.assertEqual(guest_page.headers["Referrer-Policy"],"same-origin")
        self.assertEqual(self.client.get(support.ADMIN,base_url=self.base).status_code,401)
        file_url=thread_url+"/fail/"+msg
        self.assertEqual(self.app.test_client().get(file_url,base_url=self.base).status_code,404)
        proof=self.client.get(file_url,base_url=self.base)
        self.assertIn("attachment",proof.headers["Content-Disposition"])
        self.assertEqual(proof.data,self.image)
        self.actor=True
        self.assertIn(first.encode(),self.client.get(support.ADMIN,base_url=self.base).data)
        self.assertIn(b'Lupa pautan',self.client.get(support.ADMIN+"/"+first,base_url=self.base).data)
        self.assertEqual(self.post(support.ADMIN+"/"+first,{"body":"Balasan admin fixture"}).status_code,303)
        self.assertIn(b'Balasan admin fixture',self.client.get(thread_url,base_url=self.base).data)
        self.assertEqual(self.post(thread_url,{"body":"Balasan tetamu fixture"}).status_code,303)
        self.assertIn(b'Balasan tetamu fixture',self.client.get(support.ADMIN+"/"+first,base_url=self.base).data)
        fresh=self.app.test_client()
        self.assertEqual(self.post(support.HOME+"/sambung",{"token":"TR-1234567890ABCDEF"},client=fresh).status_code,404)
        with patch.object(guest,"signing_key",return_value=b'orders'*8):
            bad_order=guest.signed_token(guest.signing_key(),first,self.threads[first]["revision"],self.threads[first]["issued_at"])
            self.assertEqual(self.post(support.HOME+"/sambung",{"token":bad_order},client=fresh).status_code,404)
        self.assertEqual(self.post(support.HOME+"/sambung",{"token":support.cap(self.threads[first])},client=fresh).status_code,303)
        self.assertIn(b'Balasan admin fixture',fresh.get(thread_url,base_url=self.base).data)
        other=self.app.test_client()
        self.assertEqual(self.post(support.HOME,{"body":"Other ticket"},client=other).status_code,303)
        self.assertEqual(other.get(file_url,base_url=self.base).status_code,404)
        self.assertNotIn(b'Lupa pautan',other.get(thread_url, base_url=self.base).data)

    def test_optional_email_is_private_and_alert_is_generic(self):
        form = self.client.get(support.HOME, base_url=self.base)
        self.assertIn(b'E-mel untuk balasan (pilihan)', form.data)
        self.assertIn(b'type=email name=reply_email', form.data)
        self.assertEqual(self.post(support.HOME, {"body":"private note", "reply_email":"buyer+test@example.org"}).status_code, 303)
        key = next(iter(self.threads))
        notice = support._send_optional_admin_receipt_notice
        notice.assert_called_once()
        self.assertIn(support.ADMIN+"/"+key, notice.call_args.args[0])
        for private in ("private note", "buyer+test@example.org", support.cap(self.threads[key])):
            self.assertNotIn(private, notice.call_args.args[0])
        self.assertNotIn(b'buyer+test', self.client.get(support.HOME+"/chat",base_url=self.base).data)
        url = support.ADMIN+"/"+key
        self.assertEqual(self.client.get(url,base_url=self.base).status_code,401)
        self.actor = True
        self.assertIn(b'buyer+test@example.org', self.client.get(url,base_url=self.base).data)
        self.assertNotIn(b'buyer+test', self.client.get(support.ADMIN,base_url=self.base).data)
        self.assertEqual(self.post(support.HOME+"/chat", {"body":"second before reply"}).status_code,303)
        self.assertEqual(notice.call_count,1)
        self.assertEqual(self.post(url, {"body":"admin response"}).status_code,303)
        self.assertEqual(notice.call_count,1)
        self.assertEqual(self.post(support.HOME+"/chat", {"body":"reopened chat"}).status_code,303)
        self.assertEqual(notice.call_count,2)

    def test_invalid_email_and_failed_upload_do_not_alert(self):
        for value in ("not-an-email", "buyer@-example.com", "buy..er@example.org",
                      "a@example.org\nBcc: b@example.org", "a"*65+"@example.org"):
            self.assertEqual(self.post(support.HOME, {"body":"sample", "reply_email":value}).status_code,400)
        self.assertEqual(self.threads,{})
        with patch.object(support.legacy, "_receipt", side_effect=OSError):
            resp = self.post(support.HOME, {"body":"sample","attachment":(io.BytesIO(self.image),"x.png")})
        self.assertEqual(resp.status_code,503)
        support._send_optional_admin_receipt_notice.assert_not_called()

    def test_registered_production_referrer_policy_preserves_support_posting(self):
        # Execute the production app header function in the nested-blueprint
        # fixture; no dispatch to unrelated real app dependencies necessary.
        from flask import request
        source = (Path(__file__).resolve().parents[1] / "tools/run_web_v1_preview.py").read_text()
        header_fn = source.split("def preview_security_headers",1)[1].split("\nif __name__",1)[0]
        scope = {"request":request}
        exec("def preview_security_headers" + header_fn.lstrip(),scope)
        self.app.after_request(scope["preview_security_headers"])
        result = self.client.get(support.HOME,base_url=self.base)
        self.assertEqual(result.headers["Referrer-Policy"],"same-origin")
        self.assertEqual(result.headers["X-Frame-Options"],"DENY")
        self.assertEqual(self.post(support.HOME,{"body":"Same origin test"}).status_code,303)
        self.assertEqual(self.post(support.HOME,{"body":"Null origin"},origin="null").status_code,403)

    def test_bad_origin_bad_mime_and_budget_never_upload(self):
        denied=self.post(support.HOME,{"body":"Drop","attachment":(io.BytesIO(self.image),"fixture.png")},
                         origin="https://example.test")
        self.assertEqual(denied.status_code,403)
        bad=self.post(support.HOME,{"body":"Invalid PDF","attachment":(io.BytesIO(self.image),"fixture.pdf")})
        self.assertEqual(bad.status_code,400)
        with patch.object(support,"rest",return_value=False):
            full=self.post(support.HOME,{"body":"Over budget","attachment":(io.BytesIO(self.image),"fixture.png")})
        self.assertEqual(full.status_code,429)
        self.assertEqual(self.files,{})
        self.assertEqual(self.calls,[])


class TestMemberPromotion(TestCase):
    def setUp(self):
        self.legacy = guest.legacy
        app = Flask(__name__)
        app.register_blueprint(self.legacy.bp)
        app.register_blueprint(guest.bp)
        self.client = app.test_client()
        self.account = {"rakan_pembangun": False}
        scopes = [
            patch.object(self.legacy, "buyer_gate", side_effect=lambda: ({}, 99, self.account)),
            patch.object(self.legacy, "included_partner", side_effect=lambda acc: acc["rakan_pembangun"]),
            patch.object(self.legacy, "open_sales", return_value=True),
            patch.object(self.legacy, "ready", return_value=True),
            patch.object(self.legacy, "_buyer_order", return_value=None),
            patch.object(self.legacy, "_shared_qr", side_effect=AssertionError("Old QR accessed during promotion")),
            patch.object(guest, "release_settings", return_value={
                "state": "open", "promo_amount_sen": 500,
                "promo_starts_at": "2000-01-01T00:00:00+00:00",
                "promo_ends_at": "2999-01-01T00:00:00+00:00",
            }),
        ]
        for one in scopes:
            one.start()
            self.addCleanup(one.stop)

    def test_member_offer_matches_promo_and_hides_old_qr(self):
        page = self.client.get(self.legacy.HOME)
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'Promosi RM5 sekali bayar', page.data)
        self.assertIn(b'href="/transisi-tahun-1/beli"', page.data)
        self.assertIn(b'Sudah bayar melalui laluan lama?', page.data)
        self.assertNotIn(b'RM10', page.data)
        self.assertEqual(self.client.get(self.legacy.HOME + "/qr").status_code, 404)

    def test_existing_partner_approved_and_pending_keep_access_or_status(self):
        for rakan, order, expected in [
            (True, None, b'Termasuk dalam akses Rakan Pembangun'),
            (False, {"status": "approved"}, b'Bayaran ZIP disahkan'),
            (False, {"status": "pending"}, b'Jangan bayar sekali lagi.'),
        ]:
            self.account["rakan_pembangun"] = rakan
            self.legacy._buyer_order.return_value = order
            page = self.client.get(self.legacy.HOME)
            self.assertEqual(page.status_code, 200)
            self.assertIn(expected, page.data)
            self.assertNotIn(b'Promosi RM5', page.data)

    def test_end_restores_standard_price_without_touching_orders(self):
        guest.release_settings.return_value["promo_ends_at"] = "2001-01-01T00:00:00+00:00"
        page = self.client.get(self.legacy.HOME)
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'RM10 sekali bayar', page.data)
        self.assertIn(b'/transisi-tahun-1/zip/qr', page.data)
        self.assertNotIn(b'Promosi RM5', page.data)

