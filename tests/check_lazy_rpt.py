from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
HERE=Path(__file__).resolve().parents[1]
HTML=(HERE/'web_v1_static_preview/index.html').read_text()
BASE='http://cikgulaju-test.local'
seen=[]
catalog=dict(subjects=[dict(code='matematik',label='Matematik',years=[dict(year=2,pdf_ready=True,download_enabled=True)])])

def serve(r):
    path=urlsplit(r.request.url).path
    if path.startswith('/menu/'):
        r.fulfill(body=HTML,content_type='text/html')
    elif path.startswith('/api/auth/telegram/session'):
        r.fulfill(json={'rph_access_mode':'paid','authenticated':True})
    elif path=='/api/rpt/2027/catalog':
        seen.append('rpt')
        r.fulfill(json=catalog)
    elif path=='/api/rpt/2027/calendar/status':
        seen.append('calendar')
        r.fulfill(json={'ready':True})
    elif path.startswith('/assets/'):
        file=HERE/'web_v1_static_preview'/Path(path).name
        r.fulfill(body=file.read_bytes() if file.is_file() else b'',content_type='application/javascript')
    else:
        r.fulfill(json={})

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    view=browser.new_page(viewport={'width':390,'height':800})
    view.route('**/*',serve)
    nav=view.get_by_role('navigation',name='Menu utama')
    view.goto(BASE+'/menu/sediakan-rph',wait_until='networkidle')
    expect(view.locator('#view-rph')).to_be_visible()
    assert seen==[],seen
    nav.get_by_role('link',name='RPT 2027',exact=True).click()
    expect(view.locator('#rpt-curriculum')).to_be_enabled()
    view.select_option('#rpt-curriculum','kssr')
    view.select_option('#rpt-year','2')
    expect(view.get_by_role('combobox',name='Subjek')).to_be_enabled()
    assert seen==['rpt'],seen
    nav.get_by_role('link',name='Kalendar Akademik',exact=True).click()
    expect(view.locator('#calendar2027-download')).to_be_visible()
    assert seen==['rpt','calendar'],seen
    nav.get_by_role('link',name='RPT 2027',exact=True).click()
    expect(view.locator('#rpt-curriculum')).to_be_enabled()
    assert seen==['rpt','calendar'],seen
    view.goto(BASE+'/menu/rpt-2027',wait_until='networkidle')
    expect(view.locator('#rpt-curriculum')).to_be_enabled()
    assert seen==['rpt','calendar','rpt'],seen
    browser.close()
print("Lazy RPT passes: direct Sediakan RPH avoids 2 catalogue calls, RPT and calendar each load only on their own view; direct URL and revisit preserved.")
