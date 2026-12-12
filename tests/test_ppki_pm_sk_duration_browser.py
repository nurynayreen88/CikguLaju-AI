"""Browser acceptance for the gated SK Moral 30/60-minute edition."""
import json
import os
from pathlib import Path
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "web_v1_static_preview/index.html").read_text()
INDEX = json.loads((ROOT / "web/ppki_pm_duration_manifest.json").read_text())
ASSETS = ROOT / "web_v1_static_preview"
HOST = "https://cikgulaju-moral.test"
API = "/api/pendidikan-khas/kp2027/tahun-1/rujukan/pendidikan-moral-sk-bertempoh"
INVENTORY = dict(curriculum="kp2027", stream="pendidikan-khas", year=1,
                 subject=INDEX["label"], items=INDEX["items"], duration_options=[30, 60])


class MoralDurationBrowserTests(unittest.TestCase):
    def test_moral_duration_in_actual_mobile_menu(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, executable_path=os.getenv("CHROMIUM_PATH") or None)
            for available in (False, True, "family"):
                with self.subTest(available=available):
                    live_inventory = INVENTORY
                    if available=="family":
                        extra = json.loads((ROOT / "web/ppki_pm_family_manifest.json").read_text())["items"]
                        live_inventory = dict(INVENTORY,items=INVENTORY["items"]+extra)
                    page = browser.new_page(viewport={"width":390,"height":800},accept_downloads=True)
                    calls = []
                    def serve(route):
                        path = urlsplit(route.request.url).path
                        if path == "/api/auth/telegram/session":
                            route.fulfill(json={"rph_access_mode":"paid","display_name":"Guru Ujian"})
                        elif path == API + "/available":
                            route.fulfill(status=200 if available else 404,json=live_inventory if available else {})
                        elif path == API + "/rph":
                            data = route.request.post_data_json
                            calls.append([data["lesson"],data["minutes"],data["school_type"],data["format"]])
                            is_pdf = data["format"] == "pdf"
                            route.fulfill(body=(b"%PDF-1.7\n" if is_pdf else b"PK\x03\x04") + b"x"*2048,
                                          content_type="application/pdf" if is_pdf else "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                        elif path == "/menu/sediakan-rph":
                            route.fulfill(body=HTML,content_type="text/html; charset=utf-8")
                        elif path.startswith("/assets/"):
                            a=ASSETS/Path(path).name
                            route.fulfill(status=200 if a.is_file() else 404,
                                          body=a.read_bytes() if a.is_file() else b"",
                                          content_type="application/javascript")
                        else:
                            route.fulfill(status=404,json={})
                    page.route("**/*",serve)
                    page.goto(HOST+"/menu/sediakan-rph",wait_until="domcontentloaded")
                    expect(page.locator("#workspace")).to_be_visible()
                    page.locator("[data-web-view=rph]").click()
                    page.select_option("#rph-stream","pendidikan-khas")
                    page.select_option("#curriculum","ppki_kp2027")
                    with page.expect_response("**/rujukan/pendidikan-moral-sk-bertempoh/available"):
                        page.select_option("#year","1")
                    expect(page.locator('#subject option[value="PM_PK_SK_SESI"]')).to_have_count(int(bool(available)))
                    if available:
                        page.locator("#subject-input").fill("Pendidikan Moral SK")
                        page.get_by_role("option",name=INDEX["label"],exact=True).click()
                        expect(page.locator("#unit-label")).to_have_text("Pilih Minggu")
                        expect(page.locator('#unit option[value="Minggu 26"]')).to_have_count(int(available=="family"))
                        if available=="family":
                            page.select_option("#unit","Minggu 26")
                            expect(page.locator('#lesson option[value="169"]')).to_contain_text("Sesi 1")
                            expect(page.locator('#lesson option[value="171"]')).to_contain_text("Sesi 2")
                            expect(page.locator('#lesson option[value="173"]')).to_contain_text("Sesi 3")
                        page.select_option("#unit","Minggu 05")
                        expect(page.locator("#pi-ref-school")).to_be_hidden()
                        expect(page.locator("#pi-ref-minutes")).to_be_visible()
                        expect(page.locator("#pi-ref-minutes")).to_have_value("60")
                        expect(page.locator("#lesson-label")).to_have_text("Pilih Sesi")
                        expect(page.locator("#lesson option")).to_have_count(4)
                        for n,start in enumerate([1,3,5],1):
                            expect(page.locator(f'#lesson option[value="{start}"]')).to_contain_text(f"Sesi {n} · Waktu {start} + {start+1}")
                        for minutes,fmt,start in [(30,"PDF","6"),(60,"Word","1"),(60,"PDF","3"),(60,"Word","5")]:
                            page.select_option("#pi-ref-minutes",str(minutes))
                            expect(page.locator("#lesson option")).to_have_count(7 if minutes == 30 else 4)
                            if minutes == 60:
                                expect(page.locator('#lesson option[value="1"]')).to_contain_text("Waktu 1 + 2")
                            page.select_option("#lesson",start)
                            page.locator("#show-materials").click()
                            row=page.locator("#materials-list li").filter(has_text="RPH "+fmt)
                            with page.expect_download() as download:
                                row.get_by_text("Download",exact=True).click(timeout=5000)
                            self.assertIn(f"RPH-PM-PPKI-T1-{minutes}min",download.value.suggested_filename)
                            self.assertTrue(download.value.suggested_filename.endswith(".pdf" if fmt=="PDF" else ".docx"))
                        self.assertEqual(calls,[[6,30,"SK","pdf"],[1,60,"SK","docx"],[3,60,"SK","pdf"],[5,60,"SK","docx"]])
                    else:
                        self.assertFalse(calls)
                    page.close()
