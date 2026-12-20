"""Isolated same-origin web fixture. No fallback to Supabase or local SQLite."""
import re
import secrets
from urllib.parse import urlsplit

import requests
from flask import Flask, Response, jsonify, redirect, request
from werkzeug.security import check_password_hash, generate_password_hash

from recovery_pilot import COOKIE, digest, DUMMY_PASSWORD_HASH

class BrokerUnavailable(Exception):
    pass

def create_d1_pilot(
    origin, broker_url, broker_secret, *, local_fixture=False, remote_preview=False,
    remote_preview_broker_origin=None,
):
    # The browser preview is independent of the loopback HTTP exemption.
    # A remote pilot never provisions users or accepts real email addresses.
    if remote_preview:
        browser = urlsplit(origin)
        if (local_fixture or browser.scheme != 'https' or not browser.hostname
            or browser.netloc != browser.hostname
            or browser.path or browser.query or browser.fragment
            or browser.hostname in {'localhost', '127.0.0.1', 'cikgulaju-web.onrender.com'}):
            raise ValueError('Use a separate HTTPS preview origin')
    show_forms = local_fixture or remote_preview
    parsed = urlsplit(broker_url)
    if remote_preview and (parsed.scheme != 'https' or not parsed.hostname
            or not parsed.hostname.endswith('.workers.dev')
            or parsed.netloc != parsed.hostname
            or remote_preview_broker_origin != f'https://{parsed.netloc}'):
        raise ValueError('Remote preview requires the configured isolated pilot Worker')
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
        if remote_preview:
            return Response(status=404)
        code=request.form.get('code','')
        pw=request.form.get('password','')
        if not re.fullmatch('[a-zA-Z0-9_-]{43}',code) or not 12<=len(pw)<=128:
            return Response(status=400)
        result=call('consume', invite=digest(code), hash=generate_password_hash(pw), ip=digest('setup:'+str(request.remote_addr)))
        if isinstance(result,Response):
            return result
        if result is True and local_fixture and request.form.get('preview')=='1':
            return redirect('/log-masuk-semula',303)
        return Response(status=204 if result is True else 403)

    @app.post('/pilot/masuk')
    def login():
        email=request.form.get('email','').strip().casefold()
        pw=request.form.get('password','')
        if remote_preview and not re.fullmatch(r'[a-z0-9][a-z0-9._+-]{0,63}@example\.invalid', email):
            return Response(status=401)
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
        resp=redirect('/pilot/ruang-ujian',303) if show_forms and request.form.get('preview')=='1' else Response(status=204)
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
        # The isolated broker does not accept admin permissions from this flow.
        if call('authorize', session=key, scope='rakan-download') is True:
            return jsonify(scopes=['rakan-download'])
        return jsonify(scopes=[])

    @app.post('/pilot/keluar')
    def logout():
        key=session_key()
        if key:
            call('signout', session=key)
        out=Response(status=204)
        out.delete_cookie(COOKIE,secure=True,httponly=True,samesite='Strict',path='/')
        return out

    if show_forms:
        def form(title, body):
            return Response(f"""<!doctype html><html lang="ms"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} | CikguLaju</title>
<style>
body{{background:#f0f8f5;color:#143d34;font:1rem system-ui;margin:0;padding:20px}}
main{{box-sizing:border-box;background:white;border-radius:16px;border:1px solid #c6ded4;max-width:32rem;margin:4vh auto;padding:1.25rem}}
h1{{font-size:1.5rem;margin-top:.45rem}}label{{display:block;margin:12px 0 4px;font-weight:650}}
input,button{{box-sizing:border-box;width:100%;min-height:46px;border:1px solid #b8d4c9;border-radius:8px;padding:9px;font:inherit}}
button{{background:#086753;color:white;margin-top:16px;font-weight:700}}a{{color:#075f4c}}
:focus-visible{{outline:3px solid #087568;outline-offset:3px}}
</style><main><strong>CikguLaju</strong><h1>{title}</h1>{body}</main></html>""",mimetype='text/html')

        @app.get('/log-masuk-semula',endpoint='cikgulaju_recovery_form')
        def recovery_form():
            intro = ('<p>Akaun rekaan sahaja. Jangan masukkan kata laluan sebenar.</p>'
                     if remote_preview else '<p>Gunakan e-mel akaun CikguLaju sedia ada.</p>')
            setup_link = ('' if remote_preview else
                          '<p><a href="/pilot/tetapkan">Ada kod persediaan? Tetapkan kata laluan</a></p>')
            return form('Ruang log masuk baharu', f"""
{intro}
<form method="post" action="/pilot/masuk">
<input type="hidden" name="preview" value="1">
<label for="cl-email">E-mel akaun</label>
<input id="cl-email" name="email" type="email" autocomplete="username" maxlength="254" required>
<label for="cl-password">Kata laluan</label>
<input id="cl-password" name="password" type="password" autocomplete="current-password" maxlength="128" required>
<button type="submit">Log masuk</button></form>
{setup_link}
<p><a href="/">Kembali ke CikguLaju</a></p>""")

        @app.get('/pilot/tetapkan')
        def setup_form():
            if remote_preview:
                return Response(status=404)
            return form('Tetapkan kata laluan', """
<p>Masukkan kod persediaan sekali guna yang telah diberikan kepada anda.</p>
<form method="post" action="/pilot/tetapkan">
<input type="hidden" name="preview" value="1">
<label for="cl-code">Kod persediaan</label>
<input id="cl-code" name="code" autocomplete="one-time-code" maxlength="43" required>
<label for="cl-new-password">Kata laluan baharu</label>
<input id="cl-new-password" name="password" type="password" autocomplete="new-password" minlength="12" maxlength="128" required>
<button type="submit">Tetapkan kata laluan</button></form>
<p><a href="/log-masuk-semula">Kembali ke log masuk</a></p>""")

        @app.get('/pilot/ruang-ujian')
        def landing():
            key=session_key()
            if not key or call('authorize',session=key,scope='app-login') is not True:
                return redirect('/log-masuk-semula',303)
            return form('Anda sudah log masuk', '<p>Ruang ujian pada laman yang sama. Tiada fail atau akaun sebenar digunakan.</p>')

    return app
