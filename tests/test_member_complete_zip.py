import json
from urllib.parse import urlsplit
from flask import Flask, jsonify
import pytest
from web import member_complete_zip as m

ALIAS='transisi-perdana-2027'
OTHER='bright-minds-english-year1'
PPKI='transisi-ppki-2027'
DRAF='rph-terbeza-kssr-sk-draf'
SECRET='a'*64
FIXED_TIME=1798548000

def row(alias):return {'bytes':m.PINS[alias]['bytes'],'sha256':m.PINS[alias]['sha256'],'verified':True,'etag':m.PINS[alias]['etag']}

@pytest.fixture
def fixture():
    app=Flask(__name__)
    state={'user':{'authenticated':True,'rakan_pembangun':True,'telegram_user_id':123},'backend':'supabase','now':FIXED_TIME,'ready':True,'flags':True,'signed':0}
    manifest={a:row(a) for a in (ALIAS,PPKI,OTHER,DRAF)}
    def account():
        if state['user'] is None:return None,(jsonify(error='auth'),401)
        return state['user'],None
    def config():return {'CIKGULAJU_WEB_SESSION_SECRET':SECRET,'account_backend':state['backend']}
    def sign(c,a):
        state['signed']+=1
        return 'https://soxakntcanbycjoygrcx.supabase.co/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/'+m.storage_name(a)+'?token=fictional'
    app.register_blueprint(m.make_blueprint(account=account,config=config,get_manifest=lambda:manifest if state['flags'] else {},storage_check=lambda c,a,r:state['ready'],storage_link=sign,cookie_name='fixture_session',now=lambda:state['now']))
    client=app.test_client();client.set_cookie('fixture_session','fictional-cookie')
    return client,state,manifest

def issue(c,alias=ALIAS,origin=m.ORIGIN):return c.post(m.API,json={'alias':alias},headers={'Origin':origin})
def path(c,alias=ALIAS):return issue(c,alias).get_json()['url']

def test_catalogue_member_and_no_private_path(fixture):
    c,s,ma=fixture;r=c.get(m.API);assert r.status_code==200 and len(r.get_json()['packs'])==4
    assert {p['alias'] for p in r.get_json()['packs']}=={ALIAS,PPKI,OTHER,DRAF}
    assert 'rph-partner-word' not in r.text and 'sha256' not in r.text and 'etag' not in r.text
    assert r.headers['Cache-Control']=='private, no-store'

def test_nonmember_denied(fixture):
    c,s,_=fixture;s['user']['rakan_pembangun']=False;assert c.get(m.API).status_code==403;assert issue(c).status_code==403

def test_anonymous_denied(fixture):
    c,s,_=fixture;s['user']=None;assert c.get(m.API).status_code==401

def test_native_synthetic_rejected(fixture):
    c,s,_=fixture;s['user']['native_verified_member']=True;assert c.get(m.API).status_code==403

def test_bad_uid(fixture):
    c,s,_=fixture;s['user']['telegram_user_id']=True;assert c.get(m.API).status_code==403

def test_wrong_backend(fixture):
    c,s,_=fixture;s['backend']='sqlite';assert c.get(m.API).status_code==503

def test_missing_cookie(fixture):
    c,s,_=fixture;c.delete_cookie('fixture_session');assert c.get(m.API).status_code==401

def test_origin_and_unknown_alias(fixture):
    c,s,_=fixture;assert issue(c,origin='https://example.com').status_code==400;assert issue(c,alias='ppki').status_code==404;assert c.post(m.API,json={'alias':ALIAS,'object_path':'other.zip'},headers={'Origin':m.ORIGIN}).status_code==400

def test_exact_download_and_no_member_quota(fixture):
    c,s,_=fixture
    for _ in range(7):
        r=c.get(path(c));assert r.status_code==302 and m.storage_name(ALIAS) in r.location and urlsplit(r.location).netloc=='soxakntcanbycjoygrcx.supabase.co'
    assert s['signed']==7

