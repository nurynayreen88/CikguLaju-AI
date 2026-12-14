from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
import os

from flask import Flask
from web.web_payment_routes import bp, PRICE_SWITCH, _web_price

NAME = "web.web_payment_routes."
CATALOG = {"mode":"manual_receipt_review", "telegram_bot_id":"123456789",
           "progress_percentage":"1.2%", "rakan_open":True,
           "plans":[{"code":"rakan_pembangun","amount":"20.00"}]}
ORIGIN = "https://cikgulaju-web.onrender.com"

class AtCutoff(TestCase):
    def client_at(self, now, **mocks):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return now.astimezone(tz)
        es = self.enterContext(ExitStack())
        app = Flask(__name__)
        app.register_blueprint(bp)
        es.enter_context(patch.dict(os.environ, {
            "CIKGULAJU_WEB_BOT_TOKEN":"123456789:abcdefghijklmnopqrstuvwxyz"}))
        patches = dict(datetime=Clock, _auth=(object(),712,None), _existing=[],
                       _is_member=False, _source=CATALOG, _audit_payment=None,
                       _optional_web_receipt_notice=False)
        patches.update(mocks)
        for key, value in patches.items():
            es.enter_context(patch(NAME+key, return_value=value) if key!="datetime"
                             else patch(NAME+key, value))
        return app.test_client(), es

    def test_public_script_is_served(self):
        client, es=self.client_at(PRICE_SWITCH)
        with es:
            r=client.get("/assets/rakan-countdown.js")
            self.assertEqual(r.status_code,200)
            self.assertIn("javascript",r.content_type)
            self.assertIn(b"data-rakan-clock",r.data)
            r.close()

    def test_boundary_is_exact(self):
        self.assertEqual(PRICE_SWITCH.isoformat(), "2026-12-16T16:00:00+00:00")
        self.assertEqual(_web_price(PRICE_SWITCH-timedelta(microseconds=1)), "20.00")
        self.assertEqual(_web_price(PRICE_SWITCH), "30.00")
        self.assertEqual(_web_price(PRICE_SWITCH-timedelta(days=2)), "20.00")

    def test_same_amount_in_public_clock_catalog_and_fallback(self):
        for now, amount in [(PRICE_SWITCH-timedelta(seconds=1),"20.00"),
                            (PRICE_SWITCH,"30.00")]:
            with self.subTest(amount=amount):
                client, es=self.client_at(now)
                with es:
                    self.assertEqual(client.get("/api/web/rakan-price").json["amount"],amount)
                    self.assertIn("no-store",client.get("/api/web/rakan-price").headers["Cache-Control"])
                    self.assertEqual(client.get("/api/web/payment/catalog").json["plans"][0]["amount"],amount)
                    self.assertEqual(client.get("/api/web/payment/status").json["receipt_plan"]["amount"],amount)

    def test_proofs_store_correct_amount_and_stale_form_is_rejected(self):
        before=PRICE_SWITCH-timedelta(seconds=1)
        cases=[(before,"rakan_pembangun","20.00"),(before,"rakan_pembangun_rm30",None),
               (PRICE_SWITCH,"rakan_pembangun_rm30","30.00"),
               (PRICE_SWITCH,"rakan_pembangun_rm20_sebelum","20.00"),
               (PRICE_SWITCH,"rakan_pembangun",None)]
        for now, plan, amount in cases:
            with self.subTest(plan=plan, amount=amount):
                client, es=self.client_at(now)
                with es:
                    storage=es.enter_context(patch(NAME+"_private_receipt_storage"))
                    def insert(*args, body, **kw):
                        return [dict(body,id=7)]
                    saved=es.enter_context(patch(NAME+"_payment_rest",side_effect=insert))
                    r=client.post("/api/web/payment/receipt",base_url=ORIGIN,headers={"Origin":ORIGIN},
                        data={"plan":plan,"receipt":(BytesIO(b"%PDF-"+b"a"*2020),"resit.pdf")})
                    self.assertEqual(r.status_code,201 if amount else 409,r.json)
                    if amount:
                        storage.assert_called_once()
                        self.assertEqual(saved.call_args.kwargs["body"]["amount"],amount)
                    else:
                        storage.assert_not_called()
                        saved.assert_not_called()

    def test_member_never_gets_new_checkout(self):
        client, es=self.client_at(PRICE_SWITCH,_is_member=True)
        with es:
            order=client.get("/api/web/payment/catalog").json
            self.assertTrue(order["already_member"])
            self.assertFalse(order["qr_available"])
            self.assertEqual(client.get("/api/web/payment/qr").status_code,409)

    def test_admin_must_confirm_actual_legacy_transfer_time(self):
        client, es=self.client_at(PRICE_SWITCH)
        with es:
            es.enter_context(patch(NAME+"_admin_payment_auth",return_value=(object(),1,None)))
            es.enter_context(patch(NAME+"_admin_payment_rows",return_value=[{"amount":"20.00","proof_web_path":"private"}]))
            review=es.enter_context(patch(NAME+"_review_rakan",return_value={"status":"approved"}))
            data={"payer":"712","receipt_at":PRICE_SWITCH.isoformat(),"decision":"approved"}
            url="/api/web/admin/payments/7/review"
            fail=client.post(url,base_url=ORIGIN,headers={"Origin":ORIGIN},json=data)
            self.assertEqual(fail.status_code,409)
            review.assert_not_called()
            passed=client.post(url,base_url=ORIGIN,headers={"Origin":ORIGIN},
                               json=dict(data,verified_early_transfer=True))
            self.assertEqual(passed.status_code,200)

    def test_countdown_clock_switches_already_open_page(self):
        import shutil, subprocess
        if not shutil.which("node"):
            self.skipTest("Node is required")
        code = r"""
const assert=require("node:assert/strict"), vm=require("node:vm"), fs=require("node:fs");
const timer={}, box={hidden:true}, price={}, heading={};
let elapsed=0, tick, stopped=false, refreshed=0;
vm.runInNewContext(fs.readFileSync("web_v1_static_preview/rakan-countdown.js","utf8"),{
  document:{querySelectorAll:s=>({"[data-rakan-clock]":[timer],"[data-rakan-countdown]":[box],
    "[data-rakan-current-price]":[price],"[data-rakan-promo-heading]":[heading]})[s],
    querySelector:()=>({})},
  fetch:async()=>({ok:true,json:async()=>({switch_at:"2026-12-16T16:00:00Z",
    server_now:"2026-12-16T15:59:58Z",amount:"20.00"})}),
  performance:{now:()=>elapsed}, setInterval:f=>{tick=f;return 55},
  clearInterval:()=>{stopped=true}, loadWebPayments:()=>{refreshed++}
});
setImmediate(()=>{
  assert.equal(timer.textContent,"00:00:02");assert.equal(box.hidden,false);
  assert.equal(price.textContent,"RM20 sekali bayar");
  elapsed=2000;tick();
  assert.equal(price.textContent,"RM30 sekali bayar");assert.equal(box.hidden,true);
  assert.equal(stopped,true);assert.equal(refreshed,1);
});
"""
        subprocess.run(["node", "-e", code],check=True,timeout=10)
