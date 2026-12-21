"""Execute actual legacy ZIP handler body with injected HTTP/storage/account test doubles."""
import ast
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

BASE = "https://cikgulaju-web.onrender.com"
KEY = ("kssr", "2", "MATH")
PAYLOAD = dict(zip(("curriculum", "year", "subject"), KEY))
PACK = ("/signed/test", "math.zip", 111, 5000, "a"*64)
PIN = PACK[-1]

class LegacyRakanZipTests(unittest.TestCase):
    def setUp(self):
        self.account = {"rakan_pembangun": True, "telegram_user_id": 41}
        self.config = {"account_backend":"supabase"}
        self.ready = True
        self.rpc_result = True
        self.calls = []
        self.signs = []
        self.error = None
        def rpc(config, path, body):
            self.calls.append((path, dict(body)))
            if self.error: raise self.error
            return self.rpc_result
        def sign(config,path,filename):
            self.signs.append((path,filename))
            return "https://storage.example.invalid/private"
        source=Path(__file__).resolve().parents[1]/"web/rph_partner_zip.py"
        tree=ast.parse(source.read_text())
        blueprint=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="make_blueprint")
        node=next(n for n in blueprint.body if isinstance(n,ast.FunctionDef) and n.name=="pack")
        node.decorator_list=[]
        self.env=dict(jsonify=lambda **kw:kw,os=os,ORIGIN=BASE,PACKS={KEY:PACK},
          _bright_drive=SimpleNamespace(SELECTION=(),enabled=lambda:False),
          _account=lambda:(self.account,None),_config=lambda:self.config,pack_ready=lambda *a:self.ready,
          _layout_pack=lambda *a:(PACK,"asal"),_signed=sign,_post=rpc)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),"exec"),self.env)
    def post(self,payload=PAYLOAD,origin=BASE,method="POST"):
        self.env["request"]=SimpleNamespace(method=method,headers={"Origin":origin},
          content_length=100,args=payload,get_json=lambda **kw:payload)
        response=self.env["pack"]()
        return response if isinstance(response,tuple) else (response,200)
    def test_twelve_downloads_have_no_caller_daily_cap_and_each_is_audited(self):
        for _ in range(12):
            body,status=self.post()
            self.assertEqual(status,200)
            self.assertEqual(body["sha256"],PIN)
        self.assertEqual(self.calls,[("/rest/v1/rpc/cikgulaju_reserve_partner_word_zip",{"p_uid":41})]*12)
    def test_rpc_unconfirmed_fails_closed_without_url(self):
        for value in (False,None,"true",1):
            self.rpc_result=value
            body,status=self.post()
            self.assertEqual(status,503)
            self.assertNotIn("url",body)
            self.assertNotIn("Had 5",body["error"])
        self.error=ValueError("unavailable")
        self.assertEqual(self.post()[1],503)
    def test_non_rakan_or_invalid_uid_never_sign_or_audit(self):
        for account in ({"rakan_pembangun":False,"telegram_user_id":41},
                        {"rakan_pembangun":None,"telegram_user_id":41},
                        {"rakan_pembangun":True,"telegram_user_id":0},
                        {"rakan_pembangun":True,"telegram_user_id":True}):
            self.account=account
            self.assertEqual(self.post()[1],403)
        self.assertEqual(self.calls,[])
        self.assertEqual(self.signs,[])
    def test_unavailable_asset_unknown_selection_wrong_origin_or_backend_never_audit(self):
        self.assertEqual(self.post(origin="https://example.invalid")[1],400)
        self.assertEqual(self.post({**PAYLOAD,"year":"99"})[1],404)
        self.ready=False
        self.assertEqual(self.post()[1],404)
        self.ready=True
        self.config={"account_backend":"other"}
        self.assertEqual(self.post()[1],503)
        self.assertEqual(self.calls,[])
        self.assertEqual(self.signs,[])
    def test_get_availability_never_audits(self):
        body,status=self.post(method="GET")
        self.assertEqual(status,200)
        self.assertTrue(body["available"])
        self.assertEqual(self.calls,[])

if __name__=="__main__":
    unittest.main()
