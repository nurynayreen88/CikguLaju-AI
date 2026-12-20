# CikguLaju: private Drive file delivery, same website

Draft only. This module is not mounted; do not merge to enable anything automatically.
No asset IDs, credentials, payments, personal details or files are committed.
Service identity must have read-only OAuth and ACL access only to approved delivery objects,
not to the owner's backup root or to unapproved teaching materials.

## Route families and scope

* Existing individual RPH Word/PDF: install adapter beneath the accepted lesson, format,
  access and trial/idempotency gates; serve the prebuilt exact edition. For a plain download,
  do not invoke the document generator. Treat optional personalization or combined forms as
  separate build workflows, not an invisible cost on every plain download.
* RPT and linked teaching files: map the exact curriculum, subject, year, edition/format
  and resource. Reuse each RPT entitlement, including existing Word/PDF and dated edition
  selection. Use a prebuilt PDF/DOCX, not a native Docs export at request time. Audio must use
  the existing access rules and be migrated only after rights and source-format checks.
* Paid Set ZIP: POST /api/web/rph/zip-sale/<order>/download, preserve same-origin, buyer match,
  approved order and existing nominal amount checks. Preserve existing layout/SKU selection,
  no implicit conversion to the partner counter. If response contract supplies an attachment
  URL, issue a private, purpose-bound URL on the same website; recheck grant at redemption.
* Rakan Pembangun: GET/POST /api/web/rph/partner-word-zip, preserve existing lifetime access
  and atomic 5/Asia-Kuala_Lumpur day check. Keep existing quota authoritative; don't add a
  parallel counter. Verify same-site path allowlist in partner-word-zip.js. The legacy
  one-archive Bright Minds Drive fallback does not prove other ZIPs work. Existing approved
  private source coverage is 31 archived Rakan sets; the current retail menu has 27 choices.
  This is not a license to expand the retail catalog.
* Transisi guest and member: existing same-site /transisi-tahun-1/beli/muat-turun and
  /transisi-tahun-1/zip/muat-turun, shared file source under approval. Require the exact base
  file and exact supplemental schedule/format inputs, not a similarly named archive.
  Exact private A/B schedule copies are already verified; the checkout base is still missing.
  Keep format compositions below existing authorization; never quietly replace the missing base.
  Old confirmed orders and download links remain unchanged until tested. No synthetic sale.
* Public free-resource pages: separate same-page buttons on the public collection Site.
  Keep authorized free resources and the public audience, without Drive URL, fallback
  to Drive, or a new account requirement. Use a separate read-only collection registry;
  it must not be authorized to load any paid file.
* Account, quota, purchase and receipt stores are separate from content bytes. Do not
  move personal records into shared content folders, bypass log-in, adjust pricing or
  change the admin's approval workflow.

## Enable one exact cohort at a time

1. Build a registry of exact approved SKU / lesson / format / edition plus pinned SHA-256 and
   size. Bind server-owned opaque keys to private Google Drive binary files. Reject ambiguous
   matching, unapproved academic versions or unverified bytes.
2. Provision minimal ACLs for the server identity and fixed Google files.get alt=media endpoint.
   Do not send Google Drive IDs, share URLs, signed upstream URLs or token details to clients.
3. Reuse production access, rate and credit rules. For existing async JSON paths, test issuance
   and redemption separately and debit once with current idempotency semantics, after viable
   delivery; verify expiry, revocation, denial and independent paid/partner behavior.
4. Pilot an exact archived Matematik Tahun 2 unit-layout ZIP, and then a specific matching
   individual Word/PDF when exact pins have been reconciled against the current catalogue.
   The approved UI result must be an attachment directly from the same web page.
5. Stage authorized identity, actual Google read, exact checksum, accepted and denied requests,
   file names, download round-trip, quota and rollback per cohort before routing customers.

Google method: https://developers.google.com/workspace/drive/api/reference/rest/v3/files/get
No production routes changed by this draft.
