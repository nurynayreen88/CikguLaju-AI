import hashlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from flask import Flask, jsonify
from urllib.error import HTTPError
from web import rph_terbeza_contract as c
from web import rph_terbeza_drive_relay as b
from web import rph_terbeza_drive as w

SEL={k:"" for k in c.FIELDS}
SEL.update(curriculum="kssr",year="5",subject="ARAB",unit="native-unit",lesson="pdp-006")
KEY="b"*64
def word():
    out=io.BytesIO()
    with ZipFile(out,"w") as z:
        z.writestr("[Content_Types].xml","fixture")
        z.writestr("word/document.xml","test "*300)
    return out.getvalue()
RAW={"word":word(),"pdf":b"%PDF-1.7\n"+b"fixture\n"*200+b"%%EOF\n"}
FILES={fmt:{"size":len(data),"sha256":hashlib.sha256(data).hexdigest(),
            "drive_id":"fixture-private-"+fmt} for fmt,data in RAW.items()}
RID=c.release_id_for(SEL,FILES)
ENTRY={"selection":SEL.copy(),"release_id":RID,"files":FILES}
MANIFEST={"schema":1,"entries":[{**ENTRY,"status":"READY","review":{x:True for x in c.REVIEW}}]}
AUTH={"authenticated":True,"rakan_pembangun":True,"telegram_user_id":1,"free_remaining":None}

