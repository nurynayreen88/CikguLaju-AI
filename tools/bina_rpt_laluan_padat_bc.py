"""Private draft RPT: a 79 + 120 slot scenario, never a mandated allocation."""
from collections import Counter
from pathlib import Path
import csv,json
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Mm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from annual_bc import annual
from build_kp2027_bc_sjkc_y1 import setup, para, shade, FONT
from render_annual_bc import convert

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'rpt_laluan_padat'
DEST.mkdir(exist_ok=True)
STEM='RPT_Bahasa_Cina_SJKC_T1_KP2027_Laluan_Padat_199'
BANK='https://drive.google.com/file/d/18785ygeaEeWhTR2ZfAH2KkmdRB9ghjt0/view'
CALC='https://drive.google.com/file/d/1QtBs66BKL0Qm2JsUmkpIyKBczgdTqYTd/view'
KPM='https://www.moe.gov.my/surat-siaran-kpm-bil1-tahun-2027-kalendar-akademik'
PARL='https://hansard.parlimen.gov.my/hansard/dewan-rakyat/2026-11-26?search=undefined'
DK='https://bpk.moe.gov.my/kurikulum/kp2027/dokumen-kurikulum/sekolah-rendah/tahun-1'
# Each entry remains an intact optional RPH in the 216-bank. Trigger comes from the specific skill.
RESERVE={
 2:'Guna jika murid masih menggunakan sapaan yang sama untuk guru dan rakan.',
 6:'Guna jika murid belum dapat bertanya dan menjawab tentang tempat di sekolah.',
 12:'Guna jika murid masih keliru tanda nada selepas cuba kad sebutan dalam PdP 011.',
 16:'Guna jika murid belum boleh mencantum b, p, m atau f dengan vokal yang dipelajari.',
 20:'Guna jika murid masih tertukar bunyi g, k atau h semasa membaca kad suku kata.',
 30:'Guna jika sebutan 四 dan 十 masih tertukar ketika murid membaca rangkap dalam PdP 029.',
 32:'Guna jika murid masih memerlukan isyarat guru untuk betulkan pegangan pensel atau postur.',
 40:'Guna jika murid belum boleh meneruskan bacaan rangkap mengikut rentak selepas contoh guru.',
 42:'Guna jika murid masih belum boleh padankan gambar alam dengan aksara dan baca aksara itu.',
 44:'Guna jika murid belum boleh menunjuk dan menyebut aksara bagi anggota badan dengan betul.',
 52:'Guna jika murid mengecam komponen yang sama tetapi belum boleh membezakan makna perkataan.',
 58:'Guna jika murid belum boleh letak kad perkataan tempat pada lokasi yang sesuai dan membacanya.',
 62:'Guna jika murid hanya mengecam gambar barangan, tetapi belum boleh membaca perkataan padanannya.',
 78:'Guna jika murid belum boleh melafazkan rangkap basuh tangan sendiri setelah dibimbing.',
 82:'Guna jika murid masih membaca puisi secara terputus-putus tanpa jeda yang sesuai.',
 92:'Guna jika murid belum dapat mengenal pasti watak dan peristiwa selepas mendengar cerita persahabatan.',
 94:'Guna jika murid masih memerlukan bacaan bersama untuk membaca puisi persahabatan mengikut rentak.'
}
KIND={'core':'Teras','practice':'Pengukuhan','transfer':'Aplikasi','review':'Ulang kaji'}
rows,sk,sp=annual()
bank=json.loads((ROOT/'annual_draft/annual_bank.json').read_text())
assert rows==bank['lessons'], 'Source bank mismatch'
plan=[r for r in rows if r['pdp'] not in RESERVE]
assert len(RESERVE)==17 and all(r['half']==1 and r['kind']=='practice' for r in rows if r['pdp'] in RESERVE)
assert Counter(r['half'] for r in plan)=={1:79,2:120}
assert Counter(r['kind'] for r in plan)=={'core':87,'practice':70,'transfer':39,'review':3}
assert {r['unit_index'] for r in plan}==set(range(1,22))
for half in [1,2]:
 assert {s for r in plan if r['half']==half for s in r['sp']}=={s for r in rows if r['half']==half for s in r['sp']}
 assert {s for r in plan if r['half']==half for s in r['sk']}=={s for r in rows if r['half']==half for s in r['sk']}
