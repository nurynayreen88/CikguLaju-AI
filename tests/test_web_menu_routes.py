from html.parser import HTMLParser

import pytest

from tools.run_web_v1_preview import _WEB_MENU_PATHS, app


class MenuLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}
        self.shortcut_paths = set()
        self.workspace_hidden = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get("id") == "workspace":
            self.workspace_hidden = "hidden" in values
        if tag == "a" and "data-web-view" in values:
            self.links[values["data-web-view"]] = values["href"]
        if tag == "a" and "data-guide-view" in values:
            self.shortcut_paths.add(values["href"])


def test_menu_links_are_real_paths_and_use_the_logged_out_shell():
    page = MenuLinks()
    client = app.test_client()
    root = client.get("/")
    assert root.status_code == 200
    page.feed(root.get_data(as_text=True))
    direct = {"/menu/" + path for path in _WEB_MENU_PATHS}
    assert len(direct) == 20
    assert page.links["chat"] == "/menu/chat-admin"
    assert b'id="web-chat-alert"' not in root.data
    assert set(page.links.values()) == direct - {"/menu/dashboard-harian", "/menu/tugas-guru", "/menu/transisi-tahun-1"}
    assert page.shortcut_paths.issubset(page.links.values())
    assert page.workspace_hidden
    for path in page.links.values():
        response = client.get(path)
        assert response.status_code == 200
        assert response.data == root.data
        assert "no-store" in response.headers["Cache-Control"]
        assert response.headers["X-Robots-Tag"] == "noindex"
        assert client.head(path).status_code == 200


@pytest.mark.parametrize("path", ["/menu/tidak-sah", "/menu/api/web/rph/word", "/menu/"])
def test_unknown_menu_not_exposed(path):
    assert app.test_client().get(path).status_code == 404


def test_menu_route_has_no_post_action():
    assert app.test_client().post("/menu/bayaran").status_code == 405


def test_menu_response_applies_installed_home_decorators(monkeypatch):
    from web.teacher_workspace import extend_page

    # Keep the production hooks exercised without a real account.
    original = app.view_functions["preview"]
    def wrapped():
        response = app.make_response(original())
        response.direct_passthrough = False
        response.set_data(extend_page(response.get_data(as_text=True)))
        response.headers.pop("ETag", None)
        return response
    monkeypatch.setitem(app.view_functions, "preview", wrapped)
    client = app.test_client()
    root = client.get("/")
    links = MenuLinks()
    links.feed(root.get_data(as_text=True))
    assert links.links["teacher-tasks"] == "/menu/tugas-guru"
    markup = root.get_data(as_text=True)
    nav = markup.split('<nav class="sidebar-menu"', 1)[1].split('</nav>', 1)[0]
    main, more = nav.split('id="sidebar-more"', 1)
    assert main.index('data-web-view="account"') < main.index('data-web-view="guide"')
    assert 'data-web-view="teacher-tasks"' not in main
    assert 'data-web-view="teacher-tasks"' in more
    assert markup.count('id="guide-payment"') == 1
    assert markup.count('id="profile-banner"') == 1
    assert 'id="profile-banner-heading">Lengkapkan profil, mudahkan penyediaan RPH' in markup
    assert 'href="/menu/profil" aria-describedby="profile-banner-heading"' in markup
    assert 'Promosi Rakan Pembangun akan tamat' in markup
    assert links.links["daily-dashboard"] == "/menu/dashboard-harian"
    for path in links.links.values():
        assert client.get(path).data == root.data


def test_transisi_anchor_supports_the_current_and_previous_markup():
    from web.transisi_review_web import NAV_ANCHOR, NAV_LINK_ANCHOR
    root = app.test_client().get("/").get_data(as_text=True)
    assert root.count(NAV_LINK_ANCHOR) == 1
    assert root.count(NAV_ANCHOR) == 0


def test_email_ui_applies_to_main_and_direct_menu_routes(monkeypatch):
    from flask import Flask
    from web_v1_email_auth_ui import install, LOGIN_MARKER

    service = Flask(__name__)
    service.add_url_rule("/", "preview", lambda: f"<html><body>{LOGIN_MARKER}</body></html>")
    service.add_url_rule("/menu/rph-pantas", "web_menu_page", lambda: f"<html><body>{LOGIN_MARKER}</body></html>")
    service.add_url_rule("/elsewhere", "unrelated", lambda: f"<html><body>{LOGIN_MARKER}</body></html>")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "public-fixture")
    install(service)
    client = service.test_client()
    home = client.get("/")
    target = client.get("/menu/rph-pantas")
    assert home.data == target.data
    assert b'id="email-auth-login"' in target.data
    assert b'/assets/email-auth.js' in target.data
    assert b'id="email-auth-login"' not in client.get("/elsewhere").data