class Fixture(unittest.TestCase):
    def setUp(self):
        self.catalog={c.identity(SEL):ENTRY}
        self.events=[]
        self.account=AUTH.copy()
        self.corrupted=False
        fixture=self
        class Reader:
            def __init__(self,env):
                fixture.events.append("reader")
            def confirm(self,fmt,pin):
                fixture.events.append(("confirm",fmt))
                assert pin==FILES[fmt]
            def download(self,fmt,pin):
                fixture.events.append(("read",fmt))
                return b"x"*len(RAW[fmt]) if fixture.corrupted else RAW[fmt]
        app=Flask("broker")
        app.register_blueprint(b.make_relay(env={"RENDER_SERVICE_NAME":b.SERVICE},
                load=lambda:self.catalog,key=lambda:KEY,reader=Reader))
        self.relay_client=app.test_client()
        # Real RemoteRelay validation against the exact staging Flask endpoint,
        # replacing only the external HTTPS hop with a test-client adapter.
        class Response:
            def __init__(self,r):
                self.status=r.status_code
                self.headers=r.headers
                self.fp=io.BytesIO(r.data)
            def read(self,n):return self.fp.read(n)
            def close(self):self.fp.close()
            def __enter__(self):return self
            def __exit__(self,*args):self.close()
        class Opener:
            def open(self,request,timeout):
                path=request.full_url.removeprefix(w.BROKER)
                fixture_relay=fixture.relay_client.post(b.ROOT+path,data=request.data,
                        headers={"Authorization":request.get_header("Authorization"),
                                 "Content-Type":"application/json"})
                if fixture_relay.status_code!=200:
                    raise HTTPError(request.full_url,fixture_relay.status_code,"fixture",
                                    fixture_relay.headers,io.BytesIO(fixture_relay.data))
                return Response(fixture_relay)
        def relay():
            remote=w.RemoteRelay.__new__(w.RemoteRelay)
            remote.key=KEY
            remote.opener=Opener()
            return remote
        def account():
            if self.account is None:return None,(jsonify(error="AUTH_REQUIRED"),401)
            return self.account,None
        def charge(acc,raw):
            self.events.append("charge")
            self.assertIn(raw,RAW.values())
            return {"allowed":True,"remaining":None if acc["rakan_pembangun"] else 4}
        app=Flask("production")
        app.register_blueprint(w.make_blueprint(relay_factory=relay,get_account=account,charge=charge))
        self.c=app.test_client()
    def available(self,sel=SEL):
        return self.c.get(w.ROOT+"/availability",query_string=sel)
    def download(self,fmt="word",sel=SEL,rid=RID,origin=w.ORIGIN):
        return self.c.post(w.ROOT+"/download",json={"selection":sel,"format":fmt,"release_id":rid},
                           headers={"Origin":origin})
    def test_exact_manifest_and_read_only_meta(self):
        out=self.available()
        self.assertEqual(out.status_code,200)
        self.assertEqual(out.json,{"available":True,"status":"READY","formats":["word","pdf"],"release_id":RID})
        self.assertNotIn(b"fixture-private",out.data)
        self.assertNotIn("charge",self.events)
        self.assertEqual(self.events,["reader",("confirm","word"),("confirm","pdf")])
    def test_paid_exact_word_and_pdf(self):
        for fmt in RAW:
            out=self.download(fmt)
            self.assertEqual(out.status_code,200)
            self.assertEqual(out.data,RAW[fmt])
            self.assertEqual(out.headers["Content-Type"],c.FORMATS[fmt])
            self.assertIn("attachment",out.headers["Content-Disposition"])
            self.assertEqual(out.headers["X-RPH-Release"],RID)
            self.assertIn("no-store",out.headers["Cache-Control"])
            self.assertNotIn("X-RPH-Trial-Remaining",out.headers)
        self.assertEqual(self.events.count("charge"),2)
    def test_never_fallback_or_charge_wrong_selection(self):
        wrong={**SEL,"lesson":"pdp-007"}
        self.assertEqual(self.available(wrong).status_code,404)
        self.assertEqual(self.download(sel=wrong).status_code,404)
        self.assertEqual(self.download(rid="c"*64).status_code,404)
        self.assertEqual(self.events,[])
    def test_no_anonymous_or_cross_origin_access(self):
        self.account=None
        self.assertEqual(self.available().status_code,401)
        self.assertEqual(self.download().status_code,401)
        self.account=AUTH.copy()
        self.assertEqual(self.download(origin="https://example.com").status_code,403)
        self.assertEqual(self.events,[])
    def test_exhausted_and_trial(self):
        self.account={**AUTH,"rakan_pembangun":False,"free_remaining":0}
        self.assertEqual(self.available().status_code,403)
        self.assertEqual(self.download().json["code"],"FREE_TRIAL_EXHAUSTED")
        self.assertEqual(self.events,[])
        self.account["free_remaining"]=5
        out=self.download("pdf")
        self.assertEqual(out.status_code,200)
        self.assertEqual(out.headers["X-RPH-Trial-Remaining"],"4")
        self.assertEqual(out.headers["X-RPH-Access-Mode"],"trial")
    def test_corruption_no_charge(self):
        self.corrupted=True
        self.assertEqual(self.download().status_code,503)
        self.assertNotIn("charge",self.events)
    def test_private_relay_rejects_public_requests(self):
        r=self.relay_client.post(b.ROOT+"/download",json={"selection":SEL,"format":"pdf","release_id":RID})
        self.assertEqual(r.status_code,404)
        self.assertEqual(self.events,[])
    def test_unconfigured_no_offer(self):
        app=Flask("closed")
        def missing():raise FileNotFoundError("fixture")
        app.register_blueprint(w.make_blueprint(relay_factory=missing))
        self.assertEqual(app.test_client().get(w.ROOT+"/availability",query_string=SEL).status_code,404)
    def test_bad_selection_never_read(self):
        self.assertEqual(self.c.get(w.ROOT+"/availability",query_string={**SEL,"file":"some-drive-id"}).status_code,400)
        self.assertEqual(self.download(fmt="zip").status_code,400)
        self.assertEqual(self.events,[])
    def test_draft_hold_duplicate_and_unreviewed_catalog(self):
        def catalog(data):
            with patch.object(Path,"open",return_value=io.BytesIO(json.dumps(data).encode())):
                return c.load_catalog("/unused")
        self.assertEqual(catalog(MANIFEST),self.catalog)
        for status in ["DRAF","HOLD","QA_HOLD","OTHER"]:
            self.assertEqual(catalog({"schema":1,"entries":[{**MANIFEST["entries"][0],"status":status}]}),{})
        self.assertEqual(catalog({"schema":1,"entries":[{**MANIFEST["entries"][0],"review":{**MANIFEST["entries"][0]["review"],"owner_approved":False}}]}),{})
        with self.assertRaises(ValueError):
            catalog({"schema":1,"entries":MANIFEST["entries"]*2})
    def test_invalid_file_pin(self):
        entry={**MANIFEST["entries"][0],"files":{"word":{**FILES["word"],"size":True},"pdf":FILES["pdf"]}}
        with patch.object(Path,"open",return_value=io.BytesIO(json.dumps({"schema":1,"entries":[entry]}).encode())):
            with self.assertRaises(ValueError):c.load_catalog("/unused")

if __name__=="__main__":
    unittest.main()
