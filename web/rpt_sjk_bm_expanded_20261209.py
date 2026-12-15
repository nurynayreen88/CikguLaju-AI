"""Source-pinned, Word-first Bahasa Melayu SJK RPT layout. Paid route only."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from functools import lru_cache
from threading import Lock
import shutil
from copy import deepcopy
from collections import Counter
import json,re
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.shared import Pt,RGBColor
from docx.oxml.ns import qn
refs=re.compile(r'(?<![.\d])([1-5]\.\d+(?:\.\d+)?)(?![.\d])(?:\(([ivx]+)\))?')
clauses=re.compile(r'\(([ivx]+)\)')
def describe(k,cl,cat):
 v=cat[k][0]; body=v['wording']
 if cl:
  parts=clauses.split(body); sub=dict(zip(parts[1::2],parts[2::2]))
  assert cl in sub
  body=f'{parts[0].rstrip(" ;:")}: {sub[cl].strip(" ;")}'
 return body
def replace_cell(cell,facts):
 p0=cell.paragraphs[0]
 for p in cell.paragraphs[1:]:p._p.getparent().remove(p._p)
 for i,(label,body) in enumerate(facts):
  p=p0 if i==0 else cell.add_paragraph()
  p.clear()
  p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(2)
  p.paragraph_format.line_spacing=1.1
  r=p.add_run(label+'  ');r.bold=True;r.font.name='Arial';r.font.size=Pt(9)
  r=p.add_run(body);r.font.name='Arial';r.font.size=Pt(9)
def collect(d):
 groups=[];anchors=[];theme='';header=None
 for e in list(d._element.body):
  if e.tag==qn('w:p'):
   p=Paragraph(e,d)
   if re.match(r'^Tema\s+\d+',p.text):
    theme=p.text;anchors.append(e)
   if re.match(r'^PdP\s+\d{3}\s*[-–]\s*\d{3}\s*\|\s*60 minit setiap PdP$',p.text):
    anchors.append(e)
  if e.tag!=qn('w:tbl'):continue
  t=Table(e,d)
  if not len(t.rows) or [c.text for c in t.rows[0].cells][:2]!=['PdP','Unit dan tajuk']:continue
  anchors.append(e); header=header or t
  for r in t.rows[1:]:
   if len(r._tr.tc_lst)==1:
    groups.append({'banner':r,'items':[],'theme':theme})
   else:
    assert len(r._tr.tc_lst)==5
    groups[-1]['items'].append((r,theme,[c.text for c in r.cells]))
 return groups,anchors,header
def build(raw,y,C,SPLIT):
 d=Document(BytesIO(raw));groups,anchors,base=collect(d)
 assert len(groups)==48 and sum(g['banner'].cells[0].text.startswith('Minggu') for g in groups)==44
 assert sum(len(g['items']) for g in groups)=={2:160,3:160,4:128,5:128,6:128}[y]
 ins=d._element.body.index(anchors[0]); parent=d._element.body
 for e in anchors: parent.remove(e)
 holidays=[g for g in groups if not g['banner'].cells[0].text.startswith('Minggu')]
 assert len(holidays)==4 and not any(g['items'] for g in holidays)
 groups=[g for g in groups if g not in holidays]
 cat=C[str(y)]['standards']
 orig=base._tbl; g0=orig.tblGrid.gridCol_lst
 header=deepcopy(base.rows[0]._tr)
 is_y2=y==2
 assert len(g0)==5 and len(header.tc_lst)==5
 head=header.tc_lst[0];head.getparent().remove(head)
 # Original fixed table width; redistribute only the four visible columns.
 total=sum(x.w for x in g0)
 fracs=[.23,.36,.29,.12] if is_y2 else [.23,.36,.12,.29]
 widths=[round(total*n) for n in fracs];widths[-1]=total-sum(widths[:-1])
 batches=[]; b=[]; rows=0
 for g in groups:
  # Up to eight lessons per page when a full week fits. Avoid splitting weeks at theme boundaries.
  n=len(g['items'])
  if b and (n+rows>8 or len(b)>=3):batches.append(b);b=[];rows=0
  b.append(g);rows+=n
 if b:batches.append(b)
 boundary=set(SPLIT.get(str(y),[]))
 batches=[k for b in batches for k in ([[g] for g in b] if any(re.match(r'Minggu (\d\d)',g['banner'].cells[0].text) and g['banner'].cells[0].text[7:9] in boundary for g in b) else [b])]
 expected=[(g['banner'].cells[0].text,[a[-1][1:] for a in g['items']]) for g in groups]
 proof=[]; nstd=0
 for i,batch in enumerate(batches):
  pp=d.add_paragraph()
  pp.paragraph_format.page_break_before=(i>0)
  pp.paragraph_format.keep_with_next=True
  pp.paragraph_format.space_before=Pt(0);pp.paragraph_format.space_after=Pt(6)
  run=pp.add_run(f'Bahasa Melayu SJK Tahun {y}  |  Rancangan Pelajaran Tahunan 2027')
  run.bold=True;run.font.name='Arial';run.font.size=Pt(13)
  parent.insert(ins,pp._p);ins+=1
  tb=deepcopy(orig)
  for r in list(tb.tr_lst):tb.remove(r)
  both=tb.tblGrid.gridCol_lst;both[0].getparent().remove(both[0])
  for g,w in zip(tb.tblGrid.gridCol_lst,widths):g.w=w
  tb.append(deepcopy(header))
  for g in batch:
   band=deepcopy(g['banner']._tr);band.tc_lst[0].grid_span=4
   tb.append(band)
   for row,theme,old in g['items']:
    tr=deepcopy(row._tr); first=tr.tc_lst[0];first.getparent().remove(first);tb.append(tr)
  for tr in tb.tr_lst:
   if len(tr.tc_lst)==1: tr.tc_lst[0].width=total
   else:
    for c,w in zip(tr.tc_lst,widths):c.width=w
  parent.insert(ins,tb);ins+=1
  t=Table(tb,d); hp=t.rows[0].cells[1].paragraphs[0]
  assert len(hp.runs)==1
  hp.runs[0].text='Standard Kandungan dan Standard Pembelajaran'
  idx=1
  for g in batch:
   assert t.rows[idx].cells[0].text==g['banner'].cells[0].text;idx+=1
   same=[]
   for _,theme,old in g['items']:
    cells=t.rows[idx].cells;idx+=1
    assert [c.text for c in cells]==old[1:]
    same.append([c.text for c in cells])
    if theme:
     cp=cells[0].add_paragraph();rp=cp.add_run(theme);rp.bold=True;rp.font.name='Arial';rp.font.size=Pt(8)
     cp.paragraph_format.space_after=Pt(2)
     cells[0]._tc.insert(1,cp._p)
    facts=[]
    for k,cl in refs.findall(cells[1].text):
     full='Standard Pembelajaran' if k.count('.')==2 else 'Standard Kandungan'
     facts.append((full+' '+k+(f'({cl})' if cl else ''),describe(k,cl,cat)))
    if facts:replace_cell(cells[1],facts)
    nstd+=len(facts)
   proof.append((g['banner'].cells[0].text,same))
 assert proof==expected
 ph=d.add_paragraph('Cuti persekolahan 2027')
 ph.paragraph_format.page_break_before=True
 ph.runs[0].bold=True
 ph.runs[0].font.name='Arial'
 ph.runs[0].font.size=Pt(13)
 for holiday in holidays:
  r=d.add_paragraph(holiday['banner'].cells[0].text).runs[0]
  r.font.name='Arial';r.font.size=Pt(10)
 if y==2:
  p1=d.add_paragraph('Catatan padanan kod Tahun 2');p1.paragraph_format.page_break_before=True;p1.runs[0].bold=True
  d.add_paragraph('Imlak: Kod buku teks 3.2.4(i)–(iii) (ms. 52, 65 dan 80) dikekalkan. DSKP ms. 34 mencetak 3.2.3 dua kali; entri kedua ialah imlak.')
  d.add_paragraph('Seni bahasa: Kod buku teks 4.1.1(i) (contohnya ms. 10, 15) dikekalkan. DSKP ms. 37 mencetak 4.4.1 di bawah Standard Kandungan 4.1. Ini catatan perbezaan, bukan pembetulan rasmi DSKP.')
 out=BytesIO()
 d.save(out)
 return out.getvalue()

_CATALOG_SHA='f943d139aa3a89598e898b0141698b46373534e7f76293c42ea874ddc1e7f74d'
_SPLIT_SHA='00a6104598b9db17632dcdec6e9b5d26ad2792dbb2a0af2225e891de193da044'
_EXPECTED_PAGES={2:42,3:35,4:32,5:30,6:32}
_ROWS={2:160,3:160,4:128,5:128,6:128}
_BANDS=re.compile(r"Minggu\s+(\d\d)\s*\|\s*Kumpulan A")
_ROOT=Path(__file__).resolve().parents[1]/"rpt_2027"/"sjk_bm_layout"
_MUTEX={y:Lock() for y in _ROWS}

def _data(name, pin):
    raw=(_ROOT/name).read_bytes()
    if sha256(raw).hexdigest()!=pin:raise ValueError("SJK BM teaching data changed")
    return json.loads(raw)

def _verified_pdf(pdf, draft, year):
    import fitz

    norm=lambda x:" ".join(x.split())
    with fitz.open(stream=pdf,filetype="pdf") as book:
        if len(book)!=_EXPECTED_PAGES[year]:raise ValueError("SJK BM page count mismatch")
        pages=[norm(p.get_text()) for p in book]
        if any(not page for page in pages[1:]):raise ValueError("Empty RPT body page")
    week_pages={}
    for page in pages:
        for wk in _BANDS.findall(page):
            if wk in week_pages:raise ValueError("Duplicate SJK BM week")
            week_pages[wk]=page
    if len(week_pages)!=44:raise ValueError("Missing SJK BM week")
    word=Document(BytesIO(draft))
    rows=0
    standards=Counter()
    st=re.compile(r"Standard (?:Kandungan|Pembelajaran)\s*(\d+\.\d+(?:\.\d+)?(?:\([ivx]+\))?)",re.I)
    for table in word.tables:
        if not len(table.rows) or table.rows[0].cells[0].text!="Unit dan tajuk":continue
        week=None
        for row in table.rows[1:]:
            if len(row._tr.tc_lst)==1:
                found=_BANDS.search(row.cells[0].text)
                week=found.group(1) if found else None
                continue
            if week is None:raise ValueError("Missing SJK BM week before lesson")
            title=norm(row.cells[0].paragraphs[-1].text)
            if title and title not in week_pages[week]:raise ValueError("SJK BM lesson split across pages")
            standards.update(st.findall(row.cells[1].text))
            rows+=1
    if not Counter(k for page in pages for k in st.findall(page))>=standards:
        raise ValueError("SJK BM standard text missing in PDF")
    if rows!=_ROWS[year]:raise ValueError("SJK BM row count")

@lru_cache(maxsize=5)
def _blank_pair(raw, key):
    from web.rpt_sjk_approved_cover_20261208 import _word
    from web.rpt_word_master_candidate_20261201 import convert_word_to_pdf
    from web import rpt_word_master_remote

    year=key[-1]
    catalog=_data("standards.json", _CATALOG_SHA)
    splits=_data("page-breaks.json", _SPLIT_SHA)
    draft=build(raw,year,catalog,splits)
    # Never send teacher identity or school logo to an external renderer.
    basic=_word(draft,key,("", "", "", None),expanded_bm=True)
    pages=_EXPECTED_PAGES[year]
    if shutil.which("libreoffice") or shutil.which("soffice"):
        pdf=convert_word_to_pdf(basic,pages)
    elif rpt_word_master_remote.configured():
        pdf=rpt_word_master_remote.convert(basic,pages,timeout=18)
    else:
        raise RuntimeError("SJK BM Word renderer unavailable")
    _verified_pdf(pdf,draft,year)
    return draft,basic,pdf

def revised_pair(source,key,fmt,fields):
    from web.rpt_sjk_approved_cover_20261208 import ENTRIES,_front,_word

    if key[:2]!=("sjkc","bahasa-melayu") or key[-1] not in _ROWS:raise ValueError("SJK BM scope")
    for ext,pin in ENTRIES[key][3].items():
        content=source.with_suffix("."+ext).read_bytes()
        if sha256(content).hexdigest()!=pin:raise ValueError("SJK BM original changed")
        if ext=="docx":raw=content
    # Separate locks prevent duplicate warm-up for a given bank, not other subjects.
    with _MUTEX[key[-1]]:
        draft,basic,pdf=_blank_pair(raw,key)
    customized=bool(fields[0] or fields[1] or fields[3])
    if fmt=="docx":
        return _word(draft,key,fields,expanded_bm=True) if customized else basic
    if not customized:return pdf
    import fitz
    with fitz.open(stream=pdf,filetype="pdf") as body,fitz.open() as out:
        _front(out,key,fields)
        out.insert_pdf(body,from_page=1)
        out.set_metadata(body.metadata)
        return out.tobytes(garbage=4,deflate=True)
