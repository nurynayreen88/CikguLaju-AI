# RPH Pembelajaran Terbeza: prepared private Drive release path

Status: **OFF by default / no releases included.** Existing RPH Biasa,
RPH Ringkas 5P, legacy storage, billing and old ZIP routes are unchanged.
This branch does not publish any academic draft, file ID, Drive credentials or
customer entitlement. A missing relay key/catalogue or mismatch fails closed.
Do not activate until owner approves the exact reviewed release.

## New source / account workflow

Existing Sediakan RPH steps remain unchanged. After Jana Bahan, only a
server-confirmed exact selection with both Word and PDF READY gets an
additional RPH Pembelajaran Terbeza choice. Existing ordinary downloads get
the label RPH Biasa only in that case. These are the immutable original
reviewed files, not newly personalised documents: class/date entries are
blank and can be filled in Word. There is no fallback to ordinary RPH or
public Google Drive share URLs.

The production route uses the existing authenticated account resolver and
shared RPH free trial via the original debit function only after fully
verified bytes. Existing paid members are not debited. Native owner-only
backup route whitelist is not expanded.

## Private broker activation (only after separate approval)

1. On staging service `cikgulaju-web-v1-api-test` (currently installed
   Google auth and existing Drive read-only service account), verify existing
   `/etc/secrets/cikgulaju-drive-reader.json` identity is allowlisted by
   existing `CIKGULAJU_DRIVE_READER_EMAIL`; no new broad credentials.
2. Add a distinct randomly generated 64-lowercase-hex secret file
   `/etc/secrets/cikgulaju-rph-terbeza-drive-relay.key` to both production and
   staging through the existing secret-file mechanism; never paste into
   source control or reuse Bright/Rakan/backup credentials. This does not
   require new environment variables, plans or public Drive permission.
3. Keep the release manifest in staging
   `/etc/secrets/cikgulaju-rph-terbeza-release.json`. Its shape is:

```json
{"schema":1,"entries":[]}
```

For a separately owner-approved exact lesson insert one entry (never
copy a DRAF/HOLD ledger):
- `selection`: exact browser selector values with
  `curriculum,year,subject,unit,lesson,group,component,theme,topic,variant,school,duration,catalog_mode`.
  Year is a string; group A/B only when shown; context fields are empty
  strings when hidden, no inferred subject/lesson. Do not conflate groups,
  streams, source units, editions, aquatic/duration variants.
- `status`: READY.
- `review`: academic, visual, source, private_storage, owner_approved
  all explicitly true. DRAF, HOLD, unknown and unreviewed rows remain
  invisible.
- `files`: word and pdf, each exact private Drive file ID, 1000–15MiB size,
  SHA256 checksum. Both must be binary uploads (not Google Docs links),
  private with reader-only permissions; verify Drive metadata and ordinary
  source identity outside the catalogue first.
- `release_id`: run
  `web.rph_terbeza_contract.release_id_for(selection, files)`; pins all
  selection and file identity, not a guessed version number.
- Actual Drive metadata must independently match file ID, MIME, size, hash
  and not trashed. The broker rejects redirects, wrong keys/methods, query
  args, range, corrupt bytes and changed file pins.
- No file metadata/ID is returned to the browser (only readiness, formats
  and opaque release ID). No customer information is transmitted to Drive.

Verify anonymous, free-credit, paid fixture and membership behavior on
staging. Run `python -m unittest discover -s tests -p test_rph_terbeza_drive.py`
on production work branch. The fixture mounts both real Flask blueprints
and simulates only HTTPS + Drive reader. Verify one source-approved private
Word/PDF using a specific authorized account after explicit release
authorization; do not publish any of the current academic holds.

Separate staging branch registers only the internal relay. Deploy/merge
relay first, test empty manifest returns no release, then production
client/UI. Production stays unchanged until explicit publication.
Rollback is disable/remove dedicated relay key or revert these branches;
do not alter existing Bright or legacy routes.

## Complete ZIP — separate release gate, no old ZIP replacements

Current ZIP surface is `web/rph_partner_zip.py` (PACKS / pack_ready /
_layout_pack / make_blueprint) and `web_v1_static_preview/partner-word-zip.js`
(the existing same-origin/legacy signed URL whitelist and Rakan gate).
`web_v1_static_preview/index.html` contains the ZIP catalogue and exact
partnerKey maps; Bright has separate fixed relay `web/bright_drive_client.py`.
Do not add DRAF/HOLD to any of these existing PACKS. Do not replace old
ZIPs or change approved buyer/payment/receipt flows.

A new complete bundle should be an additional separate Drive-backed
variant card, never silent replacement: lock the exact expected PdP
inventory (the prior approved RPT/source coverage; not guessed counts),
both approved Biasa and Terbeza member sets, exact format/count, SHA256 of
each member and whole archive, ZIP CRC and safe member paths, no unreviewed
content. Use the same authenticated Rakan gate and existing
`cikgulaju_reserve_partner_word_zip` quota RPC once after verified archive,
as existing pack uses. Large archives need the already-tested private
relay preparation pattern (bounded background fill, hash/size before
ready), not an unbounded raw download. Add a new exact same-origin whitelist
for it; never expose a public Drive URL. Existing per-set RM5 sale stays
unchanged. No complete ZIP has been released by this patch.

## Complete reviewed ZIPs

A separate panel in the existing ZIP view lists only actual reviewed Drive sets for Rakan Pembangun. Legacy ZIP catalogue and sales remain unchanged. New sets require a private staging secret file `cikgulaju-rph-terbeza-zip-release.json` with schema 1, READY, all five normal review booleans plus `complete_coverage: true`, exact selection (curriculum/year/subject), human label, immutable `source_coverage_sha256`, explicit complete approved lesson ID list `coverage`, exact `pairs` (for each ID, `biasa_word` and `terbeza_word`, each with member path `name` and SHA-256), and `archive` (Drive ID, byte size, SHA-256). `release_id` is SHA-256 of canonical entire entry except `release_id`. Only reviewed Word pairs currently supported; no PDF promise. Missing or HOLD manifests expose nothing; duplicate identity and undeclared archive members reject. Archive limit 40 MiB compressed / 160 MiB expanded; four simultaneous released new sets per current catalogue (expand after performance review). Existing private reader must have narrow read permission on each approved ZIP. Exact bytes and nested Word structure verified before the existing Rakan ZIP reservation (same five/day gate as main ZIP view); no added ledger, payment or entitlement change. Do not include any legacy alternate portal archive again. No production deployment with a synthetic manifest or draft bank. 
