"""RPH picker fixture: no production data or account is used."""
from pathlib import Path
from urllib.parse import urlsplit
import json
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'web/ppki_math_t4_release_manifest.json').read_text())
html=(root/'web_v1_static_preview/index.html').read_text()
prefix='/api/pendidikan-khas/kssr/tahun-4/matematik'
catalog=dict(curriculum='kssr',stream='pendidikan-khas',year=4,subject='Matematik',
             items=manifest['items'],bbm_word=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for live in (False,True):
        page=browser.new_page(viewport={'width':390,'height':844},accept_downloads=True)
        requests=[]
        def serve(intercept):
            req=intercept.request
            p=urlsplit(req.url).path
            if p=='/menu/sediakan-rph':
                intercept.fulfill(body=html,content_type='text/html; charset=utf-8')
            elif p.startswith('/api/auth/telegram/session'):
                intercept.fulfill(json={'rph_access_mode':'paid','display_name':'Guru Ujian'})
            elif p.endswith('/options/subjects') or 'kind=subjects' in req.url:
                intercept.fulfill(json=[{'value':'MATEMATIK_PPKI','label':'Matematik'}])
            elif p==prefix+'/available':
                intercept.fulfill(status=200 if live else 404,json=catalog if live else {})
            elif p==prefix+'/rph':
                payload=req.post_data_json
                assert (payload['lesson'],payload['format'])==(1,'docx')
                requests.append(payload)
                intercept.fulfill(body=b'PK simulated document',
                    content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            elif p.startswith('/assets/'):
                path=root/'web_v1_static_preview'/Path(p).name
                intercept.fulfill(content_type='application/javascript',body=path.read_bytes() if path.is_file() else b'')
            elif p.endswith('/options/units') or 'kind=units' in req.url:
                intercept.fulfill(json=[{'value':'legacy-1','label':'Unit Lama'}])
            else:
                intercept.fulfill(status=404,json={})
        page.route('**/*',serve)
        page.goto('http://cikgulaju-test.local/menu/sediakan-rph',wait_until='domcontentloaded')
        expect(page.locator('#workspace')).to_be_visible()
        page.locator('[data-web-view=rph]').click()
        page.select_option('#rph-stream','pendidikan-khas')
        page.select_option('#curriculum','ppki')
        page.select_option('#year','4')
        page.locator('#subject-input').fill('Matematik')
        page.get_by_role('option',name='Matematik',exact=True).click()
        if live:
            expect(page.locator('#catalog-status')).to_contain_text('154 PdP')
            page.select_option('#unit',label='Unit 1: Nombor Bulat')
            page.select_option('#lesson','1')
            page.locator('#show-materials').click()
            expect(page.locator('#materials-list')).to_contain_text('BBM PDF')
            with page.expect_download() as download:
                page.locator('#materials-list li').filter(has_text='RPH Word').get_by_role('button',name='Download').click()
            assert download.value.suggested_filename=='RPH-Matematik-PPKI-Tahun-4-PdP001.docx'
            assert len(requests)==1
        else:
            expect(page.locator('#unit option[value="legacy-1"]')).to_have_count(1)
            assert not requests
        assert urlsplit(page.url).path=='/menu/sediakan-rph'
        page.close()
    browser.close()
