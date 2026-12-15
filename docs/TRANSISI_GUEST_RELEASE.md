# Transisi Tahun 1: RM10 guest checkout

Draft. Public previews and existing member checkout are independent. No switch, migration, provider credential, or real transaction is included in this change.

## Release requirements

1. Confirm the Render service's real transactional sender and verify its domain. This adapter uses an HTTPS mail API. Configure a restricted sending key and verified From address in the hosting provider, not in GitHub or a chat. No additional paid service should be ordered without approval.
2. Confirm trusted proxy/client-IP configuration. The pilot uses Flask's observed remote address, deliberately not a raw user-supplied X-Forwarded-For value. If the proxy address is shared, validate bounded throttling before launch. Do not trust arbitrary client headers.
3. Apply the migration on a staging/test project first. Verify an anonymous and an authenticated non-admin cannot select or write these rows or call the rate-limited order-creation RPC. Confirm storage is private and server-only. Establish retention for declined/unpaid orders and stored receipts before enabling.
4. Use a dedicated 256-bit key for guest capability signatures. Set CIKGULAJU_TRANSISI_MAIL_API_KEY, CIKGULAJU_TRANSISI_MAIL_FROM and CIKGULAJU_TRANSISI_GUEST_SIGNING_KEY in staging only. Enable CIKGULAJU_TRANSISI_GUEST_OPEN there for a synthetic purchase with a known test inbox and mock bank/ZIP. Never pay during QA.
5. Complete real UI integration tests: link from gallery, open verification e-mail, compare reference and QR, upload receipt, unauthorized access denied, confirm via the existing Admin > Bayaran > ZIP Transisi page, one approved email, one tested order-specific download and expiry. Review duplicate transaction safeguards across all present payment products and orphan receipt cleanup before live. After a delivery failure the admin can retry inside the provider's 24-hour idempotency window; older deliveries require an explicit admin recovery flow before release. Confirm existing logged-in access and member price/entitlements remain unchanged.
6. Only after the pilot gates pass, enable the existing web service flag. The guest public CTA falls back to existing signed-in checkout when disabled. There are no production changes when this draft is posted.

Local simulated tests: run pytest explicitly on tests/pilot_transisi_guest_20261215.py. It isolates the legacy services and uses no bank, real buyer, mail provider, or real ZIP.
