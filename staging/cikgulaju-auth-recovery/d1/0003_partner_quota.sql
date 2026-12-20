-- Isolated pilot database only. Do not apply to legacy or production tables.
-- This cohort opens only after a trusted operator reconciles this member's
-- prior usage and disables the previous quota writer for the cohort.
CREATE TABLE pilot_partner_quota_opening (
  subject TEXT PRIMARY KEY REFERENCES pilot_account(subject),
  cutover_day TEXT NOT NULL,
  used_before_cutover INTEGER NOT NULL CHECK(used_before_cutover BETWEEN 0 AND 5),
  ready INTEGER NOT NULL DEFAULT 0 CHECK(ready IN (0,1))
);
CREATE TABLE pilot_partner_quota_debit (
  subject TEXT NOT NULL REFERENCES pilot_account(subject),
  kl_day TEXT NOT NULL,
  request_key TEXT NOT NULL,
  archive TEXT NOT NULL,
  PRIMARY KEY(subject,kl_day,request_key)
);