assert all(any(x['core_id']==r['core_id'] and x['kind']=='core' and x['sp']==r['sp'] for x in plan) for r in rows if r['pdp'] in RESERVE)
assert all(r['half']==2 for r in plan if '4.3.1' in r['sp'])

def link(par,text,url):
 rid=par.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True)
 h=OxmlElement('w:hyperlink');h.set(qn('r:id'),rid)
 rr=OxmlElement('w:r');p=OxmlElement('w:rPr');c=OxmlElement('w:color');c.set(qn('w:val'),'1E5187');p.append(c)
 u=OxmlElement('w:u');u.set(qn('w:val'),'single');p.append(u);rr.append(p)
 t=OxmlElement('w:t');t.text=text;rr.append(t);h.append(rr);par._p.append(h)

def table(doc,widths,head,items,bodyfont=8.5):
 t=doc.add_table(1,len(widths));t.style='Table Grid';t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
 for c,w in zip(t.columns,widths):c.width=Mm(w)
 for n,vals in enumerate([head,*items]):
  r=t.rows[0] if not n else t.add_row()
  r._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
  if not n:r._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
  for c,v,w in zip(r.cells,vals,widths):
   c.width=Mm(w);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   if not n:shade(c)
   p=para(c,str(v),not n,bodyfont,True)
   p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(1)
 return t

def pages(r):
 a,z=r['printed_pages'];return str(a) if a==z else f'{a}–{z}'

