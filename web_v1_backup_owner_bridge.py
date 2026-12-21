"""Owner-only same-origin Telegram verification for CikguLaju backup.
No ordinary user registration, no app cookie or admin privilege elevation.
The existing Telegram verifier and server-configured admin ID are authoritative.
"""
import hashlib, hmac, json, os, re, secrets, time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from web_v1_telegram_login import verify_telegram_login

ORIGIN='https://cikgulaju-web.onrender.com'
BROKER='https://cikgulaju-auth-broker.nurynayreen88-44f.workers.dev'
HEX=re.compile(r'[a-f0-9]{64}\Z')
ID=re.compile(r'[1-9][0-9]{0,17}\Z')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def verify_owner(payload, env, now=None):
    """Never use a browser-provided admin ID or email to select an owner."""
    ids=env.get('CIKGULAJU_WEB_ADMIN_IDS','').strip()
    token=env.get('CIKGULAJU_WEB_BOT_TOKEN','')
    if not ID.fullmatch(ids) or not token or not isinstance(payload,dict):
        return None
    # Existing verifier validates signature and age; reject data from other bots.
    uid=verify_telegram_login(payload,token,now=now,max_age_seconds=300)
    if uid is None or str(uid)!=ids:
        return None
    return {'subject':str(uid),'proof':payload['hash'].lower(),'auth_date':int(payload['auth_date'])}

def broker_call(op, data, env):
    secret=env.get('CIKGULAJU_D1_AUTH_APP_SECRET','')
    if env.get('CIKGULAJU_D1_OWNER_PILOT')!='1' or not HEX.fullmatch(secret):
        raise RuntimeError('Pilot disabled')
    if op not in ('telegram-owner','authorize','signout','account-context'):
        raise ValueError('Invalid broker operation')
    # Identify this owned server-side client (Cloudflare rejects the default urllib UA).
    req=Request(BROKER+'/'+op,data=json.dumps(data,separators=(',',':')).encode(),headers={'Authorization':'Bearer '+secret,'Content-Type':'application/json','User-Agent':'CikguLaju-AuthBridge/1.0 (+https://cikgulaju-web.onrender.com)'},method='POST')
    with build_opener(NoRedirect()).open(req,timeout=6) as response:
        if response.status!=200: raise RuntimeError('Broker unavailable')
        body=response.read(2049)
        if len(body)>2048: raise RuntimeError('Invalid broker response')
        return json.loads(body)

def login(payload,env,call=broker_call,now=None):
    proof=verify_owner(payload,env,now=now)
    if not proof: return None
    session=secrets.token_urlsafe(32)
    digest=hashlib.sha256(session.encode('ascii')).hexdigest()
    if call('telegram-owner',{**proof,'session':digest},env) is not True:
        return None
    auth=call('authorize',{'session':digest,'scope':'app-login'},env)
    if not isinstance(auth,dict) or auth.get('subject')!=proof['subject']:
        call('signout',{'session':digest},env)
        return None
    return session

def authorize(session,env,call=broker_call):
    if not isinstance(session,str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',session):
        return False
    owner=env.get('CIKGULAJU_WEB_ADMIN_IDS','').strip()
    if not ID.fullmatch(owner): return False
    result=call('authorize',{'session':hashlib.sha256(session.encode('ascii')).hexdigest(),'scope':'app-login'},env)
    return isinstance(result,dict) and result.get('subject')==owner

