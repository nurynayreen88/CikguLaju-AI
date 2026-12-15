# Transisi Tahun 1: RM10 guest checkout

Draft. Public previews and existing member checkout are independent. No switch, migration, provider credential, or real transaction is included in this change.

## Release requirements

1. Confirm the Render service's real transactional sender and verify its domain. Use only the merchant's dedicated Gmail account. The adapter uses TLS on Gmail SMTP port 465. Enable Google 2-Step Verification and put the generated dedicated app password directly into the private Render environment; never paste it in GitHub or a chat. No additional paid service should be ordered without approval.
2. Confirm trusted proxy/client-IP configuration. The pilot uses Flask's observed remote address, deliberately not a raw user-supplied X-Forwarded-For value. If the proxy address is shared, validate bounded throttling before launch. Do not trust arbitrary client headers.
3. Apply the migration on a staging/test project first. Verify an anonymous and an authenticated non-admin cannot select or write these rows or call the rate-limited order-creation RPC. Confirm storage is private and server-only. Establish retention for declined/unpaid orders and stored receipts before enabling.
4. Use a dedicated 256-bit key for guest capability signatures. Set CIKGULAJU_TRANSISI_GMAIL_APP_PASSWORD, CIKGULAJU_TRANSISI_GMAIL_ADDRESS and CIKGULAJU_TRANSISI_GUEST_SIGNING_KEY in staging only. Enable CIKGULAJU_TRANSISI_GUEST_OPEN there for a synthetic purchase with a known test inbox and mock bank/ZIP. Never pay during QA.
5. Complete real UI integration tests: link from gallery, open verification e-mail, compare reference and QR, upload receipt, unauthorized access denied, confirm via the existing Admin > Bayaran > ZIP Transisi page, one approved email, one tested order-specific download and expiry. Review duplicate transaction safeguards across all present payment products and orphan receipt cleanup before live. SMTP acceptance is not guaranteed delivery. An atomic claim prevents parallel sends; reconcile an ambiguous SMTP failure in Gmail Sent, then use an approved recovery procedure. Never resend blindly. Confirm existing logged-in access and member price/entitlements remain unchanged.
6. Only after the pilot gates pass, enable the existing web service flag. The guest public CTA falls back to existing signed-in checkout when disabled. There are no production changes when this draft is posted.

Local simulated tests: run pytest explicitly on tests/pilot_transisi_guest_20261215.py. It isolates the legacy services and uses no bank, real buyer, mail provider, or real ZIP.


## Render service at the 300-variable limit

In Render Environment > Secret Files, add `cikgulaju-transisi-gmail.conf`. Store `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` only, one key=value per line. Do not add `GUEST_OPEN=1` until the staging and rollout gates are verified; a credentials-only file does not enable the public checkout. The service reads `/etc/secrets/cikgulaju-transisi-gmail.conf` and derives its isolated guest capability key from the existing strong session secret unless a dedicated signing key is configured. Do not rotate the existing session secret as part of this work. Never read or print the application's credentials to check installation. Existing variable configuration remains as a development fallback.