def make():
 d=Document();sec=setup(d);sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Mm(297);sec.page_height=Mm(210)
 sec.left_margin=sec.right_margin=Mm(10);sec.top_margin=Mm(12);sec.bottom_margin=Mm(13)
 d.core_properties.title='RPT Bahasa Cina SJKC Tahun 1: Laluan Padat (Draf)'
 d.core_properties.subject='KP2027, 199 cadangan sesi, 17 pengukuhan pilihan'
 para(sec.header,'CikguLaju  |  RPT Bahasa Cina SJKC Tahun 1  |  DRAF SEMAKAN',True,9,True)
 f=para(sec.footer,'KP2027   •   Laluan padat   •   Kod PdP sepadan dengan bank 216 RPH',False,8,True)
 tab=OxmlElement('w:ptab');tab.set(qn('w:alignment'),'right');tab.set(qn('w:relativeTo'),'margin');tab.set(qn('w:leader'),'none')
 f.add_run()._r.append(tab)
 page=OxmlElement('w:fldSimple');page.set(qn('w:instr'),'PAGE');f._p.append(page)
 para(d,'RANCANGAN PENGAJARAN TAHUNAN 2027',True,21,center=True)
 para(d,'BAHASA CINA SJKC TAHUN 1',True,19,center=True)
 para(d,'一年级华文教学进度表：精简建议方案',True,17,center=True)
 para(d,'DRAF SEMAKAN AKADEMIK / 审核稿',True,11,center=True)
 para(d,'Nama Sekolah: __________________________________     Nama Guru: __________________________________',False,10,center=True)
 para(d,'Satu urutan untuk Kumpulan A dan B',True,13)
 para(d,'Gunakan laluan ini jika jadual sekolah menyediakan sekurang-kurangnya 79 sesi penuh pada separuh pertama dan sekurang-kurangnya 120 pada separuh kedua. Ini contoh perancangan, bukan arahan KPM atau penerbit.',False,11)
 table(d,(64,44,50,55,64),['Tempoh','Bank asal','Laluan padat','Pengukuhan pilihan','Teras dikekalkan'],
       [('Separuh pertama',96,79,17,48),('Separuh kedua',120,120,0,39),('Jumlah',216,199,17,87)],10)
 para(d,'Cara menggunakan RPT ini',True,13)
 for s in [
 '1. Kira bilangan slot yang benar-benar tersedia selepas transisi, cuti serta program sekolah. Jangan gabungkan slot 30 minit yang berasingan tanpa membahagi aktiviti.',
 '2. Ikut kod PdP dalam bank asal; lompatan nombor adalah disengajakan. Ambil Word atau PDF dengan kod yang sama. RPH tidak dijana semula.',
 '3. Jika ada slot tambahan, pulangkan pengukuhan pilihan ke unit asal berdasarkan bukti pentaksiran. Jika kurang daripada 79 atau 120, semak semula sebelum mengurangkan latihan dalam laluan ini.',
 '4. Semua 21 unit, 19 standard pembelajaran dan 87 sesi teras kekal. SP 4.3.1 hanya dalam separuh kedua. Tarikh PdP sebenar ditentukan oleh jadual sekolah.'
 ]:para(d,s,False,10)
 p=para(d,'Pautan: ',True,10);link(p,'Bank Word/PDF 216 RPH',BANK);p.add_run('   ');link(p,'Kalkulator slot sekolah A/B',CALC)

 for half in [1,2]:
  rr=[r for r in plan if r['half']==half]
  j=0
  for size in ([7]+[6]*12 if half==1 else [6]*20):
   d.add_page_break()
   batch=rr[j:j+size];z=j+len(batch)
   para(d,f'Separuh {half}: laluan {j+1}–{z} daripada {len(rr)} sesi',True,13)
   vals=[]
   for r in batch:
    standards='\n'.join(x+' '+sk[x] for x in r['sk'])+'\n'+'\n'.join(x+' '+sp[x] for x in r['sp'])
    vals.append((f'{r["pdp"]:03d}\n{KIND[r["kind"]]}',f'{r["unit_index"]}. {r["unit"]}\n{r["title"]}',pages(r),standards,r['objective']))
   table(d,(23,57,17,83,97),['Kod PdP asal','单元与课题','课本页','Standard Kandungan / Standard Pembelajaran','学习目标与达标证据'],vals)
   j=z

 opt=[r for r in rows if r['pdp'] in RESERVE]
 for j in (0,9):
  d.add_page_break()
  para(d,'Lampiran: 17 pengukuhan pilihan',True,15)
  para(d,'Kekalkan sesi teras. Guna sesi di bawah jika ada masa dan pentaksiran menunjukkan kemahiran tertentu belum dikuasai.',False,10)
  ls=[]
  for r in opt[j:j+9]:
   c=next(x for x in rows if x['core_id']==r['core_id'] and x['kind']=='core')
   ls.append((f'{r["pdp"]:03d}',f'{c["pdp"]:03d}',f'{r["unit_index"]}. {r["title"]}',', '.join(r['sp']),RESERVE[r['pdp']]))
  table(d,(23,26,67,26,135),['Kod pilihan','Kod teras','Unit dan tajuk asal','SP','Bila patut digunakan semula'],ls,10)
  if j==9:
   d.add_page_break()
   para(d,'Rujukan pengajaran',True,13)
   for name,url in [('BPK: Dokumen Kurikulum Bahasa Cina SJK Tahun 1',DK),('KPM: Takwim Akademik 2027',KPM),('Hansard 26 November 2026: 12 waktu Bahasa Cina bagi SJKC Tahap 1',PARL)]:
    p=para(d,'',False,9);link(p,name,url)
   para(d,'Buku teks: 语航家, The Malaya Press, ISBN 978-629-476-272-5; halaman pengajaran 1–127. Laluan ini cadangan CikguLaju; agihan setiap unit belum disahkan.',False,9)
 out=DEST/(STEM+'.docx');d.save(out);convert([out],DEST)
 with (DEST/'Padanan_Kod_PdP_Laluan_Padat.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(['PdP asal','Separuh tahun','Unit','Tajuk','Jenis','SP','Status'])
  for r in rows:w.writerow([f'{r["pdp"]:03}',r['half'],r['unit'],r['title'],KIND[r['kind']],';'.join(r['sp']),'Pengukuhan pilihan' if r['pdp'] in RESERVE else 'Laluan padat'])
 return out
if __name__=='__main__':make()
