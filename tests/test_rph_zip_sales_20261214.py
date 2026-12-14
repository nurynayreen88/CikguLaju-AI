import hashlib
import io
import unittest
from unittest.mock import patch

from flask import Flask, abort
from web import rph_zip_sales as sale

BASE=sale.PREFIX
ORIGIN={"Origin":sale.BASE}
MTH={"curriculum":"kssr","year":"4","subject":"MATH"}
KEY=tuple(MTH.values())
OTHER=("kssr","4","ARAB")
QR=b"trusted-static-fixture"
PDF=b"%PDF-1.4\n"+b"receipt-fixture"*80
PIN="a"*64

class State:
    def __init__(self):
        self.rows={};self.uid=41;self.partner=False;self.signed=[];self.uploads={}
    def gate(self,**kw):
        return {"account_backend":"supabase"},self.uid,{"rakan_pembangun":self.partner}
    def admin(self,admin=False):
        if self.uid!=9:abort(403)
        return {"account_backend":"supabase"},self.uid
    def rest(self,c,table,method,where,body=None):
        if table!="rph_zip_orders":return []
        def filters(r):
            return all(r.get(k)==(int(v[3:]) if k=="buyer_id" else v[3:])
                       for k,v in where.items() if v.startswith("eq."))
        if method=="POST":
            if any(r["set_key"]==body["set_key"] and r["buyer_id"]==body["buyer_id"] and
                   r["status"]!="rejected" for r in self.rows.values()):
                raise sale.Conflict()
            self.rows[body["id"]]={**body,"status":"awaiting_receipt"}
            return [self.rows[body["id"]]]
        hits=[r for r in reversed(list(self.rows.values())) if filters(r)]
        if method=="PATCH":
            for r in hits:r.update(body)
        offset=int(where.get("offset",0))
        return hits[offset:offset+int(where.get("limit",50))]
    def receipt(self,c,method,path,raw=None,mime=None):
        if method=="POST": self.uploads[path]=raw
        return self.uploads[path]
    def sign(self,c,path,filename):
        self.signed.append(path)
        return "https://storage.example/temp"

