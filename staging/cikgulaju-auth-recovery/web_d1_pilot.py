"""Isolated same-origin web fixture. No fallback to Supabase or local SQLite."""
import re
import secrets
from urllib.parse import urlsplit

import requests
from flask import Flask, Response, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from recovery_pilot import COOKIE, digest, DUMMY_PASSWORD_HASH

class BrokerUnavailable(Exception):
    pass

def create_d1_pilot(origin, broker_url, broker_secret, *, local_fixture=False):
    parsed = urlsplit(broker_url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('','/'):
        raise ValueError('Use a fixed broker origin')
    if not parsed.hostname or not (parsed.scheme == 'https' or
        (local_fixture and parsed.scheme == 'http' and parsed.hostname == '127.0.0.1')):
        raise ValueError('HTTPS required')
    if not re.fullmatch('[0-9a-f]{64}', broker_secret):
        raise ValueError('Broker secret is required')
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 4096

    def call(op, **data):
        try:
            raw = requests.post(broker_url.rstrip('/')+'/'+op, json=data,
                headers={'Authorization': 'Bearer '+broker_secret},
                timeout=(2,4), allow_redirects=False)
            if raw.status_code == 429:
                return Response(status=429)
            if raw.status_code != 200:
                raise BrokerUnavailable
            return raw.json()
        except (requests.RequestException, ValueError):
            raise BrokerUnavailable from None

    @app.errorhandler(BrokerUnavailable)
    def storage_down(_):
        return Response(status=503)

    @app.before_request
    def origin_check():
        if request.method=='POST' and request.headers.get('Origin')!=origin:
            return Response(status=403)

    @app.after_request
    def private(resp):
        resp.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'})
        return resp

    @app.post('/pilot/tetapkan')
    def setup():
        code=request.form.get('code','')
        pw=request.form.get('password','')
        if not re.fullmatch('[a-zA-Z0-9_-]{43}',code) or not 12<=len(pw)<=128:
            return Response(status=400)
        result=call('consume', invite=digest(code), hash=generate_password_hash(pw), ip=digest('setup:'+str(request.remote_addr)))
        if isinstance(result,Response):
            return result
        return Response(status=204 if result is True else 403)

    @app.post('/pilot/masuk')
    def login():
        email=request.form.get('email','').strip().casefold()
        pw=request.form.get('password','')
        if not 3<=len(email)<=254 or not 1<=len(pw)<=128:
            return Response(status=401)
        user=call('login',email=email, ip=digest('login-ip:'+str(request.remote_addr)),
                  emailLimiter=digest('login-email:'+email))
        if isinstance(user,Response):
            return user
        if not check_password_hash(user['password_hash'] if user else DUMMY_PASSWORD_HASH,pw) or not user:
            return Response(status=401)
        token=secrets.token_urlsafe(32)
        if call('session', subject=user['subject'], generation=user['generation'],session=digest(token)) is not True:
            return Response(status=401)
        # Reject accounts not admitted to this pilot. No permission is inferred from e-mail.
        if call('authorize',session=digest(token),scope='app-login') is not True:
            call('signout',session=digest(token))
            return Response(status=403)
        resp=Response(status=204)
        resp.set_cookie(COOKIE,token,max_age=3600,secure=True,httponly=True,samesite='Strict',path='/')
        return resp

    def session_key():
        raw=request.cookies.get(COOKIE,'')
        return digest(raw) if re.fullmatch('[a-zA-Z0-9_-]{43}',raw) else None

    @app.get('/pilot/akses')
    def access():
        key=session_key()
        if not key or call('authorize',session=key,scope='app-login') is not True:
            return Response(status=401)
        grants=[s for s in ('rakan-download','admin-review') if call('authorize',session=key,scope=s) is True]
        return jsonify(scopes=grants)

    @app.post('/pilot/keluar')
    def logout():
        key=session_key()
        if key:
            call('signout', session=key)
        out=Response(status=204)
        out.delete_cookie(COOKIE,secure=True,httponly=True,samesite='Strict',path='/')
        return out

    return app
