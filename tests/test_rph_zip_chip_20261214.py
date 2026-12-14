import copy
import json
import unittest
from base64 import b64encode
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from flask import Flask
from web.rph_zip_chip import (Order, PaymentMismatch, authenticated_callback,
                              checkout_for, create_payload, confirmed_payment, confirm_callback)
from web import rph_zip_chip_web as api

OID="00000000-0000-4000-8000-000000000001"
BRAND="00000000-0000-4000-8000-000000000002"
PID="00000000-0000-4000-8000-000000000003"
KEY=("kssr","4","MATH")
BASE=api.PREFIX
ORIGIN={"Origin":api.BASE}
EMAIL="buyer@example.test"
def paid(test=True,**changes):
    return {"id":PID,"brand_id":BRAND,"type":"purchase","status":"paid","is_test":test,
            "reference":"cikgulaju-zip-"+OID,"marked_as_paid":False,
            "purchase":{"currency":"MYR","total":500},
            "payment":{"amount":500,"currency":"MYR","paid_on":1797250500},**changes}

class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        cls.pub=cls.key.public_key().public_bytes(serialization.Encoding.PEM,
                                                serialization.PublicFormat.SubjectPublicKeyInfo)
    def encoded(self,obj):
        raw=json.dumps(obj,separators=(",",":")).encode()
        sig=b64encode(self.key.sign(raw,padding.PKCS1v15(),hashes.SHA256())).decode()
        return raw,sig
    def test_checkout_destination_and_amount_are_fixed(self):
        o=Order(OID,BRAND,True)
        p=create_payload(o,EMAIL,api.BASE,"duitnow_qr")
        self.assertEqual(p["purchase"]["products"][0]["price"],500)
        self.assertEqual(p["purchase"]["currency"],"MYR")
        self.assertEqual(p["client"],{"email":EMAIL})
        self.assertIn(OID,p["success_redirect"])
        good=paid(status="created",payment=None,checkout_url=f"https://gate.chip-in.asia/p/{PID}/")
        self.assertEqual(checkout_for(o,good)[0],PID)
        for url in (f"https://gate.chip-in.asia.evil.test/p/{PID}/",
                    f"https://gate.chip-in.asia/p/{OID}/",f"https://gate.chip-in.asia/p/{PID}/?redirect=x"):
            with self.assertRaises(PaymentMismatch):checkout_for(o,{**good,"checkout_url":url})
    def test_confirm_rejects_wrong_amount_brand_mode_reference_pending_and_manual_mark(self):
        o=Order(OID,BRAND,True,PID)
        self.assertEqual(confirmed_payment(o,paid()),PID)
        for payload in (paid(is_test=False),paid(brand_id=OID),paid(marked_as_paid=True),
                        paid(reference="other"),paid(status="pending_execute"),
                        paid(payment={"amount":499,"currency":"MYR","paid_on":1797250500}),
                        paid(payment={"amount":500,"currency":"USD","paid_on":1797250500}),
                        paid(purchase={"currency":"MYR","total":1000})):
            with self.subTest(payload=payload),self.assertRaises(PaymentMismatch):
                confirmed_payment(o,payload)
    def test_callback_signature_and_authoritative_fetch(self):
        o=Order(OID,BRAND,True,PID)
        raw,sig=self.encoded(paid())
        self.assertEqual(authenticated_callback(raw,sig,self.pub)["id"],PID)
        with self.assertRaises(PaymentMismatch):
            authenticated_callback(raw+b" ",sig,self.pub)
        self.assertEqual(confirm_callback(o,raw,sig,self.pub,lambda _:paid()),PID)
        with self.assertRaises(PaymentMismatch):
            confirm_callback(o,raw,sig,self.pub,lambda _:paid(status="refunded"))
    def test_webhook_is_idempotent_and_sandbox_never_downloads_production_files(self):
        row={"id":OID,"set_key":"/".join(KEY),"buyer_id":31,"archive_sha":"a"*64,
             "amount_sen":500,"currency":"MYR","status":"pending","provider_purchase_id":PID,
             "provider_brand_id":BRAND,"is_test":True}
        writes=[]
        def mutate(conf,method,filters,body):
            self.assertEqual(method,"PATCH")
            self.assertEqual(filters["status"],"eq.pending")
            row.update(body);writes.append(body)
            return [dict(row)]
        app=Flask(__name__)
        app.register_blueprint(api.make_chip_blueprint({KEY:("/m","m.zip",117,10,"a"*64)},
                                 lambda conf,k:True,lambda *a:self.fail("sandbox signed an archive")))
        c=app.test_client()
        cfg=(BRAND,True,"k"*30,self.pub,"duitnow_qr")
        import contextlib
        with contextlib.ExitStack() as stack:
            for name,patcher in {
                "_on":patch.object(api,"_on",return_value=True),
                "_gateway_settings":patch.object(api,"_gateway_settings",return_value=cfg),
                "_config":patch.object(api,"_config",return_value={}),
                "_order":patch.object(api,"_order",side_effect=lambda conf,oid=None,uid=None,purchase_id=None:dict(row) if uid in (None,31) else None),
                "_rows":patch.object(api,"_rows",side_effect=mutate),
                "request_json":patch.object(api,"request_json",return_value=paid()),
                "buyer_gate":patch.object(api,"buyer_gate",return_value=({},31,{})),
            }.items():
                stack.enter_context(patcher)
            raw,sig=self.encoded(paid())
            self.assertEqual(c.post(BASE+"/callback",data=raw,headers={"X-Signature":"fake"}).status_code,403)
            self.assertEqual(row["status"],"pending")
            self.assertEqual(c.post(BASE+"/callback",data=raw,headers={"X-Signature":sig}).status_code,204)
            self.assertEqual(c.post(BASE+"/callback",data=raw,headers={"X-Signature":sig}).status_code,204)
            self.assertEqual(len(writes),1)
            self.assertEqual(c.post(f"{BASE}/{OID}/download",json={},headers=ORIGIN).status_code,403)
            with patch.object(api,"buyer_gate",return_value=({},32,{})):
                self.assertEqual(c.post(f"{BASE}/{OID}/download",json={},headers=ORIGIN).status_code,404)

if __name__=="__main__":
    unittest.main()
