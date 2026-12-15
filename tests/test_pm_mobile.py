from pathlib import Path
from urllib.parse import urlsplit
import json, os
from playwright.sync_api import sync_playwright, expect

ROOT='http://cikgulaju-test.local'
HOME=Path(__file__).resolve().parents[1]
HTML=(HOME/'web_v1_static_preview/index.html').read_text()
manifest=json.loads((HOME/'web/ppki_pm_release_manifest.json').read_text())
items=[{k:r[k] for k in ('id','field','sp','title','weeks')} for r in manifest['items']]
inventory=dict(stream='pendidikan-khas',curriculum='kp2027',year=1,subject=manifest['label'],items=items)
pi_label='Pendidikan Islam (Rujukan sementara)'
pi_items=[dict(id=i*6+j,field=f'Minggu {w}',title=f'Tajuk {w}-{j}',sp='1.1.1',week=w,slot=j)
          for i,w in enumerate([5,*range(7,18),*range(20,39),40]) for j in range(1,7)]
pi_inventory={**inventory,'subject':pi_label,'items':pi_items,'duration_options':[30,60]}

with sync_playwright() as p:
 opts={'executable_path':os.environ['CHROMIUM_PATH']} if 'CHROMIUM_PATH' in os.environ else {}
 browser=p.chromium.launch(headless=True,**opts)
 for available in (False, True):
  page=browser.new_page(viewport=dict(width=390,height=800),accept_downloads=True)
  def serve(route):
   path=urlsplit(route.request.url).path
   if path.startswith('/api/auth/telegram/session'):
    route.fulfill(json=dict(rph_access_mode='paid',display_name='Guru Ujian'))
   elif path.endswith('/rujukan/optional-subjects'):
    rows=[dict(code='PI_PK_RUJUKAN',label=pi_label,count=192),dict(code='PM_PK_RUJUKAN',label=manifest['label'],count=19)]
    route.fulfill(json=dict(stream='pendidikan-khas',curriculum='kp2027',year=1,subjects=rows if available else []))
   elif path.endswith('/rujukan/pendidikan-moral/available'):
    route.fulfill(status=200 if available else 404,json=inventory if available else {})
   elif path.endswith('/rujukan/pendidikan-islam-bertempoh/available'):
    route.fulfill(status=200 if available else 404,json=pi_inventory if available else {})
   elif path.endswith('/rujukan/pendidikan-moral/rph'):
    payload=route.request.post_data_json
    assert payload['lesson']==18 and payload['format']=='docx'
    route.fulfill(body=b'PK document fixture',content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
   elif path=='/menu/sediakan-rph':
    route.fulfill(content_type='text/html; charset=utf-8',body=HTML)
   elif path.startswith('/assets/'):
    asset=HOME/'web_v1_static_preview'/Path(path).name
    route.fulfill(content_type='application/javascript',body=asset.read_bytes() if asset.is_file() else b'')
   else:
    route.fulfill(status=404,json={})
  page.route('**/*',serve)
  page.goto(ROOT+'/menu/sediakan-rph',wait_until='domcontentloaded')
  expect(page.locator('#workspace')).to_be_visible()
  page.locator('[data-web-view=rph]').click()
  page.select_option('#rph-stream','pendidikan-khas')
  page.select_option('#curriculum','ppki_kp2027')
  with page.expect_response('**/rujukan/optional-subjects'):
   page.select_option('#year','1')
  expect(page.locator('#subject option[value="PI_PK_KP2027"]')).to_have_count(1)
  expect(page.locator('#subject option[value="PM_PK_RUJUKAN"]')).to_have_count(int(available))
  if available:
   page.locator('#subject-input').fill('Pendidikan Islam')
   page.get_by_role('option',name=pi_label,exact=True).click()
   expect(page.locator('#unit option[value="Minggu 40"]')).to_have_count(1)
   page.select_option('#unit','Minggu 40')
   expect(page.locator('#pi-ref-minutes')).to_be_visible()
   page.locator('#subject-input').fill('Pendidikan Moral')
   page.get_by_role('option',name=manifest['label'],exact=True).click()
   expect(page.locator('#unit-label')).to_have_text('Pilih Subbidang')
   page.select_option('#unit','2.2 Sayangi Ahli Keluarga')
   expect(page.locator('#pi-ref-minutes')).to_be_hidden()
   expect(page.locator('#lesson option')).to_have_count(3)
   expect(page.locator('#lesson option[value="18"]')).to_contain_text('Kod SP belum disahkan')
   assert 'PdP 018' not in page.locator('#lesson option[value="18"]').text_content()
   page.select_option('#lesson','18')
   page.locator('#show-materials').click()
   with page.expect_download() as download:
    page.locator('#materials-list li').filter(has_text='RPH Word').get_by_text('Download',exact=True).click(timeout=5000)
   assert download.value.suggested_filename.endswith('.docx')
  page.close()
 browser.close()
print("PM picker: mobile authenticated fixture, hidden until provisioned, two uncoded options and Word click.")
