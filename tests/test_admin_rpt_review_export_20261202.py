from io import BytesIO
from zipfile import ZipFile
from unittest.mock import patch
from flask import Flask
from web import admin_rpt_review_export as m

URL = "/api/web/admin/rpt-review/word-master-20261202.zip"

def test_real_manifests_exact_scope():
    items = m.entries(m.SUBJECTS)
    assert len(items) == 72
    assert len({name for name, _, _ in items}) == 72
    assert sum(e[f]["bytes"] for _, e, f in items) < m.MAX_BYTES
    assert all(name.endswith("." + fmt) for name, _, fmt in items)

def test_archive_has_all_exact_names():
    items = m.entries(m.SUBJECTS)
    def fake(e, fmt, account, conf):
        return e[fmt]["sha256"].encode(), e
    with patch.object(m, "fetch_entry", side_effect=fake):
        out = m.archive(items, {}, {})
    with ZipFile(out) as z:
        assert len(z.namelist()) == 72
        for name, e, fmt in items:
            assert z.read(name) == e[fmt]["sha256"].encode()

def test_admin_and_paid_guards():
    app = Flask(__name__)
    app.register_blueprint(m.bp)
    client = app.test_client()
    conf = {"CIKGULAJU_WEB_SESSION_SECRET": "x"*64, "account_backend": "supabase"}
    with patch.object(m, "_config", return_value=conf), patch.object(m, "verify_session_ticket", return_value=None) as verify, patch.object(m, "allowed_admin_ids", return_value={7}), patch.object(m, "_lookup", return_value={"telegram_user_id":7}) as lookup, patch.object(m, "_has_paid_access", return_value=False) as paid, patch.object(m, "archive", return_value=BytesIO(b"synthetic zip")) as archive:
        assert client.get(URL).status_code == 401
        verify.return_value = 8
        assert client.get(URL).status_code == 403
        lookup.assert_not_called()
        verify.return_value = 7
        assert client.get(URL).status_code == 403
        archive.assert_not_called()
        paid.return_value = True
        assert client.get(URL + "?subject=../private").status_code == 400
        assert client.get(URL + "?subject=rbt&subject=sains").status_code == 400
        assert client.get(URL + "?utm_source=other").status_code == 400
        assert client.get(URL + "?utm_source=chatgpt.com&utm_source=chatgpt.com").status_code == 400
        assert client.get(URL + "?subject=rbt&utm_source=chatgpt.com").status_code == 200
        assert client.get(URL + "?utm_source=chatgpt.com").status_code == 200
        assert len(archive.call_args.args[0]) == 72
        response = client.get(URL + "?subject=rbt")
        assert response.status_code == 200
        assert "no-store" in response.headers["Cache-Control"]
        assert "attachment" in response.headers["Content-Disposition"]
        assert len(archive.call_args.args[0]) == 6
        archive.side_effect = m.ReleaseUnavailable
        assert client.get(URL).status_code == 503
