"""Browser check for the post-login payment card; no real payment or login."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import unittest
from playwright.sync_api import expect,sync_playwright

WEB=Path(__file__).resolve().parents[1]/"web_v1_static_preview"
HOST="https://cikgulaju-guide.test"

class PostLoginPaymentGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright=sync_playwright().start()
        exe=os.environ.get("CIKGULAJU_QA_CHROMIUM")
        cls.browser=cls.playwright.chromium.launch(headless=True, **({"executable_path":exe} if exe else {}))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def launch(self,width,logged=True,pending=False,active=False,after=False):
        page=self.browser.new_page(viewport={"width":width,"height":800})
        self.addCleanup(page.close)
        payments=[]
        def handler(route):
            req=route.request
            url=urlsplit(req.url)
            if url.netloc!=urlsplit(HOST).netloc:
                route.abort();return
            path=url.path
            def as_json(value,status=200):
                route.fulfill(status=status,content_type="application/json",body=json.dumps(value))
            if path=="/":
                route.fulfill(content_type="text/html",body=(WEB/"index.html").read_text())
            elif path=="/assets/web-payment.js":
                route.fulfill(content_type="application/javascript",body=(WEB/"web-payment.js").read_text())
            elif path=="/assets/rakan-countdown.js":
                route.fulfill(content_type="application/javascript",body=(WEB/"rakan-countdown.js").read_text())
            elif path=="/api/web/rakan-price":
                as_json({"amount":"30.00" if after else "20.00",
                         "switch_at":"2026-12-16T16:00:00+00:00",
                         "server_now":"2026-12-16T16:00:00+00:00" if after else "2026-12-14T15:00:00+00:00"})
            elif path=="/api/auth/telegram/session":
                as_json({"rph_access_mode":"paid" if active else "trial","rph_trial_remaining":10},200 if logged else 401)
            elif path=="/api/auth/capabilities":
                as_json({"telegram_widget_enabled":False})
            elif path.startswith("/api/web/payment/"):
                payments.append((req.method,path))
                if path.endswith("/catalog"):
                    as_json({"plans":[{"code":"rakan_pembangun","amount":"30.00" if after else "20.00","description":"Pakej ujian"}],
                             "progress_percentage":"16.4%","rakan_open":True,"already_member":active,
                             "status":{"pending":pending,"id":17,"amount":"20.00"}})
                else:
                    as_json({"error":"Mock: no real QR or receipt"},503)
            elif path.endswith(".js"):
                route.fulfill(content_type="application/javascript",body="")
            else:
                as_json({},404)
        page.route("**/*",handler)
        page.goto(HOST,wait_until="domcontentloaded")
        return page,payments

    def test_phone_and_desktop_card_then_existing_payment_view(self):
        for width in (320,390,1280):
            with self.subTest(width=width):
                page,calls=self.launch(width)
                card=page.get_by_role("region",name="Promosi Rakan Pembangun akan tamat")
                expect(card).to_be_visible()
                expect(card).to_contain_text("akan tamat")
                expect(card).to_contain_text("RM20 sekali bayar")
                expect(page.locator("header.site-header + #rakan-header-countdown")).to_be_visible()
                self.assertEqual(calls,[])
                self.assertTrue(page.evaluate('''() => {
                  const r=document.querySelector('#guide-payment').getBoundingClientRect();
                  const a=document.querySelector('#guide-payment a').getBoundingClientRect();
                  return r.left>=0 && r.right<=innerWidth && a.height>=44;
                }'''))
                profile=page.get_by_role("region",name="Lengkapkan profil, mudahkan penyediaan RPH")
                expect(profile).to_be_visible()
                expect(profile).to_contain_text("daripada jadual")
                profile_link=profile.get_by_role("link",name="Buka Profil & Akses")
                expect(profile_link).to_have_attribute("href","/menu/profil")
                profile_link.click()
                expect(page.locator("#view-account")).to_be_visible()
                expect(page.locator("#view-account-heading")).to_be_focused()
                for view in ("rph", "rpt", "chat"):
                    page.locator(f'aside [data-web-view="{view}"]').click()
                    expect(page.locator(f"#view-{view}")).to_be_visible()
                    expect(card).to_be_visible()
                    expect(profile).to_be_visible()
                self.assertEqual(calls, [])
                page.locator("#guide-payment").get_by_role("link",name="Buka Bayaran & Status").click()
                expect(page.locator("#view-payment")).to_be_visible()
                expect(page.locator("#view-payment-heading")).to_be_focused()
                expect(card).to_be_visible()
                info=page.get_by_role("region",name="Langganan untuk pengguna baharu")
                expect(info).to_be_visible()
                expect(profile).to_be_visible()
                expect(info).to_contain_text("Kod QR DuitNow kekal sama")
                for rate in ("RM10", "RM80", "RM60"):
                    expect(info).to_contain_text(rate)
                expect(info).to_contain_text("Langganan belum dibuka")
                expect(info.get_by_role("link")).to_have_count(0)
                expect(info.get_by_role("button")).to_have_count(0)
                expect(page.locator("#payment-plan")).to_have_value("rakan_pembangun")
                expect(page.locator("#web-payment-status")).to_contain_text("tersedia")
                expect(page.locator("#payment-entry")).to_be_visible()
                self.assertEqual(calls[0],("GET","/api/web/payment/catalog"))
                self.assertTrue(all(method=="GET" for method,_ in calls))
                page.get_by_role("link",name="Panduan",exact=True).click()
                expect(card).to_be_visible()

    def test_pending_or_paid_never_opens_a_new_payment_from_the_card(self):
        for pending,active,text in ((True,False,"MENUNGGU PENGESAHAN"),(False,True,"sudah AKTIF")):
            with self.subTest(pending=pending,active=active):
                page,calls=self.launch(390,pending=pending,active=active)
                page.locator("#guide-payment").get_by_role("link",name="Buka Bayaran & Status").click()
                expect(page.locator("#web-payment-status")).to_contain_text(text)
                expect(page.locator("#payment-entry")).to_be_hidden()
                self.assertEqual(calls,[("GET","/api/web/payment/catalog")])

    def test_signed_out_does_not_see_payment_card_or_load_offer(self):
        page,calls=self.launch(390,logged=False)
        expect(page.locator("#login-status")).to_contain_text("belum diaktifkan")
        expect(page.locator("#guide-payment")).to_be_hidden()
        bar=page.locator("header.site-header + #rakan-header-countdown")
        expect(bar).to_be_visible()
        expect(bar).to_contain_text("17 Disember 2026")
        expect(bar.get_by_role("timer")).to_contain_text("2 hari")
        self.assertEqual(page.locator("[data-rakan-countdown]:visible").count(), 1)
        expect(page.locator("#profile-banner")).to_be_hidden()
        self.assertEqual(calls,[])

    def test_rm30_after_cutoff_and_existing_rm20_proof_option(self):
        page,calls=self.launch(390,after=True)
        card=page.locator("#guide-payment")
        expect(card).to_contain_text("RM30 sekali bayar")
        expect(page.locator("#rakan-header-countdown")).to_be_hidden()
        card.get_by_role("link",name="Buka Bayaran & Status").click()
        expect(page.locator("#web-payment-status")).to_contain_text("RM30.00")
        expect(page.locator("#payment-early-receipt")).to_be_visible()
        self.assertTrue(all(method=="GET" for method,_ in calls))

if __name__=="__main__":
    unittest.main()