def test_erph_is_only_in_more_menu_and_uses_existing_availability_gate():
    class More(HTMLParser):
        def __init__(self):
            super().__init__()
            self.menu_stack = []
            self.seen = []

        def handle_starttag(self, tag, attrs):
            values = dict(attrs)
            if tag == "details":
                self.menu_stack.append(values.get("id"))
            if values.get("id") == "erph-private-entry":
                self.seen.append((tag, values.get("href"), "hidden" in values, tuple(self.menu_stack)))

        def handle_endtag(self, tag):
            if tag == "details" and self.menu_stack:
                self.menu_stack.pop()

    parser = More()
    html = app.test_client().get("/").get_data(as_text=True)
    parser.feed(html)
    assert parser.seen == [("a", "/erph", False, ("sidebar-more",))]
    assert '"/api/erph/availability"' in html and '"/menu/bayaran"' in html


def test_transisi_panel_keeps_the_catalogue_and_files_behind_paid_access(monkeypatch):
    from flask import Flask, request
    from pathlib import Path
    from web import transisi_review_web as transisi
    import json
    import re

    fixture = Flask(__name__)
    html = app.test_client().get("/").get_data(as_text=True)
    path = Path(__file__).resolve()
    # During preview overlay the immutable source manifest comes from the repo.
    assert 'id="view-transisi"' in html
    fixture.add_url_rule("/", "preview", lambda: html)
    fixture.add_url_rule("/menu/transisi-tahun-1", "web_menu_page",
                         lambda: fixture.view_functions["preview"]())
    monkeypatch.setenv(transisi.LIVE_FLAG, "1")
    from web import transisi_sk_133
    monkeypatch.setattr(transisi_sk_133, "published", lambda: False)
    transisi.install(fixture, check_paid=lambda: {"1": 200, "0": 403}.get(request.cookies.get("fixture_paid"), 401))
    web = fixture.test_client()
    for route in ["/", "/menu/transisi-tahun-1"]:
        denied = web.get(route).get_data(as_text=True)
        assert 'id="transisi-panel-data"' not in denied
        assert 'id="transisi-tahun-1-entry"' not in denied
    assert web.get("/transisi-tahun-1/muat-turun-semua").status_code == 401
    web.set_cookie("fixture_paid", "0")
    free = web.get("/menu/transisi-tahun-1").get_data(as_text=True)
    assert 'data-menu-access="denied" data-web-view="transisi"' in free
    assert 'id="transisi-panel-data"' not in free
    assert web.get("/transisi-tahun-1/muat-turun-semua").status_code == 403
    web.set_cookie("fixture_paid", "1")
    body = web.get("/menu/transisi-tahun-1").get_data(as_text=True)
    assert 'href="/menu/transisi-tahun-1"' in body
    assert 'data-web-view="transisi"' in body
    assert '/assets/transisi-panel.js' in body
    payload = re.search(r'<script type="application/json" id="transisi-panel-data">(.*?)</script>', body).group(1)
    data = json.loads(payload)
    assert len(data["rows"]) == 110
    assert [row["pdp_no"] for row in data["rows"]] == list(range(1, 111))
    assert data["rows"][0]["title"] == "Nama dan tempat beg"
    assert data["full"] is None
    assert web.get("/transisi-tahun-1/muat-turun-semua").status_code == 404
    assert set(data["rows"][0]) == {"file", "phase", "theme", "title", "minutes", "worksheets", "templates", "pdp_no", "parts"}
    assert web.get("/transisi-tahun-1").status_code == 200  # Legacy bookmark.
    assert "PdP 001 · Nama dan tempat beg" in web.get("/transisi-tahun-1").get_data(as_text=True)
    assert "transisi_check" in web.get("/transisi-tahun-1").headers["Server-Timing"]
    assert web.get("/transisi-tahun-1/muat-turun-pdp?fasa=invalid&tema=invalid&tajuk=missing&bahan=rph-word").status_code == 404
