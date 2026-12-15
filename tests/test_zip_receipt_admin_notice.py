"""Checkout notices are private, best-effort, and sent only after acceptance."""
import io
import json
from urllib.error import URLError
from unittest.mock import patch

from flask import Flask

from web import transisi_zip_sales as sale
from web import web_payment_routes as pay

PDF = b"%PDF-1.4\n" + b"fixture" * 400


def test_legacy_transisi_receipt_notifies_only_after_insert():
    app = Flask(__name__)
    app.register_blueprint(sale.bp)
    stored, rows, notices = {}, [], []

    def proof(conf, method, path, raw, mime):
        assert method == "POST"
        stored[path] = raw

    def rest(conf, method, where, data=None):
        if method == "POST":
            assert data["status"] == "pending" and data["receipt_path"] in stored
            rows.append(data)
            return rows
        return []

    def failed_notice(product):
        assert len(rows) == 1 and rows[0]["status"] == "pending"
        notices.append(product)
        return False

    with patch.object(sale, "buyer_gate", return_value=({}, 41, {})), \
         patch.object(sale, "included_partner", return_value=False), \
         patch.object(sale, "open_sales", return_value=True), \
         patch.object(sale, "_buyer_order", side_effect=lambda *a: rows[0] if rows else None), \
         patch.object(sale, "_rakan_receipt_exists", return_value=False), \
         patch.object(sale, "_receipt", side_effect=proof), \
         patch.object(sale, "_rest", side_effect=rest), \
         patch.object(sale, "notify_zip_receipt_saved", side_effect=failed_notice):
        client = app.test_client()
        for _ in range(2):
            result = client.post(sale.HOME+"/resit", data={"receipt": (io.BytesIO(PDF), "receipt.pdf")},
                                 headers={"Origin":sale.BASE})
            assert result.status_code == 303
    assert notices == ["transisi_member"]


def test_notice_uses_existing_admin_and_contains_no_private_details():
    with patch.dict("os.environ", {"CIKGULAJU_WEB_BOT_TOKEN": "123456789:" + "x"*25}), \
         patch("web.admin_usage_web.allowed_admin_ids", return_value={22, 99, 10**18}), \
         patch.object(pay, "build_opener") as builder:
        transport = builder.return_value
        response = transport.open.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = b'{"ok":true}'
        for code, label in [
            ("rph_zip", "Set ZIP RPH"), ("transisi_member", "akaun berdaftar"), ("transisi_guest", "tanpa akaun")
        ]:
            assert pay.notify_zip_receipt_saved(code)
            req = transport.open.call_args.args[0]
            payload = json.loads(req.data)
            assert set(payload) == {"chat_id", "text"}
            assert payload["chat_id"] == "22" and label in payload["text"]
            assert "Pusat Admin" in payload["text"] and "/sendMessage" in req.full_url
            assert transport.open.call_args.kwargs["timeout"] == 2
        assert not pay.notify_zip_receipt_saved("unknown")
        assert transport.open.call_count == 3
        transport.open.side_effect = URLError("test outage")
        assert not pay.notify_zip_receipt_saved("rph_zip")
