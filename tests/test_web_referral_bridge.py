"""Regression tests for Web referral first-touch, member-only access and attribution."""
import unittest
from unittest.mock import patch
from io import BytesIO
from uuid import UUID
from urllib.parse import parse_qs, urlsplit
from flask import Flask

from web.web_referral_routes import install, pending_referral, capture_after_verified_login, REF_COOKIE, WEB_ORIGIN


class WebReferralTests(unittest.TestCase):
    def make_app(self):
        app = Flask(__name__)
        app.add_url_rule("/", "home", lambda: "CikguLaju")
        install(app)
        return app

    @patch("web_v1_telegram_auth_routes._config")
    def test_visit_before_login_keeps_signed_cookie(self, config):
        config.return_value = {"CIKGULAJU_WEB_SESSION_SECRET": "a" * 48}
        app = self.make_app()
        client = app.test_client()
        code = "A" * 24
        res = client.get("/?ref=" + code)
        self.assertEqual(res.status_code, 200)
        self.assertIn(REF_COOKIE + "=", res.headers.get("Set-Cookie", ""))
        self.assertIn("HttpOnly", res.headers["Set-Cookie"])
        self.assertIn("Secure", res.headers["Set-Cookie"])
        with app.test_request_context("/", headers={"Cookie": res.headers["Set-Cookie"].split(";")[0]}):
            self.assertEqual(pending_referral(), code)

    @patch("web_v1_telegram_auth_routes._config")
    def test_bad_code_never_sets_referral_cookie(self, config):
        config.return_value = {"CIKGULAJU_WEB_SESSION_SECRET": "a" * 48}
        res = self.make_app().test_client().get("/?ref=abc")
        self.assertNotIn(REF_COOKIE, res.headers.get("Set-Cookie", ""))

    @patch("web.web_referral_routes.pending_referral", return_value="B" * 24)
    @patch("web.web_referral_routes._rest")
    def test_verified_user_attribution_uses_rpc(self, rest, _pending):
        rest.return_value = {"captured": True}
        self.assertTrue(capture_after_verified_login(123456))
        rest.assert_called_once_with(
            "POST", "rpc/referral_capture_signup",
            body={"p_referred_user_id": 123456, "p_referral_code": "B" * 24})

    @patch("web.web_referral_routes.pending_referral", return_value="B" * 24)
    @patch("web.web_referral_routes._rest")
    def test_never_award_or_capture_anonymous(self, rest, _pending):
        self.assertFalse(capture_after_verified_login(None))
        self.assertFalse(capture_after_verified_login(-1))
        rest.assert_not_called()

    def test_referral_menu_is_visible_but_content_stays_authorized(self):
        from pathlib import Path
        base = Path(__file__).resolve().parents[1] / "web_v1_static_preview"
        html = (base / "index.html").read_text("utf-8")
        referral = (base / "web-referral.js").read_text("utf-8")
        admin = (base / "admin-usage.js").read_text("utf-8")
        self.assertIn('id="web-referral-tab"', html)
        self.assertIn('id="web-admin-tab"', html)
        self.assertIn('.sidebar-menu .sidebar-tab[hidden]{display:none!important}', html)
        self.assertIn('return webViews.has(name)&&!!link&&!link.hidden&&!workspacePanel.hidden;', html)
        self.assertIn('if(!canActivateWebView(name))return false;', html)
        self.assertIn('window.cikgulajuReferralInit?.();', html)
        self.assertIn('tab.dataset.menuAccess = "allowed";', referral)
        self.assertIn('tab.dataset.menuAccess = state;', referral)
        self.assertIn('if(access!=="allowed"){showMenuAccessNotice(name,access);return;}', html)
        self.assertIn('if (data.enabled !== true || typeof data.link !== "string"', referral)
        self.assertNotIn('Sertai Affiliate', referral)
        self.assertIn('tab.hidden = true;', admin)
        self.assertIn('if (res.status === 401 || res.status === 403)', admin)

    @patch("web.web_referral_routes._auth_uid", return_value=123)
    @patch("web.web_referral_routes._rest")
    def test_disabled_member_has_no_link(self, rest, _uid):
        rest.return_value = [{"referral_code": "C" * 24, "enabled": False}]
        data = self.make_app().test_client().get("/api/web/referral").json
        self.assertEqual(data, {"enabled": False})
        self.assertNotIn("link", data)


    @patch("web.web_referral_routes._auth_uid", return_value=123)
    @patch("web.web_referral_routes._rest")
    def test_automatic_link_is_available_without_a_payout_account(self, rest, _uid):
        code = "a" * 32
        rest.side_effect = [[{"referral_code": code, "enabled": True}], [], []]
        response = self.make_app().test_client().get("/api/web/referral")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["link"], WEB_ORIGIN + "/?ref=" + code)
        self.assertEqual(response.json["registered"], 0)
        self.assertEqual(response.json["points"], "0.00")
        self.assertEqual(rest.call_count, 3)
        self.assertTrue(all(call.args[0] == "GET" for call in rest.call_args_list))

    @patch("web.web_referral_routes._auth_uid", return_value=123)
    @patch("web.web_referral_routes._rest", return_value=[])
    def test_missing_member_cannot_sign_up_from_the_referral_view(self, rest, _uid):
        response = self.make_app().test_client().get("/api/web/referral")
        self.assertEqual(response.json, {"enabled": False})
        rest.assert_called_once()

    @patch("web.web_referral_routes._auth_uid", return_value=123)
    @patch("web.web_referral_routes._rpc")
    def test_account_confirmation_and_origin(self, rpc, _uid):
        client = self.make_app().test_client()
        path = "/api/web/affiliate/wallet"
        body = {"account_number": "0012 3456-7890", "confirmed": True, "user_id": 999}
        self.assertEqual(client.post(path, json=body).status_code, 403)
        headers = {"Origin": WEB_ORIGIN}
        self.assertEqual(client.post(path, json={**body, "confirmed": False}, headers=headers).status_code, 400)
        for invalid in ({"phone": "0123456789", "confirmed": True},
                        {**body, "account_number": "0123456789"},
                        {**body, "account_number": 123456789012}):
            self.assertEqual(client.post(path, json=invalid, headers=headers).status_code, 400)
        rpc.assert_not_called()
        rpc.return_value = {"saved": True}
        response = client.post(path, json=body, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        rpc.assert_called_once_with("affiliate_save_account", p_user=123, p_account_number="001234567890")

    @patch("web.web_referral_routes._auth_uid", return_value=123)
    @patch("web.web_referral_routes._rpc")
    def test_claim_minimum_and_server_owned_identity(self, rpc, _uid):
        client = self.make_app().test_client()
        path = "/api/web/affiliate/claims"
        key = str(UUID(int=1))
        body = {"account_number": "001234567890", "confirmed": True, "points": "9.99", "key": key, "user_id": 999}
        headers = {"Origin": WEB_ORIGIN}
        self.assertEqual(client.post(path, json=body, headers=headers).status_code, 400)
        rpc.assert_not_called()
        rpc.return_value = {"id": key, "status": "pending"}
        self.assertEqual(client.post(path, json={**body, "points": "10.00"}, headers=headers).status_code, 201)
        rpc.assert_called_once_with("affiliate_submit_account_claim", p_user=123, p_points="10.00",
                                    p_account_number="001234567890", p_key=key)

    @patch("web.web_referral_routes._auth_uid", return_value=123)
    @patch("web.web_referral_routes.allowed_admin_ids", return_value={456})
    @patch("web.web_referral_routes._rpc")
    def test_admin_requires_session_and_existing_allowlist(self, rpc, _admin, identity):
        client = self.make_app().test_client()
        for endpoint in ("claims", "members"):
            path = "/api/web/admin/affiliate/" + endpoint
            identity.return_value = 123
            self.assertEqual(client.get(path).status_code, 403)
            identity.return_value = None
            self.assertEqual(client.get(path).status_code, 401)
        rpc.assert_not_called()

    @patch("web.web_referral_routes._auth_uid", return_value=456)
    @patch("web.web_referral_routes.allowed_admin_ids", return_value={456})
    @patch("web.web_referral_routes._rpc")
    def test_admin_directory_returns_per_member_balances(self, rpc, _admin, _uid):
        client = self.make_app().test_client()
        path = "/api/web/admin/affiliate/members"
        self.assertEqual(client.get(path + "?page=-1").status_code, 400)
        for invalid in ("", "pending", "paid,none"):
            self.assertEqual(client.get(path, query_string={"referral_status":invalid}).status_code, 400)
        rpc.assert_not_called()
        rpc.return_value = {"items":[{"user_id":"123", "balance":2, "available":2, "paid":10, "reserved":0}],
                            "more":False}
        response = client.get(path + "?page=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, rpc.return_value)
        self.assertIn("no-store", response.headers["Cache-Control"])
        rpc.assert_called_once_with("affiliate_admin_members", p_page=1, p_page_size=25, p_referral_status="all")
        for status in ("all", "registered", "none", "unpaid", "paid"):
            response = client.get(path, query_string={"page":"2", "referral_status":status})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json, rpc.return_value)
            rpc.assert_called_with("affiliate_admin_members", p_page=2, p_page_size=25, p_referral_status=status)

    @patch("web.web_referral_routes._auth_uid", return_value=456)
    @patch("web.web_referral_routes.allowed_admin_ids", return_value={456})
    @patch("web.web_referral_routes._overview", return_value={"open":True})
    @patch("web.web_referral_routes._rest", return_value=[])
    def test_admin_claim_filter_scopes_to_selected_member(self, rest, _overview, _admin, _uid):
        client = self.make_app().test_client()
        path = "/api/web/admin/affiliate/claims"
        for invalid in ("0", "-1", "123,status.eq.paid", "9223372036854775808", ""):
            self.assertEqual(client.get(path, query_string={"user_id":invalid}).status_code, 400)
        rest.assert_not_called()
        for status in ("all", "paid"):
            response = client.get(path, query_string={"user_id":"123", "status":status, "page":"2"})
            self.assertEqual(response.status_code, 200)
            method, query = rest.call_args.args
            self.assertEqual(method, "GET")
            params = parse_qs(urlsplit(query).query)
            self.assertEqual(params["user_id"], ["eq.123"])
            self.assertEqual(params["offset"], ["50"])
            self.assertIn("paid_at", params["select"][0].split(","))
            self.assertEqual(params.get("status"), None if status == "all" else ["eq.paid"])
        self.assertEqual(client.get(path).status_code, 200)
        params = parse_qs(urlsplit(rest.call_args.args[1]).query)
        self.assertNotIn("user_id", params)
        self.assertEqual(params["status"], ["eq.pending"])

    @patch("web.web_referral_routes._auth_uid", return_value=456)
    @patch("web.web_referral_routes.allowed_admin_ids", return_value={456})
    @patch("web.web_referral_routes._rpc")
    def test_record_paid_with_private_proof(self, rpc, _admin, _uid):
        key = str(UUID(int=1))
        client = self.make_app().test_client()
        path = "/api/web/admin/affiliate/claims/" + key
        headers = {"Origin": WEB_ORIGIN}
        self.assertEqual(client.post(path, data={"action": "paid"}, headers=headers).status_code, 400)
        rpc.assert_not_called()
        rpc.return_value = {"status": "paid"}
        proof = b"%PDF-1.7\nexample"
        data = {"action": "paid", "reference": " tng-001 ", "proof": (BytesIO(proof), "proof.pdf")}
        self.assertEqual(client.post(path, data=data, headers=headers).status_code, 200)
        rpc.assert_called_once_with("affiliate_review_claim", p_claim=key, p_admin=456,
                                    p_action="paid", p_reference="TNG-001", p_reason=None,
                                    p_content_type="application/pdf", p_proof="\\x" + proof.hex())


class AffiliateSignupTests(unittest.TestCase):
    def setUp(self):
        from web_v1_sessions import issue_session_ticket
        self.app = Flask(__name__)
        install(self.app)
        self.secret = "z" * 48
        self.issue = issue_session_ticket

    def client(self, uid=None):
        from web_v1_telegram_auth_routes import COOKIE
        client = self.app.test_client()
        if uid is not None:
            client.set_cookie(COOKIE, self.issue(uid, self.secret))
        return client

    @patch("web.web_referral_routes._rest")
    @patch("web_v1_telegram_auth_routes._lookup")
    @patch("web_v1_telegram_auth_routes._config")
    def test_signed_in_scope_and_minimal_response(self, config, lookup, rest):
        config.return_value = {"CIKGULAJU_WEB_SESSION_SECRET": self.secret}
        lookup.side_effect = lambda conf, uid: {"telegram_user_id": uid}
        def backend(method, path):
            parsed = urlsplit(path)
            query = parse_qs(parsed.query)
            affiliate = int(query["referrer_user_id"][0].split(".")[1])
            self.assertEqual(method, "GET")
            if parsed.path == "referral_members":
                return [{"enabled": affiliate in (101, 202)}]
            if parsed.path == "referral_signups":
                self.assertEqual(query["select"], ["referred_user_id,captured_at"])
                self.assertEqual(query["order"], ["captured_at.desc,referred_user_id.desc"])
                offset = int(query["offset"][0])
                self.assertEqual(query["limit"], ["21"])
                count = 21 if affiliate == 101 else 1
                return [
                    {"referred_user_id": affiliate * 1000 + i,
                     "captured_at": "2026-12-06T18:15:01+00:00", "email": "do-not-return",
                     "phone": "never-return", "name": "never-return"}
                    for i in range(offset, min(offset + 21, count))
                ]
            self.assertEqual(parsed.path, "referral_point_events")
            self.assertEqual(query["select"], ["referred_user_id"])
            self.assertNotIn(str((202 if affiliate == 101 else 101) * 1000), query["referred_user_id"][0])
            return [{"referred_user_id": 101000}] if affiliate == 101 else []
        rest.side_effect = backend
        url = "/api/web/affiliate/signups"

        self.assertEqual(self.client().get(url + "?referrer_user_id=101").status_code, 401)
        rest.assert_not_called()
        self.assertEqual(self.client(303).get(url).status_code, 403)
        self.assertEqual(rest.call_count, 1)
        self.assertEqual(self.client(101).get(url + "?page=0").status_code, 400)

        alpha = self.client(101)
        response = alpha.get(url + "?referrer_user_id=202")
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(response.headers["Vary"], "Cookie")
        data = response.json
        self.assertTrue(data["has_next"])
        self.assertEqual(len(data["items"]), 20)
        first = data["items"][0]
        self.assertEqual(set(first), {"code", "registered_on", "eligible_payment"})
        self.assertRegex(first["code"], "^[0-9A-F]{12}$")
        self.assertEqual(first["registered_on"], "2026-12-07")
        self.assertTrue(first["eligible_payment"])
        self.assertFalse(data["items"][1]["eligible_payment"])
        self.assertNotRegex(response.get_data(as_text=True), r"do-not-return|never-return|101000")

        page2 = alpha.get(url + "?page=2").json
        self.assertFalse(page2["has_next"])
        self.assertEqual(len(page2["items"]), 1)
        self.assertNotIn(page2["items"][0]["code"], {row["code"] for row in data["items"]})
        beta = self.client(202).get(url + "?referrer_user_id=101").json
        self.assertEqual(len(beta["items"]), 1)
        self.assertFalse(beta["items"][0]["eligible_payment"])
        self.assertNotIn(beta["items"][0]["code"], {row["code"] for row in data["items"]})

    @patch("web.web_referral_routes._auth_uid", return_value=101)
    @patch("web.web_referral_routes._rest")
    def test_empty_and_backend_failure(self, rest, _uid):
        url = "/api/web/affiliate/signups"
        rest.side_effect = [[{"enabled": True}], [], RuntimeError("secret diagnostic")]
        client = self.client()
        self.assertEqual(client.get(url).json, {"items": [], "page": 1, "has_next": False})
        failure = client.get(url)
        self.assertEqual(failure.status_code, 503)
        self.assertNotIn("secret diagnostic", failure.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
