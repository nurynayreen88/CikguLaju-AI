"""Isolated candidate; never point at production or provision real users here."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import closing

from flask import Flask, Response, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

COOKIE = '__Host-cikgulaju-pilot'
URL = 'https://cikgulaju-web.onrender.com'
DUMMY_PASSWORD_HASH = generate_password_hash(secrets.token_urlsafe(32))
SCHEMA = """
CREATE TABLE IF NOT EXISTS account (
  subject TEXT PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT,
  active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS entitlement (
  subject TEXT NOT NULL REFERENCES account(subject), scope TEXT NOT NULL,
  valid_until INTEGER, revoked INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(subject,scope)
);
CREATE TABLE IF NOT EXISTS invite (
  digest TEXT PRIMARY KEY, subject TEXT NOT NULL REFERENCES account(subject),
  expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS auth_session (
  digest TEXT PRIMARY KEY, subject TEXT NOT NULL REFERENCES account(subject),
  expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS attempt (
  limiter TEXT NOT NULL, window INTEGER NOT NULL, total INTEGER NOT NULL,
  PRIMARY KEY(limiter,window)
);
"""


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def create_pilot(database, clock=time.time):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 4096

    def connect():
        db = sqlite3.connect(database, timeout=3)
        db.execute('PRAGMA foreign_keys=ON')
        return db

    with closing(connect()) as db:
        db.executescript(SCHEMA)

    def limit(db, key, cap):
        now = int(clock()) // 900
        db.execute('DELETE FROM attempt WHERE window < ?', (now-1,))
        db.execute('INSERT INTO attempt VALUES (?,?,1) ON CONFLICT(limiter,window) '
                   'DO UPDATE SET total=total+1', (key,now))
        return db.execute('SELECT total FROM attempt WHERE limiter=? AND window=?',
                          (key,now)).fetchone()[0] <= cap

    @app.after_request
    def private(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.before_request
    def same_origin():
        if request.method == 'POST' and request.headers.get('Origin') != URL:
            return Response(status=403)

    def trusted_provisioning_invite(subject):
        """Non-HTTP entry point. Only a separately authenticated owner may call."""
        raw = secrets.token_urlsafe(32)
        with closing(connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM account WHERE subject=? AND active=1',
                              (subject,)).fetchone():
                raise ValueError('No eligible account')
            db.execute('DELETE FROM invite WHERE subject=?',(subject,))
            db.execute('INSERT INTO invite VALUES (?,?,?)',
                       (digest(raw),subject,int(clock())+900))
        return raw

    @app.post('/pilot/tetapkan')
    def setup():
        invite=request.form.get('code','')
        password=request.form.get('password','')
        if not 12 <= len(password) <= 128 or not 40 <= len(invite) <= 60:
            return Response(status=400)
        with closing(connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if not limit(db,'setup-ip:'+str(request.remote_addr),10):
                return Response(status=429)
            row=db.execute('SELECT a.subject FROM invite i JOIN account a ON a.subject=i.subject '
                           'WHERE i.digest=? AND i.expires>? AND a.active=1',
                           (digest(invite),int(clock()))).fetchone()
            if not row:
                return Response(status=403)
            db.execute('UPDATE account SET password_hash=? WHERE subject=?',
                       (generate_password_hash(password),row[0]))
            db.execute('DELETE FROM invite WHERE subject=?',row)
            db.execute('DELETE FROM auth_session WHERE subject=?',row)
        return Response(status=204)

    @app.post('/pilot/masuk')
    def sign_in():
        email=request.form.get('email','').strip().casefold()
        password=request.form.get('password','')
        if not 3 <= len(email) <= 254 or not 1 <= len(password) <= 128:
            return Response(status=401)
        with closing(connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            ip_ok=limit(db,'login-ip:'+str(request.remote_addr),45)
            email_ok=limit(db,'login-account:'+digest(email),8)
            if not ip_ok or not email_ok:
                return Response(status=429)
            row=db.execute('SELECT subject,password_hash,active FROM account WHERE email=?',
                           (email,)).fetchone()
            match=check_password_hash(row[1] if row and row[1] else DUMMY_PASSWORD_HASH,password)
            if not match or not row or not row[2]:
                return Response(status=401)
            raw=secrets.token_urlsafe(32)
            db.execute('DELETE FROM auth_session WHERE expires<=?', (int(clock()),))
            db.execute('INSERT INTO auth_session VALUES (?,?,?)',
                       (digest(raw),row[0],int(clock())+3600))
        out=Response(status=204)
        out.set_cookie(COOKIE,raw,max_age=3600,secure=True,httponly=True,samesite='Strict',path='/')
        return out

    @app.get('/pilot/akses')
    def scopes():
        session=request.cookies.get(COOKIE,'')
        if not 40<=len(session)<=60:
            return Response(status=401)
        with closing(connect()) as db:
            row=db.execute('SELECT a.subject FROM auth_session s JOIN account a ON a.subject=s.subject '
                           'WHERE s.digest=? AND s.expires>? AND active=1',
                           (digest(session),int(clock()))).fetchone()
            if not row:
                return Response(status=401)
            got=db.execute('SELECT scope FROM entitlement WHERE subject=? AND revoked=0 '
                           'AND (valid_until IS NULL OR valid_until>?) ORDER BY scope',
                           (row[0],int(clock()))).fetchall()
        return jsonify(scopes=[x[0] for x in got])

    return app, trusted_provisioning_invite, connect
