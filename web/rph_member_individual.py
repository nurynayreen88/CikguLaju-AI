"""Protected individual Word RPH from immutable, reviewed member ZIPs.
Default closed. No document regeneration, quota writes, payment, URL disclosure, or full-ZIP fallback.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import struct
from zipfile import ZipFile
import logging
import os
from pathlib import Path
import re
from threading import Lock
import time
from urllib.request import Request, build_opener
import zlib

from flask import Blueprint, jsonify, request, send_file
from web import member_complete_zip as complete

API='/api/web/rph/member-individual'
FLAG='CIKGULAJU_MEMBER_INDIVIDUAL_ENABLED'
MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
# Pins come only from the prior exact-byte, existing member ZIP release.
ALIASES=('rph-terbeza-kssr-sk-draf','bright-minds-english-year1')
GROUPS={
    'kp2027-1-ENGLISH_BRIGHT':('kp2027',1,'English Bright Minds',150,ALIASES[1]),
    'kssr-2-BM':('kssr',2,'Bahasa Melayu',144,ALIASES[0]),
    'kssr-3-BM':('kssr',3,'Bahasa Melayu',137,ALIASES[0]),
    'kssr-4-BM':('kssr',4,'Bahasa Melayu',125,ALIASES[0]),
    'kssr-5-BM':('kssr',5,'Bahasa Melayu',110,ALIASES[0]),
    'kssr-4-MATH':('kssr',4,'Matematik',54,ALIASES[0]),
    'kssr-5-MATH':('kssr',5,'Matematik',40,ALIASES[0]),
    'kssr-6-MATH':('kssr',6,'Matematik',60,ALIASES[0]),
    'kssr-2-PSV':('kssr',2,'Pendidikan Seni Visual',25,ALIASES[0]),
    'kssr-4-PSV':('kssr',4,'Pendidikan Seni Visual',22,ALIASES[0]),
    'kssr-5-PSV':('kssr',5,'Pendidikan Seni Visual',24,ALIASES[0]),
}
MAX_DOC=512*1024
MAX_RANGE=MAX_DOC+512
ID=re.compile(r'(?:kp2027-1-ENGLISH_BRIGHT|kssr-[2-6]-(?:BM|MATH|PSV))-[0-9]{3}\Z')
from web.member_individual_digests import DIGESTS
# Public safe archive region pins, no private lesson catalogue.
DIR_PINS={
 ALIASES[0]:(29125815,75771,752,'2c02e31cde8039e1ca80780fe241fad065a81ce3ce24bfc3d6034e2e1b967570'),
 ALIASES[1]:(83013646,22646,193,'0207853029f25b1d41da35c6df6f987b035c467fe6e84868970b8ee21150822b')
}
LOG=logging.getLogger(__name__)
SUBJECTS={'Bahasa Melayu':('BM','RPH-BM-SK-Tahun-{y}-PdP'),
 'Matematik':('MATH','RPH_Matematik_SK_Tahun_{y}_PdP_'),
 'Pendidikan Seni Visual':('PSV','RPH_Pendidikan_Seni_Visual_SK_Tahun_{y}_PdP_')}

def directory_rows(alias, raw):
    start,size,count,digest=DIR_PINS[alias]
    if len(raw)!=size or sha256(raw).hexdigest()!=digest:
        raise ValueError('directory pin')
    e=struct.unpack_from('<4s4H2IH',raw,len(raw)-22)
    if e!=(b'PK\x05\x06',0,0,count,count,size-22,start,0):
        raise ValueError('ZIP end record')
    cursor=0;rows={};names=set();ranges=[]
    for i in range(count):
        h=struct.unpack_from('<4s6H3I5H2I',raw,cursor)
        sig,created,needed,flags,method,mtime,mdate,crc,compressed,length,nlen,extra,comment,disk,intattr,extattr,offset=h
        if sig!=b'PK\x01\x02' or needed!=20 or flags!=0 or method not in (0,8) or not 1<=nlen<=400 or extra or comment or disk or offset>=start:
            raise ValueError('central header')
        name_bytes=raw[cursor+46:cursor+46+nlen];name=name_bytes.decode('ascii')
        cursor+=46+nlen
        if cursor>size-22 or name in names or name.startswith('/') or any(x in ('','..','.') for x in name.split('/')) or '\\' in name or any(ord(c)<32 for c in name):
            raise ValueError('unsafe ZIP name')
        names.add(name)
        end=offset+30+nlen+compressed
        if end>start or length<0 or (method==0 and length!=compressed):
            raise ValueError('ZIP bounds')
        ranges.append((offset,end))
        if not name.endswith('.docx'):continue
        if alias==ALIASES[1]:
            m=re.fullmatch(r'RPH Word/CikguLaju - Bright Minds Year 1 - Lesson ([0-9]{3}) - RPH Terbeza\.docx',name)
            if m is None:raise ValueError('unexpected Word member')
            n=int(m[1]);g='kp2027-1-ENGLISH_BRIGHT'
        else:
            path=name.split('/')
            if len(path)!=3 or path[0] not in SUBJECTS:raise ValueError('unexpected Word path')
            m=re.fullmatch(r'Tahun ([2-6])',path[1])
            if m is None: raise ValueError('year')
            y=int(m[1]);code,prefix=SUBJECTS[path[0]]
            m=re.fullmatch(re.escape(prefix.format(y=y))+r'([0-9]{3})\.docx',path[2])
            if m is None:raise ValueError('unexpected Word name')
            n=int(m[1]);g=f'kssr-{y}-{code}'
        ident=f'{g}-{n:03}'
        if g not in GROUPS or GROUPS[g][4]!=alias or ident in rows or not 1<=n<=999 or not 1<=length<=MAX_DOC or not 1<=compressed<=MAX_DOC:
            raise ValueError('unexpected member')
        rows[ident]={'id':ident,'group':g,'number':n,'offset':offset,'range_size':end-offset,
            'compressed':compressed,'bytes':length,'method':method,'crc32':crc,
            'name':name_bytes,'mtime':mtime,'mdate':mdate}
    if cursor!=size-22 or len(names)!=count or Counter(x['group'] for x in rows.values())!=Counter({g:v[3] for g,v in GROUPS.items() if v[4]==alias}):
        raise ValueError('ZIP count')
    ranges.sort()
    if ranges[0][0]!=0 or ranges[-1][1]!=start or any(a[1]!=b[0] for a,b in zip(ranges,ranges[1:])):
        raise ValueError('noncontiguous ZIP members')
    return rows

class DirectoryCache:
    """Server-only authenticated range directory cache, independent per archive."""
    def __init__(self,reader,clock=time.monotonic):
        self.reader=reader;self.clock=clock;self.lock=Lock();self.cache={}
    def __call__(self,conf):
        merged={}
        with self.lock:
            for a,(start,size,_,_) in DIR_PINS.items():
                old=self.cache.get(a);now=self.clock()
                if old and now<old[1]:
                    if old[0] is not None:merged.update(old[0])
                    continue
                try:
                    from web.rph_partner_zip import SUPABASE, BUCKET
                    from web.kp2027_pj_private_web import _settings
                    from web.transisi_zip_sales import _verify_bucket
                    base,key=_settings(conf)
                    if base!=SUPABASE:raise ValueError('origin')
                    _verify_bucket(BUCKET,base,key)
                    rows=directory_rows(a,self.reader(conf,a,start,size))
                    self.cache[a]=(rows,self.clock()+600);merged.update(rows)
                except Exception:
                    self.cache[a]=(None,self.clock()+30)
        if not merged:raise ValueError('directory unavailable')
        return merged

def range_fetch(conf, alias, start, size, *, open_request=None):
    """Read one exact member payload through the existing server-only Storage client."""
    from web.rph_partner_zip import SUPABASE, BUCKET
    from web.kp2027_pj_private_web import _settings, _headers, NoRedirects
    base,key=_settings(conf)
    if base!=SUPABASE or alias not in ALIASES or not 1<=size<=MAX_RANGE:
        raise ValueError('storage scope')
    end=start+size-1
    pin=complete.PINS[alias]
    if start<0 or end>=pin['bytes']:raise ValueError('range bounds')
    path='/storage/v1/object/authenticated/'+BUCKET+'/rph-partner-word/'+complete.storage_name(alias)
    req=Request(base+path,headers={**_headers(key),'Accept':'application/octet-stream',
        'Accept-Encoding':'identity','Range':f'bytes={start}-{end}',
        'If-Match':'"'+pin['etag']+'"','Cache-Control':'no-cache'},method='GET')
    caller=open_request or build_opener(NoRedirects()).open
    with caller(req,timeout=8) as response:
        # Never read an ignored-range 200 response, even partially. No full-ZIP fallback.
        if response.status!=206:
            raise ValueError('storage partial response required')
        h=response.headers
        if (h.get('Content-Range')!=f'bytes {start}-{end}/{pin["bytes"]}'
            or h.get('Content-Length')!=str(size)
            or str(h.get('ETag','')).strip('"')!=pin['etag']
            or h.get('Content-Encoding','identity').lower()!='identity'):
            raise ValueError('storage headers mismatch')
        data=response.read(size+1)
    if len(data)!=size:raise ValueError('storage short or overlong response')
    return data

def decode(row, data):
    if len(data)!=row['range_size']:raise ValueError('member length')
    h=struct.unpack_from('<4s5H3I2H',data)
    expected=(b'PK\x03\x04',20,0,row['method'],row['mtime'],row['mdate'],row['crc32'],
        row['compressed'],row['bytes'],len(row['name']),0)
    if h!=expected or data[30:30+len(row['name'])]!=row['name']:
        raise ValueError('local header mismatch')
    payload=data[30+len(row['name']):]
    if len(payload)!=row['compressed']:raise ValueError('compressed length')
    if row['method']==0:
        result=payload
    else:
        d=zlib.decompressobj(-15)
        result=d.decompress(payload,row['bytes']+1)
        if not d.eof or d.unused_data or d.unconsumed_tail:raise ValueError('deflate stream')
    if (len(result)!=row['bytes'] or zlib.crc32(result)&0xffffffff!=row['crc32']
            or sha256(result).hexdigest() not in DIGESTS or not result.startswith(b'PK\x03\x04')):
        raise ValueError('member checksum')
    return result

def make_blueprint(*, account=None, config=None, cookie_name=None,
                   get_manifest=None, get_archives=complete.load_manifest,
                   storage_check=complete.storage_ready, reader=range_fetch,
                   enabled=None, pilot_default=False, verify_provider=True, clock=time.monotonic):
    # pilot_default remains False in review; explicit separate code change can enable
    # a guarded pilot after staging without requiring another Render env slot.
    if enabled is None:
        enabled=lambda: os.environ.get(FLAG,'1' if pilot_default else '0')=='1'
    if account is None:
        from web.english_rpt_2027_http import _account as account
    if config is None or cookie_name is None:
        from web_v1_telegram_auth_routes import _config, COOKIE
        config=_config if config is None else config
        cookie_name=COOKIE if cookie_name is None else cookie_name
    if get_manifest is None:
        get_manifest=DirectoryCache(reader,clock=clock)
    bp=Blueprint('member_individual',__name__)

    @bp.after_request
    def private(response):
        response.headers['Cache-Control']='private, no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['X-Robots-Tag']='noindex, nofollow'
        response.vary.add('Cookie')
        return response

    def denied(text,status):return jsonify(error=text),status

    def member():
        a,error=account()
        if error is not None:return None,error
        c=config()
        # Identical eligibility to the existing protected ZIP route.
        if (not isinstance(a,dict) or a.get('authenticated') is not True
          or a.get('rakan_pembangun') is not True or a.get('native_verified_member') is True
          or type(a.get('telegram_user_id')) is not int or a['telegram_user_id']<1):
            return None,denied('Khas untuk Rakan Pembangun.',403)
        if (not isinstance(c,dict) or c.get('account_backend')!='supabase'
          or not isinstance(c.get('CIKGULAJU_WEB_SESSION_SECRET'),str)
          or len(c['CIKGULAJU_WEB_SESSION_SECRET'])<32):
            return None,denied('Akses belum tersedia.',503)
        if not request.cookies.get(cookie_name):
            return None,denied('Sila log masuk semula.',401)
        if not enabled():return None,denied('RPH individu belum tersedia.',503)
        return c,None

    # Positive and negative provider capability checks are bounded, per process.
    # Cache only bool/timestamp, never document bytes or user identities. Every
    # actual download independently validates object readiness + requested member.
    probe_lock=Lock();probe_cache={}
    def probe(conf,alias,entries):
        if not verify_provider:return True
        pin=complete.PINS[alias]
        key=(alias,pin['sha256'],pin['etag'],pin['bytes'])
        with probe_lock:
            cached=probe_cache.get(key)
            current=clock()
            if cached and current<cached[1]:return cached[0]
            ok=False
            try:
                row=next(x for x in entries.values() if GROUPS[x['group']][4]==alias)
                decode(row,reader(conf,alias,row['offset'],row['range_size']))
                ok=True
            except Exception:
                LOG.warning('member_individual provider range probe unavailable alias=%s',alias)
            probe_cache[key]=(ok,clock()+(600 if ok else 60))
            return ok

    def available(conf,alias,entries,*,with_probe=True):
        e=get_archives()
        if not any(GROUPS[x['group']][4]==alias for x in entries.values()) or alias not in e or not storage_check(conf,alias,e[alias]):return False
        return not with_probe or probe(conf,alias,entries)

    @bp.get('/assets/member-individual.js')
    def asset():
        return send_file(Path(__file__).resolve().parents[1]/'web_v1_static_preview'/'member-individual.js',mimetype='application/javascript')

    @bp.get(API)
    def catalogue():
        c,error=member()
        if error is not None:return error
        try:
            entries=get_manifest(c)
            if not request.args:
                ready={a:available(c,a,entries) for a in ALIASES}
                groups=[{'key':k,'curriculum':v[0],'year':v[1],
                    'subject':v[2],'count':v[3],'status':'Draf Semakan Guru' if v[4]==ALIASES[0] else 'Bright Minds Terbeza'}
                    for k,v in GROUPS.items() if ready[v[4]]]
                return jsonify(groups=groups, message='' if all(ready.values()) else 'Sebahagian RPH individu belum tersedia. Gunakan Set ZIP RPH atau cuba semula.')
            if set(request.args)!={'group'} or len(request.args.getlist('group'))!=1:
                return denied('Pilihan tidak sah.',400)
            group=request.args['group'];g=GROUPS.get(group)
            if g is None:return denied('Bahan belum tersedia.',404)
            if not available(c,g[4],entries):return denied('Bahan belum tersedia.',503)
            return jsonify(rows=[{k:e[k] for k in ('id','number','bytes')}
                for e in sorted(entries.values(),key=lambda row:row['number']) if e['group']==group])
        except Exception:
            LOG.warning('member_individual catalogue unavailable')
            return jsonify(error='Senarai belum tersedia. Sila cuba lagi.',unavailable=True),503

    @bp.post(API+'/download')
    def download():
        # Same-origin POST prevents CSRF downloads; no user-supplied URL or Range.
        if (request.headers.get('Origin')!=complete.ORIGIN or request.args
            or request.content_length is None or not 1<=request.content_length<=160
            or request.headers.get('Range')):
            return denied('Permintaan tidak sah.',400)
        c,error=member()
        if error is not None:return error
        body=request.get_json(silent=True)
        if type(body) is not dict or set(body)!={'id'} or type(body['id']) is not str or not ID.fullmatch(body['id']):
            return denied('Pilihan tidak sah.',400)
        try:
            entries=get_manifest(c);row=entries.get(body['id'])
            if row is None:return denied('RPH belum tersedia.',404)
            group=GROUPS[row['group']];a=group[4]
            if not available(c,a,entries,with_probe=False):return denied('Bahan belum tersedia.',503)
            result=decode(row,reader(c,a,row['offset'],row['range_size']))
            # DRAF status travels with standalone file even without the ZIP's README.
            suffix='-DRAF-SEMAKAN-GURU' if a==ALIASES[0] else '-TERBEZA'
            filename='CikguLaju-RPH-'+row['id']+suffix+'.docx'
            LOG.info('member_individual download ok group=%s range_bytes=%d doc_bytes=%d',row['group'],row['compressed'],len(result))
            return send_file(BytesIO(result),mimetype=MIME,as_attachment=True,
                download_name=filename,max_age=0,conditional=False,etag=False)
        except Exception:
            LOG.warning('member_individual download unavailable')
            return denied('Muat turun belum tersedia. Gunakan Set ZIP RPH atau cuba semula.',503)
    return bp

