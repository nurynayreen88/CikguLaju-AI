from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from urllib.parse import urlsplit
import ast
repo=Path(__file__).resolve().parents[1]
assets=repo/'web_v1_static_preview'
html=(assets/'index.html').read_text()
module=ast.parse((repo/'web'/'transisi_review_web.py').read_text())
link=next(ast.literal_eval(item.value) for item in module.body if isinstance(item,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PANEL_LINK' for t in item.targets))
anchor='<a id="web-admin-tab"'
assert html.count(anchor)==1
html=html.replace(anchor,link+anchor,1)
with sync_playwright() as p:
 b=p.chromium.launch(headless=True)
 for role in ['admin','free']:
  for width in (320,390,760,1280):
   page=b.new_page(viewport={'width':width,'height':780});requests=[]; errors=[]
   page.on('pageerror',lambda x: errors.append(str(x)))
   def route(r):
    rq=r.request;u=urlsplit(rq.url);path=u.path;requests.append((rq.method,path))
    if u.hostname!='cikgulaju.test': return r.abort()
    if path.startswith('/menu/'): return r.fulfill(content_type='text/html',body=html)
    if path.startswith('/assets/'):
     file=assets/Path(path).name
     if file.is_file(): return r.fulfill(path=str(file))
    if path=='/api/auth/telegram/session': return r.fulfill(json={'authenticated':True,'status':'Admin' if role=='admin' else 'Percuma','rph_access_mode':'paid' if role=='admin' else 'trial','rph_trial_remaining':10})
    if path=='/api/web/admin/usage': return r.fulfill(json={'registered_users':0} if role=='admin' else {},status=200 if role=='admin' else 403)
    # A separate unauthorized response from the notifications endpoint revokes the admin affordance.
    if path=='/api/web/admin/notifications': return r.fulfill(json={'items':[], 'counts':{}, 'total':0, 'more':False} if role=='admin' else {},status=200 if role=='admin' else 403)
    if path=='/transisi-tahun-1/zip/admin/pending-count': return r.fulfill(json={'pending':0},status=200 if role=='admin' else 403)
    return r.fulfill(status=403,json={})
   page.route('**/*',route);page.goto('https://cikgulaju.test/menu/profil',wait_until='domcontentloaded')
   expect(page.locator('#view-account')).to_be_visible(timeout=5000)
   launch=page.locator('#admin-display-mode')
   if role=='free':
    expect(launch).to_be_hidden();assert page.locator('#profile-access-summary').inner_text().startswith('Akses akaun: Percuma')
   else:
    expect(page.locator('#web-admin-tab')).to_be_visible()
    expect(launch).to_be_visible()
    assert page.locator('header.site-header + #admin-display-choice').count()==1
    launch.select_option('free')
    d=page.get_by_role('dialog',name='Pratonton pengguna percuma');expect(d).to_be_visible()
    before=list(requests)
    for feature in ('Sediakan RPH','Set ZIP RPH','Transisi Tahun 1'):
     d.get_by_role('button',name=feature,exact=True).click()
     expect(d.get_by_role('heading',name=feature,exact=True)).to_be_visible()
    expect(d.get_by_text('Akses tidak dibenarkan',exact=True)).to_be_visible()
    expect(d.get_by_text('RM20 sekali bayar',exact=False)).to_be_visible()
    expect(d.get_by_text('RM10 sekali bayar',exact=False)).to_be_visible()
    d.get_by_role('button',name='Buka Bayaran ZIP Transisi').click()
    expect(d.get_by_text('tidak memaparkan QR sebenar',exact=False)).to_be_visible()
    box=d.bounding_box();assert box['x']>=-1 and box['x']+box['width']<=width+1,(width,box)
    d.locator('#admin-preview-display-mode').select_option('admin')
    expect(d).to_be_hidden();expect(launch).to_have_value('admin')
    expect(page.locator('#profile-access-summary')).to_contain_text('Admin')
    launch.select_option('free');expect(d).to_be_visible()
    d.get_by_role('button',name='Kembali ke paparan Admin').click()
    expect(d).to_be_hidden();expect(launch).to_have_value('admin')
    assert not [x for x in requests[len(before):] if x[0]!='GET' or '/receipt' in x[1] or '/download' in x[1]],requests[len(before):]
   print(role,width,'PASS', 'errors',errors[:2],flush=True);page.close()
 b.close()
