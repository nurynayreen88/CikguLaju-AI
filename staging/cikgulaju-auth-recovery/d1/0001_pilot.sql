-- New isolated testing database only; do not apply over the existing account snapshot.
CREATE TABLE pilot_account (
 subject TEXT PRIMARY KEY, email_key TEXT NOT NULL UNIQUE,
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN(0,1)),
 password_hash TEXT, generation INTEGER NOT NULL DEFAULT 0,
 invite_digest TEXT UNIQUE, invite_expires INTEGER
);
CREATE TABLE pilot_grant (
 subject TEXT NOT NULL REFERENCES pilot_account(subject), scope TEXT NOT NULL,
 expires INTEGER, revoked_at INTEGER, PRIMARY KEY(subject,scope)
);
CREATE TABLE pilot_session (
 digest TEXT PRIMARY KEY, subject TEXT NOT NULL REFERENCES pilot_account(subject),
 generation INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE INDEX pilot_session_expires ON pilot_session(expires);
