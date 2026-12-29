import hashlib,json,unittest
from unittest.mock import patch
from flask import Flask
from tools import drive_delivery_v1_broker as b
class BrokerCase(unittest.TestCase):
 def setUp(self):
    self.original=dict(b.PINS)
    self.data=b"PK\x03\x04example"
    # Keep actual catalogue aliases but synthetic IDs/bytes to test authorization.
    self.pins={k:dict(v,bytes=len(self.data),sha256=hashlib.sha256(self.data).hexdigest()) for k,v in self.original.items()}
    self.pin_patch=patch.object(b,"PINS",self.pins);self.pin_patch.start();self.addCleanup(self.pin_patch.stop)
    self.key="a"*64;self.alias=next(iter(self.pins));self.ids={k:("synthetic_drive_id_"+str(i)+"z") for i,k in enumerate(self.pins)}
    self.env={"RENDER_SERVICE_NAME":b.SERVICE,b.FLAG:"1",b.RELAY_KEY:self.key,b.FILE_MAP:json.dumps(self.ids)}
    self.calls=[]
    def reader(asset):
      self.calls.append(asset)
      return [self.data]
    self.app=Flask(__name__);assert b.install(self.app,self.env,reader)
    self.c=self.app.test_client();self.path=b.ROUTE+self.alias;self.headers={"Authorization":"Bearer "+self.key}
 def test_seven_fixed_pins(self):
    self.assertEqual(len(self.original),7);self.assertEqual(sum(v["bytes"] for v in self.original.values()),49309526)
    self.assertTrue(all("drive_id" not in v for v in self.original.values()))
 def test_auth_and_exact_attachment(self):
    with self.c.post(self.path,headers=self.headers) as r:
      self.assertEqual(r.status_code,200);self.assertEqual(r.data,self.data);self.assertIn("attachment",r.headers["Content-Disposition"])
      self.assertEqual(r.headers["Cache-Control"],"private, no-store")
    self.assertEqual(self.calls[0].drive_id,self.ids[self.alias])
 def test_no_key_wrong_key(self):
    for headers in ({},{"Authorization":"Bearer "+"b"*64}):
      self.assertEqual(self.c.post(self.path,headers=headers).status_code,404)
    self.assertEqual(self.calls,[])
 def test_unknown_alias_and_get(self):
    self.assertEqual(self.c.post(b.ROUTE+self.ids[self.alias],headers=self.headers).status_code,404)
    self.assertEqual(self.c.get(self.path,headers=self.headers).status_code,405)
    self.assertEqual(self.calls,[])
 def test_no_query_or_payload(self):
    self.assertEqual(self.c.post(self.path+"?id=x",headers=self.headers).status_code,404)
    self.assertEqual(self.c.post(self.path,data=b"x",headers=self.headers).status_code,404)
    self.assertFalse(self.calls)
 def test_disable_and_wrong_service(self):
    for env in ({**self.env,b.FLAG:"0"},{**self.env,"RENDER_SERVICE_NAME":"cikgulaju-web"}):
      app=Flask(__name__);self.assertFalse(b.install(app,env,lambda x:[self.data]))
      self.assertEqual(app.test_client().post(self.path,headers=self.headers).status_code,404)
    self.env[b.FLAG]="0";self.assertEqual(self.c.post(self.path,headers=self.headers).status_code,404)
 def test_manifest_must_be_exact_and_unique(self):
    for ids in ({},{**self.ids,"extra":"invalid"},dict.fromkeys(self.ids,"same_synthetic_id_12345")):
      self.env[b.FILE_MAP]=json.dumps(ids);self.assertEqual(self.c.post(self.path,headers=self.headers).status_code,503)
    self.assertEqual(self.calls,[])
 def test_digest_mismatch_size_mismatch(self):
    for data in (b"x"*len(self.data),b"small",b"x"*(len(self.data)+1)):
      self.data=data;self.assertEqual(self.c.post(self.path,headers=self.headers).status_code,503)
if __name__=="__main__":unittest.main()
