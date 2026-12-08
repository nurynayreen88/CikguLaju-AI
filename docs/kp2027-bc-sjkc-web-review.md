# KP2027 Bahasa Cina SJKC Tahun 1: private admin review

This is **not a published teacher catalogue or an official annual RPT**.
The read-only admin preview presents 87 core RPH across 21 units, with separate Word and PDF. The 199-session A/B RPT is a planning proposal. Unverified activity book/audio materials are not linked. Existing subjects and quota logic are untouched.

Staging requirements:
- Obtain the known 87-RPH review ZIP from the private project folder; place the original bytes outside any static directory and source control. The code pins its exact length and SHA-256. Do not put files in Git or a public bucket.
- With existing Web authentication and verified admin IDs, set `CIKGULAJU_KP2027_BC_SJKC_REVIEW_ARCHIVE` to its server-local file path and set `CIKGULAJU_KP2027_BC_SJKC_REVIEW_ENABLED=1` **in staging only**. Both remain unset in production.
- Open `/admin/semakan/kp2027/bahasa-cina-sjkc-tahun-1` from the verified admin account. Confirm a normal teacher and anonymous user cannot list or download. Check a unit and downloads in both formats; verify the RPT is explicitly identified as a proposal and that 4.3.1 remains second-half only.
- This draft does not enable teacher access, debit free trial quota, or expose the private archive. Academic review and a separately approved teacher release remain required. Unset the review flag to disable.
