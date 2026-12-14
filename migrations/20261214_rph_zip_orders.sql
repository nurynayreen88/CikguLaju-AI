-- Standalone RM5 per set. No membership, Transisi, or trial writes.
CREATE TABLE IF NOT EXISTS public.rph_zip_orders (
 id uuid PRIMARY KEY,
 buyer_id bigint NOT NULL CHECK (buyer_id > 0),
 set_key text NOT NULL CHECK (set_key ~ '^(kssr|kp2027)/[1-6]/[A-Z0-9_]{2,40}$'),
 archive_sha text NOT NULL CHECK (archive_sha ~ '^[a-f0-9]{64}$'),
 order_code text NOT NULL UNIQUE CHECK (order_code ~ '^RZ[0-9A-F]{12}$'),
 amount_sen integer NOT NULL DEFAULT 500 CHECK (amount_sen = 500),
 status text NOT NULL DEFAULT 'awaiting_receipt' CHECK (status IN ('awaiting_receipt','pending','approved','rejected')),
 receipt_path text,
 receipt_mime text CHECK (receipt_mime IN ('application/pdf','image/jpeg','image/png','image/webp')),
 receipt_sha text UNIQUE CHECK (receipt_sha ~ '^[a-f0-9]{64}$'),
 created_at timestamptz NOT NULL DEFAULT now(),
 submitted_at timestamptz,
 reviewed_at timestamptz,
 reviewer_id bigint CHECK (reviewer_id > 0),
 bank_ref text CHECK (bank_ref ~ '^[A-Z0-9]{6,64}$'),
 CHECK (receipt_path IS NULL OR receipt_path ~ ('^rph-zip-receipts/' || buyer_id::text || '/' || id::text || '/[a-f0-9]{64}\.(pdf|jpg|png|webp)$')),
 CHECK ((status='awaiting_receipt' AND receipt_path IS NULL AND receipt_mime IS NULL AND receipt_sha IS NULL AND submitted_at IS NULL)
     OR (status<>'awaiting_receipt' AND receipt_path IS NOT NULL AND receipt_mime IS NOT NULL AND receipt_sha IS NOT NULL AND submitted_at IS NOT NULL)),
 CHECK ((status IN ('awaiting_receipt','pending') AND reviewer_id IS NULL AND reviewed_at IS NULL AND bank_ref IS NULL)
     OR (status='approved' AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND bank_ref IS NOT NULL)
     OR (status='rejected' AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND bank_ref IS NULL))
);
ALTER TABLE public.rph_zip_orders ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.rph_zip_orders FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.rph_zip_orders TO service_role;
CREATE UNIQUE INDEX IF NOT EXISTS rph_zip_one_active_order
 ON public.rph_zip_orders (set_key,buyer_id) WHERE status IN ('awaiting_receipt','pending','approved');
CREATE UNIQUE INDEX IF NOT EXISTS rph_zip_one_bank_reference
 ON public.rph_zip_orders (bank_ref) WHERE status='approved';
CREATE INDEX IF NOT EXISTS rph_zip_order_lookup ON public.rph_zip_orders (buyer_id,set_key,created_at DESC);
CREATE INDEX IF NOT EXISTS rph_zip_admin_queue ON public.rph_zip_orders (submitted_at) WHERE status='pending';
