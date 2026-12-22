# CikguLaju Admin
Read-only installable mobile hub for Transisi and Bright Minds. Uses the existing checkout Worker, verified origin, admin authentication and D1 read models. Approval, rejection, inline receipts and buyer email remain entirely in the original admin screens. No new admin credentials, database tables, write APIs, payment changes, member-access changes, customer data export, subscriptions, or offline storage. The existing 30-minute private ChatGPT receipt notification remains the alert channel; the app refreshes on return and once per minute while open. It does not send native push.

## Checks
- `node --test admin-app.test.mjs`: fixture coverage with real SQLite, no production data.
- Export the exact currently deployed Worker source via the authorized Cloudflare editor. Integration pinned to checkout source a6ecd3f4, SHA-256 `97ab0e407b269286f5e93e32490ed4f52e12ad0bc105d9a2b536a1cf2a9b7ad6`. If the active source changed, stop, rebase on the new source and rerun checks.
- `python build-worker-candidate.py active-worker.mjs admin-app-worker.mjs` adds one exact router hook and an isolated module; reversing the hook recovers buyer checkout bytes exactly.
- In an isolated preview, check unauthenticated 401, real authorized admin summary/UI on a phone-width browser, both existing protected admin links, no admin write endpoints added, and repeat buyer entry points. No live receipt approval is needed or authorized as a test. Test Android add-to-home-screen independently; do not claim installed or operational before those tests.
