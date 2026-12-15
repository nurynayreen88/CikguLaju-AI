-- Manual rollout only. Keep out of automatic migration directories.
-- Contains no document bytes. Apply to an authorized staging database first.
-- This creates a separate, empty table; it never changes the legacy bank.
BEGIN;
CREATE TABLE public.kp2027_pj_30_private_batches (
  edition text NOT NULL CHECK (edition = 'pj-sk-t1-2027-30m-v1'),
  batch_index integer NOT NULL,
  approval_status text NOT NULL DEFAULT 'draft' CHECK (approval_status IN ('draft','approved')),
  archive_sha256 text NOT NULL,
  archive_bytes integer NOT NULL,
  archive_b64 text NOT NULL,
  PRIMARY KEY (edition, batch_index),
  CONSTRAINT pj30_catalog_pins CHECK ((batch_index, archive_bytes, archive_sha256) IN (
    (1, 686237, '22361751b6f950a4f647f2ae0e3da71b9e221d2afa9a4417b96eefd9c826a061'),
    (2, 685781, '9df229f75ae39af36b2eb71f11427470b56c9bcf408cbf0e904d450a7b198f46'),
    (3, 686017, '6f3e78e790c54c7a11bb6b2c2d11c180d319c3d16dddd0b1caf4eb3a8d16a4b2'),
    (4, 685848, '4df7f84bed38c969937f8af937149d0eb1bee953d914703da70a232a3d9344f6'),
    (5, 686179, '12929dfd1e348a87226e1c4b7f0155cef534f74aa7941531e0cd5b124b5b9ac3'),
    (6, 686165, '3d20ca1ba711cf96a3d1b40b6cbb1832c9a45d9cbe4a3c85fdd7ae34e20975b7'),
    (7, 684572, '8746af3293b9bd56c5ea5d391fc21a7d6caa3dd03f9408f9ff17310efdef5a74'),
    (8, 685537, 'c933f75b2420536e58771f997d3958625dc6f4458d4a4593053539bfc951a4a1'),
    (9, 686202, 'c0d7808d6df6d0597c7e1c6cb9be7e6a57bbe232d1d7064f524d09cdf512ab0a'),
    (10, 687049, '6a25f1b7e9855ffcf3208505a3632aef9f99d7d2a2407e694963626234e597e2'),
    (11, 686916, '9983a38da2aa8f25ae586c559edba97f13944b72b4b93d4851867f01e5b55c36'),
    (12, 687205, '6d369518c3a4ab21a3d2a69102b11b115571e0a8c2d00fd5ecf9fe7e21745194')
  )),
  CONSTRAINT pj30_archived_payload CHECK (
    CASE WHEN octet_length(archive_b64) = 4 * ((archive_bytes + 2) / 3)
      AND archive_b64 ~ '^[A-Za-z0-9+/]+={0,2}$'
    THEN octet_length(decode(archive_b64, 'base64')) = archive_bytes
      AND encode(sha256(decode(archive_b64, 'base64')), 'hex') = archive_sha256
    ELSE FALSE END
  )
);
ALTER TABLE public.kp2027_pj_30_private_batches ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.kp2027_pj_30_private_batches FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON TABLE public.kp2027_pj_30_private_batches TO service_role;
COMMENT ON TABLE public.kp2027_pj_30_private_batches IS 'Private PJ SK Tahun 1 2027, 30-minute edition. No teacher-facing archive. Backend read only.';
COMMIT;
