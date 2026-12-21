# D1 account context and ZIP reservation (staging draft only)

**Not deployed.** No Worker routes, Flask code, production database binding, user account, grant, or gate are changed. The owner-only Telegram pilot remains independent. Do not execute either SQL file against production until the owner thread has reviewed the exact mapped broker and the exclusive legacy ZIP cutover. No migration is wired into the build.

## Grounded contract

The existing broker uses an app bearer, a digest of the server-managed random session, an active account with matching generation, session expiry, the requested live scope and live `app-login` grant, and the release predicate. The live `authorize` query uses `auth_session`, `auth_account`, `auth_grant` and `auth_release_gate`. This draft strengthens the release predicate to **owner-only** and validates imported identity provenance independently using the existing one-time import lock and log. The gate's manifest digest and timestamp differ from those of the roster snapshot. The owner thread verified the exact import-log chain: log.roster_digest = snapshot.digest; gate.manifest_digest = log.identity_digest; gate.source_checked_at = log.checked_at; log.checked_at >= snapshot.checked_at; one lock row. Actual import-log counts 28 linked email / 94 Telegram candidates / 4 unlinked confirmed e-mail. The adapter verifies that chain; no direct gate/snapshot equality is assumed.

The proposed read-only adapter views in `candidate_adapter.sql` use column names from the reviewed production inventory: `auth_account`, `auth_account_balance`, `auth_grant`, `auth_identity`, `auth_release_gate`, `auth_session`, `auth_source_roster`, `auth_source_snapshot`, `auth_zip_quota_snapshot`, `auth_identity_import_log`, `auth_import_lock`, and the aggregate `auth_unlinked_email` inventory. Deletion of a session by existing signout means that it disappears from the view; no nonexistent session revocation column is referenced. The candidate requires source count/paid count parity; confirmed-email and Telegram-candidate counts and source digest parity with the atomic identity-import log; imported mapping, active session and all existing owner restrictions. Candidate status remains a staging *proposal*: the owner thread verified aggregate provenance/count/digest/time booleans on the real schema; execute this exact view/read-only proof only after parent review before adopting it. Explicit source/grant disagreements deny rights but do not mutate or erase them.

There are 122 existing canonical subjects and 19 previously imported Rakan lifetime grants by the owner's verified aggregate. Only one owner has actual proof, an active account, app-login and a session; the general gate is not open. The test fixture simulates 122/19 using **fictional IDs and data** (including 19-character string subjects); it is not a production export. No real emails, IDs, passwords, proof hashes or keys are committed.

## Server-only API (proposed)

Register functions only behind the existing authenticated app-bearer router; no public route accepts a subject, timestamp, grant, balance, direct URL or archive hash. The renderer's separate CSRF/origin and session cookie controls remain mandatory. Use the original **primary** D1 binding directly, not an unconstrained read-replica session; do not cache account authorization.

- `accountContext({session})`: digest only; return `ok` plus internal typed snapshot or denied/unavailable. The server can map canonical subject internally, preserve Rakan, subscription expiry, and verified trial balance. Browser output must use the explicit `publicContext` allow-list. Unknown data remains null, never invented as 0, paid or unlimited. A Rakan flag is not a ZIP authorization.
- `reserveZip({session,request_id,archive_key})`: requires D1 authority, active owner gate and lifetime Rakan, a trusted immutable manifest resolver for the selected preverified archive, and independently verified same-day legacy quota reconciliation after exclusive old ZIP-path shutdown for that subject. Returns a hold, not a URL/token. The caller creates a high-entropy idempotency key per logical download; retries reuse that key only.
- `claimZip({session,request_id,archive_key})`: immediately prior to delivery, rechecks live authority, scope, same session/generation, day, exact material SHA and remaining verified cutover status; atomically claims that hold once. No actual download implemented. No new private URL can be created for an already-claimed replay. The archive resolver accepts only owner-approved private catalogue pins, never a browser URL/hash. Exact delivery/streaming and the existing direct-download path must be tested independently.

No function falls back to Supabase, signs a stateless legacy ticket, enables a general gate, creates an account, links emails, modifies subscriptions, or reserves trial credits. These additions are an isolated staging contract, not a customer login migration.

## Atomic quota and cutover

`proposed_ledger.sql` adds two **new** tables only, not a modification of existing import snapshots. The imported per-subject/day quota snapshot and roster counts are immutable usage floors. A proposed separately audited `auth_zip_cutover_day_v1` row records fresh verified legacy usage **after** the old ZIP reservation path is blocked for that exact subject. Absence/stale day/source, no exclusive cutoff, lower than imported floor, unverified source or invalid ledger means no ZIP. A zero import snapshot does not prove today's zero usage. If exclusive legacy cutoff or authoritative usage cannot be proven, do not create this cutover row; account context can be tested but ZIP must remain unavailable.

In the conditional INSERT, the session/gate/app-login/lifetime Rakan and daily baseline guards plus usage count are checked **in the same write**. The primary-key idempotency constraint spans days; quota is shared across multiple sessions of the same subject. D1 batch runs the result lookup in the same transaction; a separate conditional UPDATE claims delivery once and re-verifies access. The MYT day uses server UTC+08:00. At midnight a fresh auditable baseline is mandatory; no auto-reset or unseen quota. Unknown/stale conditions fail closed. There is no automatic release/deletion of a reservation on error (to avoid a double-delivery race); held-but-not-delivered support policy must be separately designed before customer cutover.

Cloudflare official D1 implementation references:
- [Conditional atomic updates](https://developers.cloudflare.com/d1/best-practices/query-d1/#conditional-atomic-updates-update--where--returning), conditional guard and write together rather than read then blind write.
- [D1 batch](https://developers.cloudflare.com/d1/worker-api/d1-database/#batch), atomic ordered statements.
- [Global read replication](https://developers.cloudflare.com/d1/best-practices/read-replication/), use primary binding for revocation freshness; only the Sessions API opts into replica routing.

## Validation (synthetic only)

Node 24 built-in SQLite fixture adapter; tests use local `BEGIN IMMEDIATE` solely to simulate D1 batch. No production SQL, no network or secrets:

    node --test staging/auth_d1_contract/*.test.mjs

The tests cover 122/19 provenance and count preservation, canonical identity with owner-only gate, wrong/pending/revoked/expired/generation-mismatched/ambiguous sessions, unknown grants/balances/quota, immutable imported floor, six concurrent reservation calls across two sessions (exactly five holds), one-time delivery claim, request replay/material/session mismatch, revocation after reserve and MYT date rollover requiring fresh baseline. No raw subject exposed through browser-safe projection. The actual D1 binding/Worker must still be reviewed and tested with synthetic requests after explicit approval.

## Required next decisions before deployment

1. Inspect the exact active Worker and confirm adapter view predicates against actual schema/import-log counts/provenance, compare exact aggregate count 122/19, and review SQL query performance. Keep real gate owner-only. Review proposed views/ledger separately before any migration.
2. Add an app-bearer-only owner-context route in the existing Worker, default disabled, and main-web resolver using the separate revocable D1 session. Real owner-only read-only account context first; never issue the old signed cookie.
3. Prove the old ZIP path is blocked for the exact participating subject *before* fresh usage reconciliation. If impossible while old service is unavailable, preserve the quota history and leave new ZIP path closed. Do not permanently alter rights/old records.
4. Test real owner explicitly approved private archive reader, exact file hash and one-time claim in the existing main page, then independently audit old/new rights and quotas. No legacy/global cutover.
5. Separate member proof/gate/cohort and email recovery review, then small allowlisted opt-in cohort preserving original rights; no customer grants implied by owner test.
