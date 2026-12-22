-- Apply only to the authorized admin environment. No sale tables are modified.
CREATE TABLE IF NOT EXISTS cl_admin_push_device_v1 (
 endpoint TEXT PRIMARY KEY,
 subscription TEXT NOT NULL,
 added_at INTEGER NOT NULL,
 pilot_at INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS cl_admin_push_queue_v1 (
 id TEXT PRIMARY KEY,
 endpoint TEXT NOT NULL,
 product TEXT NOT NULL CHECK(product IN ('transisi','bright','pilot')),
 created_at INTEGER NOT NULL,
 next_at INTEGER NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0,
 lease TEXT
);
CREATE INDEX IF NOT EXISTS cl_admin_push_due_v1 ON cl_admin_push_queue_v1(next_at,created_at);
