"""One-group-free, 30-minute KP2027 PJ catalogue (private approved storage only)."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import ZipFile, BadZipFile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from time import monotonic
import json
import re

CATALOG = json.loads(Path(__file__).with_name('kp2027_pj_30_catalog.json').read_text(encoding='utf-8'))
EDITION = CATALOG['edition']
ITEMS = {i['id']: i for i in CATALOG['items']}
TABLE = 'kp2027_pj_30_private_batches'
RPT_PINS = {'docx':'eb0f71c9feba37e08fec222ad20c9efe7184f5f7e8a1496bec5547c08a90edd6',
            'pdf':'ad9e4c6c135a31ef86030c400e5c21975948129024f0e8a4cdf51dbeba8f810d'}
FORMATS = {'word':('docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
           'pdf':('pdf','application/pdf')}
class Unavailable(ValueError):
    pass

def _rows(config, params, max_bytes, opener=None):
    from web.kp2027_pj_private_web import _settings, _headers, NoRedirects, PrivateRphUnavailable
    try:
        base,key = _settings(config)
        args = {'edition':'eq.'+EDITION,'approval_status':'eq.approved',**params}
        req=Request(base+'/rest/v1/'+TABLE+'?'+urlencode(args),headers=_headers(key),method='GET')
        call=opener or build_opener(NoRedirects()).open
        with call(req,timeout=10) as reply:
            if reply.status != 200:
                raise Unavailable('Private source unavailable')
            data=reply.read(max_bytes+1)
        if len(data)>max_bytes:
            raise Unavailable('Private source too large')
        rows=json.loads(data)
    except (OSError,ValueError,TypeError,PrivateRphUnavailable) as exc:
        raise Unavailable('Private source unavailable') from exc
    if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):
        raise Unavailable('Invalid private inventory')
    return rows

def _metadata(r):
    batch=r.get('batch_index')
    want=CATALOG['batches'].get(str(batch)) if type(batch) is int else None
    return bool(want and r.get('edition')==EDITION and r.get('approval_status')=='approved'
                and r.get('archive_sha256')==want['sha256'] and r.get('archive_bytes')==want['bytes'])

THIN='edition,batch_index,approval_status,archive_sha256,archive_bytes'

def _has_rpt():
    from web import rpt_kp2027_pj_sk as rpt
    return rpt.EDITION=='pj-sk-2027-02' and rpt.PINS==RPT_PINS and rpt.enabled()

@lru_cache(maxsize=4)
def _inventory(_period, base, key):
    rows=_rows({'supabase_url':base,'supabase_key':key},{'select':THIN,'limit':'13'},8192)
    return (len(rows)==12 and all(_metadata(r) for r in rows)
            and {r['batch_index'] for r in rows}==set(range(1,13)))

def ready(config):
    try:
        from web import rpt_kp2027_pj_sk as rpt
        if rpt.EDITION != 'pj-sk-2027-02' or rpt.PINS != RPT_PINS:
            return False
        base = str(config.get('supabase_url') or '')
        key = str(config.get('supabase_key') or '')
        if not base or not key:
            return False
        # Both checks read pinned metadata from separate Supabase tables.
        # They are independent; neither is an alternative gate for the other.
        # Keep the existing cache windows and continue to require both checks.
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='pj-rpt-ready') as pool:
            rpt_ready = pool.submit(_has_rpt)
            inventory_ready = _inventory(int(monotonic() // 20), base, key)
            return bool(inventory_ready and rpt_ready.result())
    except (Unavailable,OSError,ValueError,AttributeError):
        return False

def catalogue():
    visible=tuple({k:it[k] for k in ('id','no','week','lesson','unit','tajuk','sp')} for it in ITEMS.values())
    return {'catalog_mode':'pj30-single','lessons':[x['no'] for x in visible],'items':list(visible)}

def selection(lesson_id, fmt):
    if not isinstance(lesson_id,str) or len(lesson_id)>35 or lesson_id not in ITEMS or not isinstance(fmt,str) or fmt not in FORMATS:
        raise Unavailable('Invalid private selection')
    return ITEMS[lesson_id]

def _verified_archive(config, batch, opener=None):
    rows=_rows(config,{'select':THIN+',archive_b64','batch_index':'eq.'+str(batch),'limit':'2'},1_350_000,opener)
    if len(rows)!=1 or not _metadata(rows[0]) or rows[0]['batch_index']!=batch:
        raise Unavailable('Unapproved private batch')
    r=rows[0]
    encoded=r.get('archive_b64')
    if not isinstance(encoded,str) or len(encoded)>1_250_000:
        raise Unavailable('Invalid private payload')
    try:
        raw=b64decode(encoded,validate=True)
    except (ValueError,TypeError) as e:
        raise Unavailable('Invalid private encoding') from e
    if len(raw)!=r['archive_bytes'] or sha256(raw).hexdigest()!=r['archive_sha256']:
        raise Unavailable('Private payload did not match')
    return raw

def _member(z, item, ext):
    want=item['formats'][ext]
    info=z.getinfo(want['entry'])
    if info.file_size!=want['bytes'] or not 20_000<info.file_size<250_000:
        raise Unavailable('Private asset size did not match')
    b=z.read(info)
    if sha256(b).hexdigest()!=want['sha256'] or not b.startswith(b'PK\x03\x04' if ext=='docx' else b'%PDF-'):
        raise Unavailable('Private asset contents did not match')
    return b

def private_pair(config, lesson_id, fmt, opener=None):
    item=selection(lesson_id,fmt)
    raw=_verified_archive(config,item['batch'],opener)
    try:
        with ZipFile(BytesIO(raw)) as z:
            if len(set(z.namelist()))!=17 or len(z.namelist())!=17:
                raise Unavailable('Malformed private batch')
            return _member(z,item,'docx'),_member(z,item,'pdf')
    except (KeyError,ValueError,RuntimeError,BadZipFile) as e:
        raise Unavailable('Malformed private batch') from e

@lru_cache(maxsize=12)
def _empty_teacher_pdf(original_word):
    # The blank-class form is identical for all teachers: safely cache only
    # these small Word/PDF pairs, not any filled or manually annotated copy.
    from web.rpt_word_master_remote import convert
    result = render_pair(original_word, b"", "pdf", {}, converter=convert)
    if not result.startswith(b"%PDF-"):
        raise Unavailable("PDF penyesuaian belum tersedia")
    return result


def render_pair(docx, pdf, fmt, payload, converter=None):
    from datetime import datetime
    from docx import Document
    from docx.shared import Pt
    from copy import deepcopy
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields, TeacherFieldError
    fields = parse_teacher_fields(payload)
    if fields['Masa:']:
        start, end = fields['Masa:'].split(' - ')
        def minutes(s):
            return int(s[:2]) * 60 + int(s[3:])
        if minutes(end) - minutes(start) != 30:
            raise TeacherFieldError('Lesson PJ ini satu waktu: isi tempoh 30 minit.')
    labels = ('Kelas:', 'Tarikh:', 'Masa:', 'Bil. Murid:')
    manual = fields['_reflection_mode'] == 'manual'
    blank = not manual and not any(fields[k] for k in labels)
    if fmt == "pdf" and converter is None and blank:
        try:
            return _empty_teacher_pdf(docx)
        except (ValueError, RuntimeError, TypeError, OSError):
            return pdf
    d = Document(BytesIO(docx))
    if len(d.tables) != 4 or len(d.tables[0].rows) != 1:
        raise Unavailable('Unexpected Word source')
    panel = d.tables[0].cell(0,1)
    ps = list(panel.paragraphs)
    if len(ps) != 5 or ps[0].text != 'Maklumat Kelas' or any(not p.text.startswith(k) for p,k in zip(ps[1:],labels)):
        raise Unavailable('Unexpected teacher fields')
    # Preserve the exact native subject/title labels; the left panel already
    # uses a fixed 65 pt label stop. Add vetted empty teacher fields only.
    if any(len(p.runs) != 1 for p in ps):
        raise Unavailable('Unexpected teacher field formatting')
    ps[0].runs[0].text = 'Maklumat Kelas (30 minit)'
    copy_day = deepcopy(ps[2]._p)
    ps[2]._p.addnext(copy_day)
    weekday = ''
    if fields['Tarikh:']:
        index = datetime.strptime(fields['Tarikh:'], '%d/%m/%Y').weekday()
        weekday = ('Isnin','Selasa','Rabu','Khamis','Jumaat','Sabtu','Ahad')[index]
    values = (fields['Kelas:'], fields['Tarikh:'], weekday, fields['Masa:'], fields['Bil. Murid:'])
    for p,l,v in zip(panel.paragraphs[1:], ('Kelas','Tarikh','Hari','Masa','Bil. Murid'),values,strict=True):
        f = p.paragraph_format
        f.tab_stops.clear_all(); f.tab_stops.add_tab_stop(Pt(62))
        f.left_indent = Pt(70); f.first_line_indent = Pt(-70)
        p.runs[0].text = l+'\t:'+(' '+v if v else '')
    row = d.tables[-1].rows[-1]
    if row.cells[0].text != 'Refleksi' or len(row.cells[1].paragraphs) != 1 or len(row.cells[1].paragraphs[0].runs) != 1:
        raise Unavailable('Unexpected reflection source')
    if manual:
        row.cells[1].paragraphs[0].runs[0].text = fields['_reflection']
    else:
        criterion = [r.cells[-1].text.strip() for t in d.tables for r in t.rows if r.cells[0].text == 'Kriteria Kejayaan']
        if len(criterion) != 1 or not criterion[0]:
            raise Unavailable('Unexpected success criterion')
        prior = row.cells[1].text
        if 'Tindakan susulan:' not in prior:
            raise Unavailable('Unexpected approved follow-up action')
        support = prior.split('Tindakan susulan:',1)[1].strip()
        row.cells[1].paragraphs[0].runs[0].text = (
            criterion[0]+'\nBilangan murid menguasai: \nBilangan murid belum menguasai:     Susulan: '+support)
    for sec in d.sections:
        sec.top_margin = Pt(min(sec.top_margin.pt, 27))
        sec.bottom_margin = Pt(min(sec.bottom_margin.pt, 24))
    out = BytesIO(); d.save(out)
    result = out.getvalue()
    if fmt == 'word':
        return result
    try:
        if converter is None:
            from web.rpt_word_master_remote import convert
            converter = convert
        return converter(result, expected_pages=1)
    except (ValueError, RuntimeError, TypeError, OSError) as exc:
        if blank and pdf.startswith(b"%PDF-"):
            return pdf
        raise Unavailable('PDF belum dapat disahkan') from exc
