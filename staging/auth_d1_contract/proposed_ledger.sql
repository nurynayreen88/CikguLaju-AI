-- STAGING PROPOSAL ONLY. NO PRODUCTION MIGRATION.
-- Existing production tables and gates are untouched.
-- auth_context_authority_v1 is intentionally NOT created here; it must be
-- mapped against actual reviewed broker SQL and schema first.
CREATE TABLE auth_zip_cutover_day_v1 (
  subject TEXT NOT NULL CHECK(length(subject) BETWEEN 1 AND 19
    AND subject NOT GLOB '*[^0-9]*' AND substr(subject,1,1)<>'0'),
  myt_day TEXT NOT NULL CHECK(length(myt_day)=10),
  source_used INTEGER NOT NULL CHECK(typeof(source_used)='integer' AND source_used BETWEEN 0 AND 5),
  source_verified INTEGER NOT NULL CHECK(source_verified IN (0,1)),
  source_checked_at INTEGER NOT NULL CHECK(typeof(source_checked_at)='integer' AND source_checked_at>0),
  source_snapshot_sha256 TEXT NOT NULL CHECK(length(source_snapshot_sha256)=64 AND source_snapshot_sha256 NOT GLOB '*[^a-f0-9]*'),
  legacy_blocked INTEGER NOT NULL CHECK(legacy_blocked IN (0,1)),
  legacy_blocked_at INTEGER NOT NULL CHECK(typeof(legacy_blocked_at)='integer' AND legacy_blocked_at>0),
  cutover_active INTEGER NOT NULL CHECK(cutover_active IN (0,1)),
  PRIMARY KEY(subject,myt_day)
);
CREATE TABLE auth_zip_reservation_v1 (
  subject TEXT NOT NULL CHECK(length(subject) BETWEEN 1 AND 19
    AND subject NOT GLOB '*[^0-9]*' AND substr(subject,1,1)<>'0'),
  request_id TEXT NOT NULL CHECK(length(request_id)=64 AND request_id NOT GLOB '*[^a-f0-9]*'),
  myt_day TEXT NOT NULL CHECK(length(myt_day)=10),
  session_digest TEXT NOT NULL CHECK(length(session_digest)=64 AND session_digest NOT GLOB '*[^a-f0-9]*'),
  session_generation INTEGER NOT NULL CHECK(typeof(session_generation)='integer' AND session_generation>=0),
  archive_key TEXT NOT NULL CHECK(length(archive_key) BETWEEN 1 AND 120),
  archive_sha256 TEXT NOT NULL CHECK(length(archive_sha256)=64 AND archive_sha256 NOT GLOB '*[^a-f0-9]*'),
  created_at INTEGER NOT NULL CHECK(typeof(created_at)='integer' AND created_at>0),
  delivery_claimed_at INTEGER CHECK(delivery_claimed_at IS NULL OR
    (typeof(delivery_claimed_at)='integer' AND delivery_claimed_at>=created_at)),
  PRIMARY KEY(subject,request_id)
);
CREATE INDEX auth_zip_reservation_subject_day_v1
  ON auth_zip_reservation_v1(subject,myt_day);
