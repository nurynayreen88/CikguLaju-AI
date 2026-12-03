"""Server-only Supabase catalog persistence with optimistic revision locking.
No automatic initialization, no legacy changes, no anonymous access.
"""
import json
from urllib.request import Request, build_opener, HTTPRedirectHandler

BASE = "https://soxakntcanbycjoygrcx.supabase.co"
TABLE = "/rest/v1/cikgulaju_universal_material_catalog_v1"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class CatalogConflict(RuntimeError):
    pass

class CatalogStore:
    def __init__(self, secret):
        if not isinstance(secret, str) or len(secret) < 30 or secret.startswith("sb_publishable_"):
            raise ValueError("Server credential required")
        self.headers = {"apikey": secret, "Accept": "application/json"}
        if not secret.startswith("sb_secret_"):
            self.headers["Authorization"] = "Bearer " + secret
        self.opener = build_opener(NoRedirect())

    def _request(self, suffix, method="GET", payload=None):
        headers = dict(self.headers)
        body = None
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            headers.update({"Content-Type": "application/json", "Prefer": "return=representation"})
        req = Request(BASE + TABLE + suffix, data=body, headers=headers, method=method)
        with self.opener.open(req, timeout=30) as response:
            return json.load(response)

    def load(self):
        rows = self._request("?id=eq.1&select=revision,catalog")
        if len(rows) != 1:
            raise ValueError("Catalog unavailable")
        row = rows[0]
        catalog = row["catalog"]
        if catalog["schema"] != 1 or catalog["revision"] != row["revision"]:
            raise ValueError("Catalog revision mismatch")
        return catalog

    def save(self, catalog, expected_revision):
        if type(expected_revision) is not int or expected_revision < 0:
            raise ValueError("Invalid expected revision")
        if catalog["schema"] != 1 or catalog["revision"] != expected_revision + 1:
            raise ValueError("Exactly one revision increment required")
        from datetime import datetime, timezone
        rows = self._request("?id=eq.1&revision=eq." + str(expected_revision) + "&select=revision", "PATCH",
                             {"revision": catalog["revision"], "catalog": catalog,
                              "updated_at": datetime.now(timezone.utc).isoformat()})
        if len(rows) != 1 or rows[0]["revision"] != catalog["revision"]:
            raise CatalogConflict("Catalog changed; reload before retry")
        return catalog["revision"]
