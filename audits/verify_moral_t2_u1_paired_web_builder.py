import os
from pathlib import Path
from docx import Document
from web.rph_table_layout import build_rph_table_docx
from web.telegram_rph_parity import build_layout
from web.moral_rpt_rph_source import load_plan
from moral_t2_u1_paired_content_preview import FLAG,plan_for_qa
root=Path(__file__).resolve().parents[1]
out=Path(os.environ.get('CIKGULAJU_MORAL_QA_OUTPUT','/tmp/cikgulaju-moral-web-builder-qa'))
out.mkdir(parents=True,exist_ok=True)
labels={'MORAL':'Pendidikan Moral'}
os.environ[FLAG]='1'
manual='Catatan guru untuk ujian.\nKekalkan baris kedua.'
for lesson in (4,6):
 p=load_plan(2,lesson)
 for variant,teacher in (
   ('kosong',{}),('berisi',{'class':'2 Cemerlang','date':'2026-12-15','time':'10:00–11:00','students':'27'}),
   ('manual',{'class':'2 Cemerlang','reflection_mode':'manual','reflection':manual})):
  input_args=dict(subject='MORAL',year=2,lesson=lesson,selection=f'm96-2-{lesson:03}',
     source='existing-standalone-rph',source_variant='moral-rpt-2027',teacher=teacher)
  c=plan_for_qa(p,input_args,root)
  assert c is not p
  data={**c,**input_args,'fields':[dict(label=k,value=v) for k,v in c['fields'].items()]}
  lay=build_layout(data,labels)
  if c['qa_automatic_reflection'] is not None:
   for x in lay['footer']:
    if x['label']=='Refleksi':x['value']='\n'.join(c['qa_automatic_reflection'])
  doc=build_rph_table_docx({**data,'telegram_layout':lay},labels)
  d=Document(doc)
  h={r.cells[0].text:r.cells[1].text for r in d.tables[0].rows}
  for k in ('Objektif Pembelajaran','Kriteria Kejayaan','Pentaksiran','Bahan Bantu Mengajar'):
   assert h[k]==c['fields'][k.upper()],(lesson,k,h[k],c['fields'][k.upper()])
  for i in range(1,4):
   assert f'Aktiviti {i}:' in d.tables[1].cell(2,1).text
  result=d.tables[2].rows[1].cells[1].text
  if variant=='manual':assert result==manual,repr(result)
  else: assert 'murid mencapai kriteria:' in result
  if variant=='kosong': assert all(not h[k].strip() for k in ('Kelas','Tarikh','Hari','Masa','Bilangan Murid'))
  (out / f'PDP{lesson:03}-{variant}.docx').write_bytes(doc.getvalue())
print('6 Web builder Word outputs passed')
