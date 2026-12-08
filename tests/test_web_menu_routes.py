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
    assert len(page.links) == len(_WEB_MENU_PATHS) == 16
    assert set(page.links.values()) == {"/menu/" + path for path in _WEB_MENU_PATHS}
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
