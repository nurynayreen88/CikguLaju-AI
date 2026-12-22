CREATE TABLE IF NOT EXISTS auth_rakan_telegram_flow_v1 (
 state_digest TEXT PRIMARY KEY CHECK(length(state_digest)=64),
 browser_digest TEXT NOT NULL CHECK(length(browser_digest)=64),
 expires_at INTEGER NOT NULL,
 proof_digest TEXT UNIQUE,
 telegram_claim_digest TEXT UNIQUE,
 identity_digest TEXT,
 subject TEXT,
 generation,
 claimed_at INTEGER,
 used_at INTEGER
);
CREATE INDEX IF NOT EXISTS auth_rakan_telegram_flow_v1_expiry ON auth_rakan_telegram_flow_v1(expires_at);
