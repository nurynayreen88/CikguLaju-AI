from annual_bc import annual
from build_kp2027_bc_sjkc_y1 import rph_word,validate_pdf,para,setup,shade,FONT
from docx import Document
from docx.shared import Mm,Pt
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pathlib import Path
from collections import Counter
import tempfile,shutil,subprocess,hashlib,json,datetime
import fitz
p=Path(__file__).resolve().parents[1]/'annual_draft'
rows,sk,sp=annual()
def make_rpt():
 d=Document();sec=setup(d);sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Mm(297);sec.page_height=Mm(210)
 sec.left_margin=sec.right_margin=Mm(10);sec.top_margin=sec.bottom_margin=Mm(12)
 para(d,'RANCANGAN PENGAJARAN TAHUNAN 2027',True,22,center=True)
 para(d,'BAHASA CINA SJKC • TAHUN 1',True,20,center=True)
 para(d,'一年级华文教学进度表 • 语航家',True,18,center=True)
 para(d,'DRAF SEMAKAN AKADEMIK / 审核稿',True,12,center=True)
 para(d,'Nama Sekolah: __________________________',False,13,center=True)
 para(d,'Nama Guru: __________________________',False,13,center=True)
 para(d,'Cadangan 216 sesi • 21 unit • 19 Standard Pembelajaran',False,12,center=True)
 para(d,'216课次为建议教学规划，并非官方课时分配；6课次／每个半年度为缓冲。',False,11,center=True)
 para(d,'Rujukan 12 waktu seminggu; cadangan sesi 2 × 30 minit. Urutan bersama; tarikh sebenar disesuaikan berdasarkan jadual waktu dan cuti sekolah.',False,11,center=True)
 d.add_page_break()
 h=sec.header.paragraphs[0];h.text='RPT KP2027 • Bahasa Cina SJKC Tahun 1 • DRAF SEMAKAN AKADEMIK'
 h.runs[0].font.name=FONT;h.runs[0].font.size=Pt(9)
 widths=(25,55,17,83,97)
 for i in range(0,len(rows),7):
  chunk=rows[i:i+7]
  para(d,f'PdP {chunk[0]["pdp"]:03d}–{chunk[-1]["pdp"]:03d} • 教学进度',True,12)
  t=d.add_table(1,5);t.style='Table Grid';t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
  for col,w in zip(t.columns,widths):col.width=Mm(w)
  def fill(r,vals,head=False):
   for c,v,w in zip(r.cells,vals,widths):
    c.width=Mm(w);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    if head:shade(c)
    para(c,v,head,8.5,True)
   r._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
  fill(t.rows[0],['PdP / Tarikh*','单元与课题','课本页','Standard Kandungan / Standard Pembelajaran','学习目标／达标证据'],True)
  for r in chunk:
   a,b=r['printed_pages'];dt=datetime.date.fromisoformat(r['date_anchor_start']);de=datetime.date.fromisoformat(r['date_anchor_end'])
   dtstr=f'{dt:%d/%m}–{de:%d/%m}'
   standards='\n'.join(x+' '+sk[x] for x in r['sk'])+'\n'+'\n'.join(x+' '+sp[x] for x in r['sp'])
   fill(t.add_row(),[f'{r["pdp"]:03d}\n{dtstr}',f'{r["unit_index"]}. {r["unit"]}\n{r["title"]}',str(a) if a==b else f'{a}–{b}',standards,r['objective']])
  d.add_page_break()
 para(d,'Teaching references & sources / 教学参考资料',True,16)
 for s in [
 'Dokumen Kurikulum Bahasa Cina SJK Tahun 1, BPK, ISBN 978-967-420-804-2.',
 'Buku teks 语航家, ISBN 978-629-476-272-5, The Malaya Press Sdn. Bhd. Halaman pengajaran 1–127.',
 'Takwim rasmi akademik 2027: https://www.kabinet.gov.my/storage/2026/12/Kalendar-Akademik-Tahun-2027.pdf',
 'Hansard Dewan Rakyat 26 November 2026: 12 waktu Bahasa Cina seminggu.',
 '*Tarikh sebagai penanda blok cadangan Isnin–Jumaat, bukan hari/tarikh mengajar rasmi. Kumpulan A perlu laras Ahad–Khamis; cuti negeri dan hari kelepasan am mesti disesuaikan.',
 'Penampan: 10–14 Mei dan 1–5 November (6 sesi setiap blok). Rekod kemajuan, pemulihan dan anjakan jika cuti berlaku, bukan sukatan baharu. Pentaksiran 17–21 Mei tidak diperuntukkan PdP.',
 '87 RPH teras, 87 latihan pengukuhan, 39 aplikasi lanjutan, 3 ulang kaji. 4.3.1 hanya separuh tahun kedua.',
 'Agihan unit cadangan, bukan jadual rasmi penerbit. Guru perlu mendapatkan pengesahan akademik sebelum penggunaan rasmi.']:
  para(d,s,False,11)
 out=p/'RPT_CADANGAN_216_BC_SJKC_T1_KP2027.docx';d.save(out);return out
def convert(files,dest):
 with tempfile.TemporaryDirectory(prefix='bc-annual-') as tmp:
  for i in range(0,len(files),12):
   cmd=[shutil.which('libreoffice') or shutil.which('soffice'),'-env:UserInstallation='+ (Path(tmp)/str(i)).as_uri(),'--headless','--convert-to','pdf','--outdir',str(dest),*map(str,files[i:i+12])]
   subprocess.run(cmd,check=True,timeout=240,capture_output=True)
def main():
 p.mkdir(exist_ok=True);w=p/'Word';f=p/'PDF';w.mkdir(exist_ok=True);f.mkdir(exist_ok=True)
 files=[]
 for r in rows:
  target=w/f'CIKGULAJU_BC_SJKC_T1_PDP{r["pdp"]:03d}.docx';rph_word(r,target,sk,sp);files.append(target)
 rpt=make_rpt();convert([rpt],p)
 print('RPT_RENDERED',flush=True)
 convert(files,f)
 for r,t in zip(rows,files):validate_pdf(f/(t.stem+'.pdf'),r,sk,sp)
 pdf=p/(rpt.stem+'.pdf')
 with fitz.open(pdf) as d:
  t='\n'.join(page.get_text() for page in d)
  assert all(f'{r["pdp"]:03d}' in t for r in rows)
  assert all(len(page.get_text().strip())>200 for page in d)
  print('RPT_PAGES',len(d),flush=True)
 print('216_WORD_AND_PDF_OK',flush=True)
 data={'status':'DRAFT_ACADEMIC_HOLD','count':216,'files':[{'file':str(x.relative_to(p)),'sha256':hashlib.sha256(x.read_bytes()).hexdigest()} for x in sorted([*files,*f.glob('*.pdf'),rpt,pdf,p/'annual_bank.json'])]}
 (p/'manifest.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':main()