def test_expired_and_tampered(fixture):
    c,s,_=fixture;u=path(c);assert c.get(u[:-1]+('0' if u[-1]!='0' else '1')).status_code==403;s['now']+=121;assert c.get(u).status_code==403;assert s['signed']==0

def test_account_and_session_cross_replay(fixture):
    c,s,_=fixture;u=path(c);s['user']['telegram_user_id']=456;assert c.get(u).status_code==403;s['user']['telegram_user_id']=123;c.set_cookie('fixture_session','other-cookie');assert c.get(u).status_code==403

def test_wrong_alias_replay(fixture):
    c,s,_=fixture;u=path(c).replace(ALIAS,OTHER);assert c.get(u).status_code==403

def test_revocation_before_download(fixture):
    c,s,_=fixture;u=path(c);s['user']['rakan_pembangun']=False;assert c.get(u).status_code==403

def test_disabled_manifest(fixture):
    c,s,_=fixture;u=path(c);s['flags']=False;assert c.get(m.API).get_json()['packs']==[];assert c.get(u).status_code==404

def test_storage_changed_or_unverified_metadata(fixture):
    c,s,_=fixture;u=path(c,OTHER);s['ready']=False;assert c.get(m.API).get_json()['packs']==[];assert c.get(u).status_code==503 and s['signed']==0

def test_manifest_fixed_pins_and_duplicates():
    valid=row(OTHER);env={m.FLAG:'1',m.MANIFEST_ENV:json.dumps({OTHER:valid})}
    assert list(m.load_manifest(environ=env))==[OTHER]
    for bad in [dict(valid,bytes=1),dict(valid,etag='attacker'),dict(valid,object_path='another'),dict(valid,verified=False),dict(valid,sha256='0'*64)]:
        env[m.MANIFEST_ENV]=json.dumps({OTHER:bad});assert m.load_manifest(environ=env)=={}
    env[m.MANIFEST_ENV]='{"'+OTHER+'":'+json.dumps(valid)+',"'+OTHER+'":'+json.dumps(valid)+'}';assert m.load_manifest(environ=env)=={}
    assert m.load_manifest(environ={m.FLAG:'0'})=={}
    assert set(m.load_manifest(environ={}))=={ALIAS,PPKI,OTHER,DRAF}
    assert m.load_manifest(environ={m.FLAG:'garbage'})=={}


def test_ppki_exact_pin_and_protected_download(fixture):
    c,s,_=fixture
    assert m.storage_name(PPKI)=='member-complete-transisi-ppki-2027-7cc92b8b72aab878.zip'
    assert m.PINS[PPKI]['bytes']==57937296
    u=path(c,PPKI);r=c.get(u);assert r.status_code==302 and m.storage_name(PPKI) in r.location
    assert c.get(u.replace(PPKI,ALIAS)).status_code==403
    s['ready']=False;assert c.get(u).status_code==503
    s['user']['rakan_pembangun']=False;assert c.get(u).status_code==403

def test_draf_exact_pin_label_and_private_gate(fixture):
    c,s,_=fixture
    p=next(p for p in c.get(m.API).get_json()['packs'] if p['alias']==DRAF)
    assert 'Draf Semakan Guru' in p['label'] and '741 RPH Word' in p['detail']
    assert 'bukan set lengkap' in p['detail']
    assert m.storage_name(DRAF)=='member-complete-rph-terbeza-kssr-sk-draf-3c417bb33d580de6.zip'
    assert m.PINS[DRAF]['bytes']==29201586
    assert m.PINS[DRAF]['etag']=='532bee385a533a29596e2d17b2babc72-5'
    u=path(c,DRAF)
    r=c.get(u);assert r.status_code==302 and m.storage_name(DRAF) in r.location
    s['ready']=False;assert c.get(u).status_code==503
    s['user']['rakan_pembangun']=False;assert c.get(u).status_code==403 and issue(c,DRAF).status_code==403