class SaleTest(unittest.TestCase):
    def setUp(self):
        s=self.s=State()
        self.active=patch.dict("os.environ",{sale.SALE_ENV:"1",sale.QR_ENV:hashlib.sha256(QR).hexdigest()})
        for p in (self.active,patch.object(sale,"buyer_gate",side_effect=s.gate),patch.object(sale,"gate",side_effect=s.admin),
                  patch.object(sale,"_rest",side_effect=s.rest),patch.object(sale,"_receipt",side_effect=s.receipt),
                  patch.object(sale,"_shared_qr",return_value=(QR,"image/png")),
                  patch.object(sale,"_validate_receipt",side_effect=lambda data,mime: ".pdf" if data.startswith(b"%PDF") else ""),
                  patch.object(sale,"_rakan_receipt_exists",return_value=False)):
            p.start();self.addCleanup(p.stop)
        app=Flask(__name__)
        app.register_blueprint(sale.make_sales_blueprint({
            KEY:("/signed/m","m.zip",117,18000,PIN),
            OTHER:("/signed/a","a.zip",58,18000,"b"*64)
        },lambda cfg,key:True,s.sign))
        self.c=app.test_client()
    def post(self,url,**kw):
        return self.c.post(BASE+url,headers=ORIGIN,**kw)
    def test_suite_paid_same_set_forever_and_not_any_other_set(self):
        self.assertEqual(self.c.get(BASE,query_string=MTH).json["status"],"available")
        self.assertEqual(self.c.post(BASE+"/order",json=MTH).status_code,403)
        row=self.post("/order",json=MTH).json
        self.assertRegex(row["code"],r"^RZ[0-9A-F]{12}$")
        order="/"+row["order_id"]
        self.assertEqual(self.post("/order",json=MTH).json["order_id"],row["order_id"])
        self.assertEqual(self.c.get(BASE+order+"/qr").data,QR)
        self.assertEqual(self.post(order+"/download",json={}).status_code,403)
        self.s.uid=42
        self.assertEqual(self.c.get(BASE+order+"/qr").status_code,404)
        self.assertEqual(self.post(order+"/download",json={}).status_code,404)
        self.assertEqual(self.c.get(BASE+"/admin").status_code,403)
        self.s.uid=41
        pending=self.post(order+"/receipt",data={"receipt":(io.BytesIO(PDF),"resit.pdf")})
        self.assertEqual(pending.status_code,200,pending.data)
        self.assertEqual(pending.json["status"],"pending")
        self.assertEqual(self.c.get(BASE+order+"/qr").status_code,404)
        self.s.uid=9
        self.assertEqual(self.c.get(BASE+"/admin/link").status_code,200)
        proof=self.c.get(BASE+"/admin"+order+"/receipt")
        self.assertEqual(proof.data,PDF)
        self.assertEqual(self.post("/admin"+order+"/review",data={"decision":"approve",
            "bank_ref":"TESTZIP500"}).status_code,400)
        self.assertEqual(self.post("/admin"+order+"/review",data={"decision":"approve",
            "bank_ref":"TESTZIP500","copied_code":"RZ999999999999","verified":"1"}).status_code,400)
        self.assertEqual(self.post("/admin"+order+"/review",data={"decision":"approve",
            "bank_ref":"TESTZIP500","copied_code":row["code"],"verified":"1"}).status_code,303)
        self.s.uid=41
        with patch.dict("os.environ",{sale.SALE_ENV:"0"}):
            self.assertEqual(self.c.get(BASE,query_string=MTH).json["status"],"approved")
            self.assertEqual(self.post(order+"/download",json={}).status_code,200)
            self.assertEqual(self.post(order+"/download",json={}).status_code,200)
        self.assertEqual(self.s.signed,["/signed/m","/signed/m"])
        another=self.post("/order",json={**MTH,"subject":"ARAB"}).json["order_id"]
        self.assertEqual(self.post("/"+another+"/download",json={}).status_code,403)
    def test_psv_archive_gate_validates_private_storage_metadata(self):
        import ast
        from pathlib import Path
        tree=ast.parse(Path("web/rph_partner_zip.py").read_text())
        subset=[node for node in tree.body if
                isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PSV_ZIP" for t in node.targets)
                or isinstance(node,ast.FunctionDef) and node.name=="_psv_zip_ready"]
        mock={"BUCKET":"test-bucket","SUPABASE":"https://storage.example",
              "_settings":lambda cfg:("https://storage.example","fixture-secret")}
        exec(compile(ast.Module(body=subset,type_ignores=[]),"<metadata-only archive gate>","exec"),mock)
        self.assertEqual(set(mock["PSV_ZIP"]),{("kssr",str(y),"PSV") for y in range(2,7)})
        for key,meta in mock["PSV_ZIP"].items():
            name,_,count,size,_,etag=meta
            self.assertEqual(count,42)
            mock["_post"]=lambda *a: [{"name":name,"metadata":{"size":size,"eTag":'"'+etag+'"'}}]
            with patch("web.transisi_zip_sales._verify_bucket") as bucket:
                self.assertTrue(mock["_psv_zip_ready"]({},key))
                bucket.assert_called_once()
                mock["_post"]=lambda *a: [{"name":name,"metadata":{"size":size,"eTag":"wrong"}}]
                self.assertFalse(mock["_psv_zip_ready"]({},key))
                bucket.side_effect=sale.ProfileUnavailable("not private")
                self.assertFalse(mock["_psv_zip_ready"]({},key))

    def test_unified_admin_queue_and_review(self):
        queue=BASE+"/admin/queue"
        self.assertEqual(self.c.get(queue).status_code,403)
        count=BASE+"/admin/pending-count"
        self.assertEqual(self.c.get(count).status_code,403)
        row=self.post("/order",json=MTH).json
        order="/"+row["order_id"]
        self.assertEqual(self.post(order+"/receipt",data={"receipt":(io.BytesIO(PDF),"resit.pdf")}).status_code,200)
        self.s.uid=9
        self.assertEqual(self.c.get(count).json,{"pending":1})
        result=self.c.get(queue,query_string={"status":"pending","page":"0"})
        self.assertEqual(set(result.json["entries"][0]),{"id","set_key","order_code"})
        self.assertEqual(self.c.get(queue,query_string={"status":"approved"}).json["entries"],[])
        self.assertEqual(self.c.get(queue,query_string={"status":"invalid"}).status_code,400)
        self.assertEqual(self.c.get(queue,query_string={"page":"-1"}).status_code,400)
        response=self.c.post(BASE+"/admin"+order+"/review",
            headers={**ORIGIN,"Accept":"application/json"},
            data={"decision":"approve","bank_ref":"TESTZIP500","copied_code":row["code"],"verified":"1"})
        self.assertEqual(response.json,{"status":"approved"})
        self.assertEqual(self.c.get(queue,query_string={"status":"pending"}).json["entries"],[])
        self.assertEqual(self.c.get(count).json,{"pending":0})
        self.assertEqual(self.c.get(queue,query_string={"status":"approved"}).json["entries"][0]["id"],row["order_id"])

    def test_admin_preview_checks_real_readiness_without_writes(self):
        path=BASE+"/admin/preview"
        self.assertEqual(self.c.get(path,query_string={"set":"kssr/4/MATH"}).status_code,403)
        self.assertEqual(self.c.get(path+"/qr",query_string={"set":"kssr/4/MATH"}).status_code,403)
        self.s.uid=9
        self.s.partner=True
        p=self.c.get(path,query_string={"set":"kssr/4/MATH"})
        self.assertIn(b"117 RPH Word",p.data)
        self.assertIn(b"KOD CONTOH",p.data)
        self.assertIn(b"Jangan imbas",p.data)
        self.assertEqual(self.c.get(path+"/qr",query_string={"set":"kssr/4/MATH"}).data,QR)
        self.assertEqual(self.c.get(path+"/qr",query_string={"set":"kssr/6/NOTREAL"}).status_code,404)
        self.assertEqual(self.c.post(path,query_string={"set":"kssr/4/MATH"}).status_code,405)
        with patch.dict("os.environ",{sale.SALE_ENV:"0"}):
            self.assertNotIn(b"KOD CONTOH",self.c.get(path,query_string={"set":"kssr/4/MATH"}).data)
            self.assertEqual(self.c.get(path+"/qr",query_string={"set":"kssr/4/MATH"}).status_code,404)
        with patch.dict("os.environ",{sale.QR_ENV:PIN}):
            self.assertNotIn(b"KOD CONTOH",self.c.get(path,query_string={"set":"kssr/4/MATH"}).data)
            self.assertEqual(self.c.get(path+"/qr",query_string={"set":"kssr/4/MATH"}).status_code,503)
        self.assertEqual(self.s.rows,{})
        self.assertEqual(self.s.uploads,{})
        self.assertEqual(self.s.signed,[])

    def test_closed_wrong_qr_and_membership(self):
        with patch.dict("os.environ",{sale.SALE_ENV:"0"}):
            self.assertEqual(self.c.get(BASE,query_string=MTH).json["status"],"closed")
            self.assertEqual(self.post("/order",json=MTH).status_code,404)
        with patch.dict("os.environ",{sale.QR_ENV:PIN}):
            self.assertEqual(self.post("/order",json=MTH).status_code,503)
        self.s.partner=True
        self.assertEqual(self.post("/order",json=MTH).json["status"],"included")
        self.assertEqual(self.s.rows,{})
    def test_reject_receipt_reuse_while_allowing_a_replacement(self):
        row=self.post("/order",json=MTH).json
        order="/"+row["order_id"]
        with patch.object(sale,"_rakan_receipt_exists",return_value=True):
            self.assertEqual(self.post(order+"/receipt",data={"receipt":(io.BytesIO(PDF),"reuse.pdf")}).status_code,409)
            self.assertEqual(self.s.uploads,{})
        self.assertEqual(self.post(order+"/receipt",data={"receipt":(io.BytesIO(PDF),"good.pdf")}).status_code,200)
        self.s.uid=9
        self.assertEqual(self.post("/admin"+order+"/review",data={"decision":"reject"}).status_code,303)
        self.s.uid=41
        next_id=self.post("/order",json=MTH).json["order_id"]
        self.assertNotEqual(next_id,row["order_id"])

if __name__=="__main__":
    unittest.main()
