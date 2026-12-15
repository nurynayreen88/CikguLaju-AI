CREATE TABLE public.kp2027_pj_30_private_rpt (
 edition text NOT NULL CHECK (edition = 'pj-sk-2027-02'),
 format text NOT NULL,
 payload_b64 text NOT NULL,
 sha256 text NOT NULL,
 release_state text NOT NULL DEFAULT 'draft' CHECK (release_state IN ('draft','approved')),
 PRIMARY KEY (edition, format),
 CONSTRAINT pj30_rpt_pinned_bytes CHECK (
 CASE WHEN (format,sha256,octet_length(payload_b64)) IN (
 ('docx','eb0f71c9feba37e08fec222ad20c9efe7184f5f7e8a1496bec5547c08a90edd6',105832),
 ('pdf','ad9e4c6c135a31ef86030c400e5c21975948129024f0e8a4cdf51dbeba8f810d',469116)
 ) AND payload_b64 ~ '^[A-Za-z0-9+/]+={0,2}$'
 THEN encode(pg_catalog.sha256(decode(payload_b64,'base64')),'hex')=sha256
 ELSE FALSE END
 )
);
ALTER TABLE public.kp2027_pj_30_private_rpt ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.kp2027_pj_30_private_rpt FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON TABLE public.kp2027_pj_30_private_rpt TO service_role;
COMMENT ON TABLE public.kp2027_pj_30_private_rpt IS 'Private dated PJ SK RPT; separate from historical 2027-01 RPT.';