"""One-group-free, 30-minute KP2027 PJ catalogue (private approved storage only)."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from web import kp2027_pj_drive as drive
from zipfile import ZipFile, BadZipFile
import json

CATALOG = json.loads(Path(__file__).with_name('kp2027_pj_30_catalog.json').read_text(encoding='utf-8'))
EDITION = CATALOG['edition']
ITEMS = {i['id']: i for i in CATALOG['items']}
FORMATS = {'word':('docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
           'pdf':('pdf','application/pdf')}
class Unavailable(ValueError):
    pass

def ready(config):
    try:
        drive.snapshot()
        return True
    except drive.Unavailable:
        return False

def catalogue():
    visible=tuple({k:it[k] for k in ('id','no','week','lesson','unit','tajuk','sp')} for it in ITEMS.values())
    return {'catalog_mode':'pj30-single','lessons':[x['no'] for x in visible],'items':list(visible)}

def selection(lesson_id, fmt):
    if not isinstance(lesson_id,str) or len(lesson_id)>35 or lesson_id not in ITEMS or not isinstance(fmt,str) or fmt not in FORMATS:
        raise Unavailable('Invalid private selection')
    return ITEMS[lesson_id]

def _verified_archive(batch):
    target = CATALOG['batches'][str(batch)]
    try:
        with ZipFile(BytesIO(drive.snapshot()[0])) as release:
            info = release.getinfo(target['file'])
            if info.file_size != target['bytes']:
                raise Unavailable('Unexpected private batch size')
            raw = release.read(info)
        if sha256(raw).hexdigest() != target['sha256']:
            raise Unavailable('Private payload did not match')
        return raw
    except (drive.Unavailable, KeyError, RuntimeError, BadZipFile) as exc:
        raise Unavailable('Private Drive batch unavailable') from exc

def _member(z, item, ext):
    want=item['formats'][ext]
    info=z.getinfo(want['entry'])
    if info.file_size!=want['bytes'] or not 20_000<info.file_size<250_000:
        raise Unavailable('Private asset size did not match')
    b=z.read(info)
    if sha256(b).hexdigest()!=want['sha256'] or not b.startswith(b'PK\x03\x04' if ext=='docx' else b'%PDF-'):
        raise Unavailable('Private asset contents did not match')
    return b

def private_pair(config, lesson_id, fmt):
    item=selection(lesson_id,fmt)
    raw=_verified_archive(item['batch'])
    try:
        with ZipFile(BytesIO(raw)) as z:
            if len(set(z.namelist()))!=17 or len(z.namelist())!=17:
                raise Unavailable('Malformed private batch')
            return _member(z,item,'docx'),_member(z,item,'pdf')
    except (KeyError,ValueError,RuntimeError,BadZipFile) as e:
        raise Unavailable('Malformed private batch') from e

def render_pair(docx,pdf,fmt,payload,converter=None):
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields, TeacherFieldError
    fields=parse_teacher_fields(payload)
    if fields['Masa:']:
        start,end=fields['Masa:'].split(' - ')
        def minutes(s):return int(s[:2])*60+int(s[3:])
        if minutes(end)-minutes(start)!=30:
            raise TeacherFieldError('Lesson PJ ini satu waktu: isi tempoh 30 minit.')
    labels=('Kelas:','Tarikh:','Masa:','Bil. Murid:')
    manual=fields['_reflection_mode']=='manual'
    if not manual and not any(fields[k] for k in labels):
        return docx if fmt=='word' else pdf
    from docx import Document
    d=Document(BytesIO(docx))
    if len(d.tables)!=4 or len(d.tables[0].rows)!=1:
        raise Unavailable('Unexpected Word source')
    ps=d.tables[0].cell(0,1).paragraphs
    if len(ps)!=5 or ps[0].text!='Maklumat Kelas' or any(not p.text.startswith(k) for p,k in zip(ps[1:],labels)):
        raise Unavailable('Unexpected teacher fields')
    for p,k in zip(ps[1:],labels):
        if len(p.runs)!=1:raise Unavailable('Unexpected teacher field formatting')
        if fields[k]:p.runs[0].text=k+' '+fields[k]+(' (30 minit)' if k=='Masa:' else '')
    if manual:
        row=d.tables[-1].rows[-1]
        if row.cells[0].text!='Refleksi' or len(row.cells[1].paragraphs)!=1 or len(row.cells[1].paragraphs[0].runs)!=1:
            raise Unavailable('Unexpected reflection source')
        row.cells[1].paragraphs[0].runs[0].text=fields['_reflection']
    out=BytesIO();d.save(out)
    result=out.getvalue()
    if fmt=='word':return result
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter=convert
    try: return converter(result,expected_pages=1)
    except (ValueError,RuntimeError,TypeError,OSError) as exc:
        raise Unavailable('PDF belum dapat disahkan') from exc

