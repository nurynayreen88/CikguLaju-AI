from types import SimpleNamespace
from unittest.mock import patch
import pytest
from werkzeug.security import generate_password_hash
from web_d1_pilot import create_d1_pilot

STAGE='https://pilot.example.invalid'
BROKER='https://fictional-test-worker.example.workers.dev'
KEY='0'*64  # synthetic mock only
PASSWORD='synthetic-preview-only'
MAIL='owner-test@example.invalid'
def create(**kw):return create_d1_pilot(STAGE,BROKER,KEY,remote_preview_broker_origin=BROKER,**kw)
def send(c,route,**data):
    return c.post(route,base_url=STAGE,data=data,headers={'Origin':STAGE})
def test_default_no_remote_browser_forms():
    c=create().test_client()
    assert c.get('/log-masuk-semula',base_url=STAGE).status_code==404
@pytest.mark.parametrize(('origin','broker','fixture'),[
    ('https://cikgulaju-web.onrender.com',BROKER,False),
    ('http://pilot.example.invalid',BROKER,False),
    (STAGE,'http://127.0.0.1',False),
    (STAGE,'https://other.example.invalid',False),
    (STAGE,BROKER,True),
])
def test_no_main_or_unapproved_transport(origin,broker,fixture):
    with pytest.raises(ValueError):
        create_d1_pilot(origin,broker,KEY,remote_preview=True,local_fixture=fixture,remote_preview_broker_origin=BROKER)
def test_explicit_pilot_origin_required():
    with pytest.raises(ValueError):
        create_d1_pilot(STAGE,BROKER,KEY,remote_preview=True)

def test_preview_rejects_real_email_and_enrollment_before_network():
    c=create(remote_preview=True).test_client()
    with patch('web_d1_pilot.requests.post') as post:
        path='/pilot/tetapkan'
        assert c.get(path,base_url=STAGE).status_code==404
        assert send(c,path,code='a'*43,password=PASSWORD).status_code==404
        assert send(c,'/pilot/masuk',email='member@example.org',password=PASSWORD).status_code==401
        assert c.post('/pilot/masuk',base_url=STAGE,data={'email':MAIL,'password':PASSWORD}).status_code==403
        post.assert_not_called()
def test_browser_to_https_broker_contract():
    c=create(remote_preview=True).test_client()
    assert b'Akaun rekaan sahaja' in c.get('/log-masuk-semula',base_url=STAGE).data
    mock_hash=generate_password_hash(PASSWORD)
    calls=[]
    def broker(endpoint,**kwargs):
        endpoint=endpoint.removeprefix(BROKER+'/')
        calls.append(endpoint)
        assert kwargs['allow_redirects'] is False and kwargs['headers']['Authorization']=='Bearer '+KEY
        if endpoint=='login':
            assert kwargs['json']['email']==MAIL
            value={'password_hash':mock_hash,'subject':'fictional','generation':0}
        elif endpoint=='session':
            assert kwargs['json']['subject']=='fictional'
            value=True
        elif endpoint=='authorize':
            value=kwargs['json']['scope']=='app-login'
        elif endpoint=='signout':
            value=True
        else:
            raise AssertionError(endpoint)
        return SimpleNamespace(status_code=200,json=lambda:value)
    with patch('web_d1_pilot.requests.post',side_effect=broker):
        r=send(c,'/pilot/masuk',email=MAIL,password=PASSWORD,preview='1')
        assert r.status_code==303 and r.headers['Location']=='/pilot/ruang-ujian'
        assert all(v in r.headers['Set-Cookie'] for v in ['Secure','HttpOnly','SameSite=Strict'])
        assert b'Anda sudah log masuk' in c.get(r.headers['Location'],base_url=STAGE).data
        assert c.get('/pilot/akses',base_url=STAGE).json=={'scopes':[]}
        assert send(c,'/pilot/keluar').status_code==204
        assert c.get('/pilot/akses',base_url=STAGE).status_code==401
    assert calls==['login','session','authorize','authorize','authorize','authorize','signout']
