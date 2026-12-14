"""Synthetic browser smoke; no real user credentials or production mutations."""
import threading
import unittest
from uuid import uuid4
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright, expect
from tools.run_web_production import app
from web.teacher_workspace import TYPES, word_document

class WorkspaceBrowser(unittest.TestCase):
    def test_mobile_dashboard_and_certificate_workflow(self):
        server=make_server("127.0.0.1",0,app)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.shutdown)
        origin=f"http://127.0.0.1:{server.server_port}"
        records=[]
        def mocked(route):
            path=route.request.url.split("?")[0].removeprefix(origin)
            if path=="/api/auth/telegram/session":
                data={"authenticated":True,"rph_access_mode":"paid","status":"Rakan Pembangun"}
            elif path=="/api/web/rph/hari-ini":
                data={"entries":[{"subject":"Matematik","class_name":"2 Bestari","start":"08:00","end":"09:00","progress":{"":{"completed":3}}}],"closure":"","weekend":False}
            elif path=="/api/erph/availability":data={"enabled":True}
            elif path=="/api/erph/records":data={"items":[{"status":"saved"}]}
            elif path=="/api/web/teacher-workspace/pbd-count":data={"count":2,"more":False}
            elif path=="/api/web/teacher-workspace/templates":data={"types":TYPES,"can_manage":True}
            elif path.startswith("/api/web/teacher-workspace/records"):
                if path.endswith("/word"):
                    route.fulfill(status=200,body=word_document(records[0]).read(),content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                    return
                if route.request.method in ("POST","PUT"):
                    rec=route.request.post_data_json
                    rec.update(id=str(uuid4()),version=str(uuid4()))
                    records[:]=[rec];data={"item":rec}
                else:data={"items":records,"more":False}
            else:
                route.fulfill(status=503,json={"error":"Synthetic test unavailable"});return
            route.fulfill(status=200,json=data)
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
            with browser.new_context(viewport={"width":390,"height":844},accept_downloads=True) as context:
                page=context.new_page()
                page.route("**/api/**",mocked)
                page.route("https://**",lambda route:route.abort())
                page.goto(origin,wait_until="domcontentloaded")
                expect(page.locator("#view-guide")).to_be_visible(timeout=15000)
                expect(page.locator("#rakan-header-promo")).to_be_visible()
                expect(page.locator('aside [data-web-view="payment"]')).to_have_text("💳 Bayaran & Status")
                expect(page.locator("aside #erph-private-entry")).to_be_visible()
                expect(page.locator("#guide-shortcuts")).to_have_count(0)
                for view, href in (("today","/menu/rph-pantas"),("rph","/menu/sediakan-rph"),("rpt","/menu/rpt-2027")):
                    expect(page.locator(f"aside [data-web-view='{view}']")).to_have_attribute("href",href)
                expect(page.locator("#view-daily-dashboard")).to_be_hidden()
                dash_tab=page.locator('#sidebar-more [data-web-view="daily-dashboard"]')
                expect(dash_tab).to_be_hidden()
                page.locator("aside [data-web-view='rpt']").click()
                expect(page.locator("#view-rpt")).to_be_visible()
                expect(page.locator("#guide-shortcuts")).to_have_count(0)
                page.locator('#sidebar-more summary').click()
                dash_tab.click()
                expect(page.locator("#view-daily-dashboard")).to_be_visible()
                for key,value in (("tw-slots","1"),("tw-complete","1"),("tw-pbd","2"),("tw-erph","1")):
                    expect(page.locator("#"+key)).to_have_text(value,timeout=15000)
                page.locator('[data-web-view="teacher-tasks"]').click()
                expect(page.locator("#view-teacher-tasks")).to_be_visible()
                expect(page.locator("#tw-kind option")).to_have_count(9)
                page.locator("#tw-kind").select_option("certificate")
                page.locator("#tw-title").fill("Sijil program")
                for i,value in enumerate(["Sekolah contoh","Penyertaan","Ali\nMei","Guru Besar"]):
                    page.locator("#tw-field-"+str(i)).fill(value)
                page.locator("#tw-save").click()
                expect(page.locator("#tw-save-note")).to_have_text("Rekod berjaya disimpan.")
                with page.expect_download() as download:
                    page.locator("#tw-records").get_by_text("Muat turun Word").click()
                self.assertEqual(download.value.suggested_filename,"certificate_CikguLaju.docx")
                self.assertEqual(len(records),1)
                page.locator("#tw-title").fill("Sijil program dipinda")
                page.locator("#tw-save").click()
                expect(page.locator("#tw-records").get_by_text("Sijil program dipinda",exact=True)).to_be_visible()
                page.locator('[data-web-view="guide"]').click()
                expect(page.locator("#view-guide")).to_be_visible()
                page.route(origin+"/erph",lambda route:route.fulfill(body="e-RPH demo"))
                page.locator("aside #erph-private-entry").click()
                expect(page).to_have_url(origin+"/erph")
            browser.close()
