"""Rakan-only complete ZIPs: private Supabase Storage, no Cloudflare or quota writes.
Existing Word banks and purchaser routes are not touched. Exact private object pins fail closed, with an opt-out flag.
"""
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode

from flask import Blueprint, jsonify, request, send_file, redirect

ORIGIN = 'https://cikgulaju-web.onrender.com'
API = '/api/web/rph/member-complete-zip'
FLAG = 'CIKGULAJU_MEMBER_COMPLETE_ZIP_ENABLED'
MANIFEST_ENV = 'CIKGULAJU_MEMBER_COMPLETE_ZIP_MANIFEST'
TAG_RE = re.compile(r'[a-f0-9]{32}(?:-[1-9][0-9]*)?\Z')
TOKEN_RE = re.compile(r'(\d{10})\.([a-f0-9]{64})\Z')
# Exact verified, owner-approved complete package pins only.
PINS = {
    'transisi-perdana-2027': {
        'label': 'Set Lengkap Transisi Tahun 1 Perdana 2027',
        'filename': 'CikguLaju-Set-Lengkap-Transisi-Perdana-2027.zip',
        'bytes': 83659465,
        'sha256': '6501ca5d40229d3dac76d8978f36eabcddf3d45230f0fac43a984cb0fb0a6586',
        'etag': '0af1d81d6e76e5aad42afd36f82173c4-9',
        'detail': 'RPH, modul, jadual dan bahan tambahan',
    },
    'transisi-ppki-2027': {
        'label': 'Set Lengkap Transisi Tahun 1 PPKI 2027',
        'filename': 'CikguLaju-Set-Lengkap-Transisi-PPKI-2027.zip',
        'bytes': 57937296,
        'sha256': '7cc92b8b72aab87812e515a6ba7e22a83ea80d670bf5618338bec7e0d1027662',
        'etag': 'd6e6ae54149aed90e7489941affb3bc0-8',
        'detail': '100 RPH Word, modul 100 aktiviti + 20 pengukuhan, BBM dan jadual',
    },
    'rph-terbeza-kssr-sk-draf': {
        'label': 'RPH Pembelajaran Terbeza KSSR SK – Draf Semakan Guru',
        'filename': 'CikguLaju-RPH-Terbeza-Draf-Semakan-Guru-741-Word-KSSR-SK.zip',
        'bytes': 29201586,
        'sha256': '3c417bb33d580de63c77d2e2afd8508a71e0224f575d7938c126847507f13745',
        'etag': '532bee385a533a29596e2d17b2babc72-5',
        'detail': '741 RPH Word pilihan: BM (516), Matematik (154), PSV (71). Draf Semakan Guru – semak RPT dan tarikh sebelum digunakan; bukan set lengkap atau status READY.',
    },
    'bright-minds-english-year1': {
        'label': 'Set Lengkap English Year 1 Bright Minds',
        'filename': 'CikguLaju-Set-Lengkap-English-Year-1-Bright-Minds.zip',
        'bytes': 83036292,
        'sha256': '9a932e40d56a8b1579fe5e2f76f49fcc9bd5f9c2e35e78c6d4b4c801c9fdc53e',
        'etag': '401dfd5685fda1ebeed8876f67efdd26-9',
        'detail': '150 RPH Word terbeza, panduan guru dan BBM',
    },
}


def load_manifest(environ=os.environ):
    if environ.get(FLAG, '1') != '1':
        return {}
    # Only the exact owner-approved objects independently downloaded
    # and verified after upload; readiness still checks private bucket, name,
    # size and ETag before any catalogue card or signed URL is returned.
    if MANIFEST_ENV not in environ:
        return {a:{'etag':p['etag'],'sha256':p['sha256'],'bytes':p['bytes'],'verified':True}
                for a,p in PINS.items()}
    try:
        raw = environ.get(MANIFEST_ENV, '').encode('utf-8')
        if not 1 <= len(raw) <= 8192:
            return {}
        def unique(pairs):
            d = {}
            for k, v in pairs:
                if k in d:
                    raise ValueError('duplicate key')
                d[k] = v
            return d
        data = json.loads(raw, object_pairs_hook=unique)
        if not isinstance(data, dict) or set(data) - set(PINS):
            return {}
        for alias, row in data.items():
            if (not isinstance(row, dict) or set(row) != {'etag','sha256','bytes','verified'}
                or row['verified'] is not True or type(row['bytes']) is not int
                or row['bytes'] != PINS[alias]['bytes'] or row['sha256'] != PINS[alias]['sha256']
                or not isinstance(row['etag'],str) or not TAG_RE.fullmatch(row['etag'])
                or row['etag'] != PINS[alias]['etag']):
                return {}
        return data
    except (ValueError, TypeError):
        return {}


def _sign(secret, uid, session, alias, issued):
    message = json.dumps(['member-complete-zip-v1',uid,session,alias,issued], separators=(',',':')).encode()
    return hmac.new(secret.encode(), message, sha256).hexdigest()


