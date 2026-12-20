"""One exact-archive replay over HTTP; no real users, credentials or debits."""
import hashlib
import json
from pathlib import Path
import sys
from threading import Thread
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode
from wsgiref.simple_server import make_server, WSGIRequestHandler

from private_drive_unit_registry import load_unit_registry
from partner_math2_http import PATH, SKU, SELECT, PIN, NAME, make_math2_handler


class Quiet(WSGIRequestHandler):
    def log_message(self, *_):
        pass


class Replay:
    status_code = 200
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def get(self, url, **opts):
        assert url == "https://www.googleapis.com/drive/v3/files/localReplayFixture"
        assert opts["allow_redirects"] is False
        events.append("read")
        self.status_code = state["source"]
        return self
    def iter_content(self, chunk_size):
        with source.open("rb") as f:
            while b := f.read(chunk_size):
                yield b


source = Path(sys.argv.pop(1))
assert hashlib.sha256(source.read_bytes()).hexdigest() == PIN
state = {}
events = []


class HTTP(unittest.TestCase):
    def setUp(self):
        state.update(allowed=True, source=200, quota=True, revoked=False)
        events.clear()
        def allowed(env):
            return env.get("HTTP_COOKIE") == "fixture=teacher" and state["allowed"] and not (
                state["revoked"] and "read" in events)
        def reserve(_):
            events.append("quota")
            return state["quota"]
        self.s = make_server("127.0.0.1", 0, lambda e,s: holder[0](e,s), handler_class=Quiet)
        self.origin = "http://127.0.0.1:" + str(self.s.server_port)
        holder = [make_math2_handler(origin=self.origin, registry=load_unit_registry([(SKU,"localReplayFixture")]),
                                     entitlement=allowed, session_factory=Replay,reserve=reserve)]
        self.server_thread = Thread(target=self.s.serve_forever, daemon=True)
        self.server_thread.start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)

    def request(self, method="POST", *, guest=False, origin=None, body=None):
        url = self.origin + PATH
        headers = {} if guest else {"Cookie":"fixture=teacher"}
        if method=="GET":
            url += "?" + urlencode(SELECT)
            payload=None
        else:
            headers.update({"Origin": origin or self.origin,"Content-Type":"application/json"})
            payload=json.dumps({**SELECT, "layout":"tahun-unit"} if body is None else body).encode()
        try:
            res=urlopen(Request(url,data=payload,headers=headers,method=method),timeout=8)
        except HTTPError as e:
            res=e
        with res: return res.code,res.headers,res.read()

    def test_metadata_and_attachment(self):
        status, headers, body = self.request("GET")
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body),{"available":True,"word_count":111,"delivery":"drive-math2-tahun-unit-v3"})
        self.assertEqual(events,[])
        status, headers, body = self.request()
        self.assertEqual(status,200)
        self.assertEqual(hashlib.sha256(body).hexdigest(),PIN)
        self.assertEqual(headers["Content-Disposition"],'attachment; filename="'+NAME+'"')
        self.assertNotIn("Location",headers)
        self.assertEqual(events,["read","quota"])

    def test_denied_origin_and_edition_never_read(self):
        self.assertEqual(self.request(guest=True)[0],401)
        self.assertEqual(self.request(origin="https://example.invalid")[0],400)
        self.assertEqual(self.request(body={**SELECT,"layout":"asal"})[0],404)
        self.assertEqual(events,[])

    def test_failed_source_or_withdrawn_access_never_debit(self):
        state["source"]=503
        self.assertEqual(self.request()[0],503)
        self.assertEqual(events,["read"])
        events.clear()
        state.update(source=200,revoked=True)
        self.assertEqual(self.request()[0],403)
        self.assertEqual(events,["read"])

    def test_no_zip_after_quota_denial(self):
        state["quota"]=False
        status, headers, body = self.request()
        self.assertEqual(status,429)
        self.assertNotIn("Content-Disposition",headers)
        self.assertEqual(events,["read","quota"])


if __name__=="__main__":unittest.main(verbosity=2)
