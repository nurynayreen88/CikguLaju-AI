"""Optional KP2027 PI reference edition; inaccessible unless a reviewed manifest is installed."""
import json,re
from pathlib import Path
from functools import lru_cache
from web.ppki_pi_duration_options import InvalidSelection, Lesson, resolve, duration_from_schedule

SLUG="pendidikan-islam-bertempoh"
CODE="PI_PK_RUJUKAN"
LABEL="Pendidikan Islam (Rujukan sementara)"
RELEASE=Path(__file__).with_name("ppki_pi_duration_manifest.json")
WEEKS=(5,*range(7,18),*range(20,39),40)

@lru_cache(maxsize=1)
def manifest():
    # An absent manifest is a normal disabled state, not a production error.
    if not RELEASE.is_file():
        return None
    obj=json.loads(RELEASE.read_bytes())
    if obj['code']!=CODE or obj['label']!=LABEL or obj['reviewed'] is not True:
        raise ValueError("Calon Pendidikan Islam belum disahkan.")
    if set(obj['rpt'])!={"docx","pdf"}:
        raise ValueError("RPT pack incomplete.")
    expected=[(w,s) for w in WEEKS for s in range(1,7)]
    if [(r['week'],r['slot']) for r in obj['items']]!=expected:
        raise ValueError("Week or slot mapping does not match the approved schedule.")
    if [row['id'] for row in obj['items']]!=list(range(1,193)):
        raise ValueError("RPH inventory incomplete.")
    if len(obj['archives']) not in (1,2,3):
        raise ValueError("Unexpected archive count.")
    for a in obj['archives']:
        if (not re.fullmatch(r"kp27-pi-sesi/[A-Za-z0-9-]+\.zip",a['name']) 
             or not re.fullmatch('[0-9a-f]{64}',a['sha256']) 
             or type(a['bytes']) is not int or not 0<a['bytes']<=21_000_000):
            raise ValueError("Unsafe archive entry.")
    return obj


def selection(obj, payload):
    idx={r['id']:r for r in obj['items']}
    picked = idx.get(payload['lesson'])
    if not picked:
        raise InvalidSelection('Bahan waktu ini tidak tersedia.')
    slots={(r['week'],r['slot']):Lesson(r['week'],r['slot'],r['title'],tuple(r['standards'])) for r in obj['items']}
    positions={(x['week'],x['slot']):x for x in obj['items']}
    minutes=payload.get('minutes'); school=payload.get('school_type')
    lessons=resolve(slots,picked['week'],picked['slot'],minutes,school)
    if payload.get('teacher_start') or payload.get('teacher_end'):
        if duration_from_schedule(payload.get('teacher_start'),payload.get('teacher_end'))!=minutes:
            raise InvalidSelection('Masa guru tidak sepadan dengan tempoh PdP yang dipilih.')
    return lessons,[positions[r.week,r.slot] for r in lessons]

def available_item(row):
    return {k:row[k] for k in ('id','field','title','sp','week','slot')}

def render(read_member, obj, payload, fields, needs_fields, verify_pdf):
    from web.ppki_pi_duration_doc import combine,decorate
    lessons, rows=selection(obj,payload)
    fmt=payload['format'];minutes=payload['minutes']
    if minutes==30 and not needs_fields(fields):
        return read_member(SLUG,rows[0][fmt],fmt)
    word_source=[read_member(SLUG,x['docx'],'docx')[0] for x in rows]
    doc=combine(lessons,word_source) if minutes==60 else word_source[0]
    if needs_fields(fields):
        doc=decorate(doc,fields,minutes)
    name=f"RPH-PI-PK-T1-M{lessons[0].week:02}-W{lessons[0].slot}-{minutes}min.{fmt}"
    return (doc if fmt=='docx' else verify_pdf(doc),name)
