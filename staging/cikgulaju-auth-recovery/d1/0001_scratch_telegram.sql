-- This is a NEW scratch database baseline, not an ALTER for a running Worker.
-- Existing draft production-like pilot retains the original schema until a
-- migration has been explicitly prepared and tested. No fake email accounts.
-- New isolated testing database only; do not apply over the existing account snapshot.
CREATE TABLE pilot_account (
 subject TEXT PRIMARY KEY, email_key TEXT UNIQUE,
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

CREATE TABLE pilot_telegram_binding (
  uid TEXT PRIMARY KEY,
  subject TEXT NOT NULL UNIQUE REFERENCES pilot_account(subject)
);
CREATE TABLE pilot_telegram_challenge (
  challenge_digest TEXT PRIMARY KEY,
  browser_digest TEXT NOT NULL,
  expires INTEGER NOT NULL
);
CREATE TABLE pilot_telegram_use (
  challenge_digest TEXT PRIMARY KEY REFERENCES pilot_telegram_challenge(challenge_digest),
  proof_digest TEXT NOT NULL UNIQUE,
  session_digest TEXT NOT NULL UNIQUE,
  subject TEXT NOT NULL REFERENCES pilot_account(subject),
  generation INTEGER NOT NULL,
  session_expires INTEGER NOT NULL
);
CREATE TRIGGER pilot_telegram_open_verified_session
AFTER INSERT ON pilot_telegram_use
FOR EACH ROW BEGIN
  INSERT INTO pilot_session(digest,subject,generation,expires)
  VALUES(NEW.session_digest,NEW.subject,NEW.generation,NEW.session_expires);
END;
