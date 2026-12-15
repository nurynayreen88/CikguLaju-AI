"""Optional KP2027 PI reference edition; inaccessible unless a reviewed manifest is installed."""
import json,re
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
from time import monotonic
from urllib.parse import quote
from urllib.request import build_opener, Request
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


CONTROL="kp27-pi-sesi/preview-publication.json"
_control_cache={}

@lru_cache(maxsize=1)
def manifest_digest():
    return sha256(RELEASE.read_bytes()).hexdigest()

def parse_publication(raw, expected_digest):
    if not isinstance(raw,bytes) or not 0<len(raw)<=512:
        return None
    try:
        doc=json.loads(raw)
    except (ValueError,UnicodeError):
        return None
    if type(doc) is not dict or doc.get("manifest_sha256")!=expected_digest:
        return None
    mode=doc.get("mode")
    if mode=="live" and set(doc)=={"manifest_sha256","mode"}:
        return ("live",None)
    uid=doc.get("reviewer_id")
    if (mode=="preview" and set(doc)=={"manifest_sha256","mode","reviewer_id"}
        and type(uid) is int and 0<uid<2**63):
        return ("preview",uid)
    return None

def publication(cfg):
    """Read the exact edition's private release marker, or fail closed."""
    if manifest() is None:
        return None
    return read_private_publication(cfg, CONTROL, manifest_digest())

def read_private_publication(cfg, control, digest):
    if not cfg or cfg.get("account_backend")!="supabase":
        return None
    from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings
    try:
        base,key=_server_settings(cfg)
        cache_key=(base,control,digest)
        end,current=_control_cache.get(cache_key,(0,None))
        if monotonic()<end:
            return current
        headers={"apikey":key,"Accept":"application/json","Cache-Control":"no-store"}
        if not key.startswith("sb_secret_"):
            headers["Authorization"]="Bearer "+key
        obj=quote(control,safe="")
        url=f"{base}/storage/v1/object/authenticated/cikgulaju-materials/{obj}"
        with build_opener(NoRedirects()).open(Request(url,headers=headers),timeout=4) as res:
            raw=res.read(513) if res.status==200 else b""
        value=parse_publication(raw,digest)
    except Exception:
        value=None
    if "cache_key" in locals():
        if len(_control_cache)>=8 and cache_key not in _control_cache:
            _control_cache.clear()
        _control_cache[cache_key]=(monotonic()+4,value)
    return value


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
