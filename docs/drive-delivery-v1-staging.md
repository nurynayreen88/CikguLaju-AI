# Private Drive delivery v1 — staging-only, review required

This is a **disabled-by-default staging transport** and an **unwired** future
ticket helper. It does not modify existing Bright Minds, Math backup, buyer,
receipt, subscription, quota, customer-facing download, login or production code.

Seven exact ZIP pins total 49,309,526 bytes, independently verified from the
private Drive copies against the production archive manifest. The associated
individual archive members have separately verified private backups. Real
Drive file IDs, Google identity value, server credential and relay key are never
committed to the repository. The permitted Drive IDs are maintained by the
owner in private configuration; replacing a file ID does not bypass its exact
length or SHA requirement.

## Deferred staging setup

The existing approved staging reader is scoped to the exact seven ZIPs in the
private owner-authorized manifest. A staged credential must remain confined to
the existing staging service. Do not transfer a private key to production.

- Deploy **only after review and explicit approval**, to the existing
  cikgulaju-web-v1-api-test service on the staging branch; do not change production.
- Keep CIKGULAJU_DRIVE_DELIVERY_V1_ENABLED absent or 0 until reviewed.
- Set CIKGULAJU_DRIVE_DELIVERY_V1_FILE_IDS privately to a JSON mapping of exactly
  the seven aliases in drive_delivery_v1_pins.py to the approved Drive file IDs.
  No folder IDs; no paths or arbitrary caller-supplied Google file IDs.
- Configure a new independent CIKGULAJU_DRIVE_DELIVERY_V1_RELAY_KEY via Render
  secret settings (64 lower-case hexadecimal characters). Do not reuse the
  old Bright Minds key or leak credentials into logs/repository.
- Existing CIKGULAJU_DRIVE_READER_EMAIL and verified service-account file stay
  inside the staging runtime; its client email, readonly Drive scope and
  OAuth token endpoint are checked. File identity/config must be verified
  before enabling the feature.
- After approved deploy, call only POST /internal/drive-delivery-v1/<alias>
  from the authorized server with a dedicated Bearer token, empty body and no
  query. Check each seven exact archive size/SHA plus ZIP CRC. Reject unknown
  alias, bad/missing token, arbitrary Drive ID, query/body, wrong service, and
  corrupted/unavailable upstream. Do not log URLs, token, or file contents.
- New broker stream uses bounded temporary storage; no all-archive preload.
  The existing Bright Minds and Math routes are untouched.
- The ticket helper is not installed. Its tests use simulated entitlement and
  quota callbacks. Do not equate passing synthetic tests with live payment or
  real teacher login.

## Future production integration boundary

A separate reviewed change would adapt the existing authorized
`/api/web/rph/partner-word-zip` issuance route to read the seven corresponding
production pack pins with the private relay, and preserve its active Rakan
Pembangun check and atomic five-per-day RPC reservation. Reserve exactly once
per issued user ticket and only when exact file readiness has been confirmed.
On direct attachment, re-check session and real entitlement; do not increment
twice. An invalid/revoked/foreign session must not download.

The RM5 paid route `/api/web/rph/zip-sale/<order>/download` continues to require
existing authenticated buyer ownership, approved status, correct amount and SKU.
The ABI for the future helper must bind the requested exact alias and paid
order reference to the session and recheck the approved order at retrieval.
Only already entitled buyers may get a ticket. Retired publication SKUs stay
retired; never revive new sales. Keep untouched fallback sources and other
package routes (including preexisting Bright Minds and Math canary).
Link expiration refers only to short-lived attachment tickets; the eligible
order remains durable and can issue fresh tickets.

No raw Drive links or file IDs in any UI response. No public sharing and no
user-account, order, receipt or quota data migrations in this PR. Do not
change checkout semantics or remove files from Supabase until real-user
staging and production smoke checks, rollback, and separate approval.