def token_for(secret, uid, session, alias, now):
    return f'{now}.{_sign(secret,uid,session,alias,now)}'


def valid_token(secret, uid, session, alias, token, now):
    m = TOKEN_RE.fullmatch(token) if isinstance(token, str) else None
    if not m:
        return False
    issued=int(m[1])
    return -2 <= now-issued <= 120 and hmac.compare_digest(m[2],_sign(secret,uid,session,alias,issued))


def storage_name(alias):
    return 'member-complete-'+alias+'-'+PINS[alias]['sha256'][:16]+'.zip'

def storage_ready(conf,alias,row):
    from web.rph_partner_zip import _pinned_zip_ready
    return _pinned_zip_ready(conf,storage_name(alias),row['bytes'],row['etag'])

def storage_signed(conf,alias):
    from web.rph_partner_zip import _signed, BUCKET
    return _signed(conf,'/object/sign/'+BUCKET+'/rph-partner-word/'+storage_name(alias),PINS[alias]['filename'])

def make_blueprint(*, account=None, config=None, get_manifest=load_manifest,
                   storage_check=storage_ready, storage_link=storage_signed,
                   cookie_name=None, now=time.time):
    if account is None:
        from web.english_rpt_2027_http import _account as account
    if config is None or cookie_name is None:
        from web_v1_telegram_auth_routes import _config, COOKIE
        config = _config if config is None else config
        cookie_name = COOKIE if cookie_name is None else cookie_name
    bp = Blueprint('member_complete_zip',__name__)

    @bp.after_request
    def private(response):
        response.headers['Cache-Control']='private, no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['X-Robots-Tag']='noindex, nofollow'
        response.vary.add('Cookie')
        return response

    def denied(message, status):
        return jsonify(error=message), status

    def member():
        a, error = account()
        if error is not None:
            return None,error
        c=config()
        if (not isinstance(a,dict) or a.get('authenticated') is not True
            or a.get('rakan_pembangun') is not True or a.get('native_verified_member') is True
            or type(a.get('telegram_user_id')) is not int or a['telegram_user_id'] < 1):
            return None,denied('Khas untuk Rakan Pembangun.',403)
        if (not isinstance(c,dict) or c.get('account_backend')!='supabase'
                or not isinstance(c.get('CIKGULAJU_WEB_SESSION_SECRET'),str)
                or len(c['CIKGULAJU_WEB_SESSION_SECRET'])<32):
            return None,denied('Akses ZIP belum tersedia.',503)
        session=request.cookies.get(cookie_name)
        if not session:
            return None,denied('Sila log masuk semula.',401)
        return (a['telegram_user_id'],session,c['CIKGULAJU_WEB_SESSION_SECRET']),None

    @bp.get('/assets/member-complete-zip.js')
    def asset():
        return send_file(Path(__file__).resolve().parents[1]/'web_v1_static_preview'/'member-complete-zip.js',mimetype='application/javascript')

    @bp.get(API)
    def catalogue():
        identity,error=member()
        if error is not None:return error
        if request.args:return denied('Permintaan tidak sah.',400)
        entries=get_manifest()
        conf=config()
        return jsonify(packs=[{'alias':alias,**{k:PINS[alias][k] for k in ('label','bytes','detail')}}
                              for alias in PINS if alias in entries and storage_check(conf,alias,entries[alias])])

    @bp.post(API)
    def issue():
        if (request.headers.get('Origin') != ORIGIN or request.args or
                request.content_length is None or not 1 <= request.content_length <= 200):
            return denied('Permintaan tidak sah.',400)
        identity,error=member()
        if error is not None:return error
        body=request.get_json(silent=True)
        if not isinstance(body,dict) or set(body)!={'alias'} or not isinstance(body['alias'],str):
            return denied('Pilihan tidak sah.',400)
        alias=body['alias']
        if alias not in get_manifest() or alias not in PINS:
            return denied('Set ZIP belum tersedia.',404)
        uid,session,secret=identity
        token=token_for(secret,uid,session,alias,int(now()))
        return jsonify(url=API+'/'+alias+'/download?'+urlencode({'token':token}))

    @bp.get(API+'/<alias>/download')
    def download(alias):
        identity,error=member()
        if error is not None:return error
        if set(request.args)!={'token'} or len(request.args.getlist('token'))!=1:
            return denied('Pautan tidak sah.',400)
        entries=get_manifest()
        if alias not in entries or alias not in PINS:
            return denied('Set ZIP belum tersedia.',404)
        uid,session,secret=identity
        if not valid_token(secret,uid,session,alias,request.args['token'],int(now())):
            return denied('Pautan tamat atau bukan sesi ini.',403)
        try:
            conf=config()
            if not storage_check(conf,alias,entries[alias]):
                return denied('ZIP belum tersedia.',503)
            # Only the preverified immutable object in the existing private bucket.
            # Signed URL is short-lived and generated server-side via existing helper.
            return redirect(storage_link(conf,alias),code=302)
        except Exception:
            return denied('ZIP belum dapat disediakan. Sila cuba lagi.',503)
    return bp
