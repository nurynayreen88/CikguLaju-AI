-- Isolated purchase ledger; no initial sales switch and no writes to other products.
CREATE TABLE IF NOT EXISTS public.rph_zip_chip_orders (
 id uuid PRIMARY KEY,
 buyer_id bigint NOT NULL CHECK (buyer_id > 0),
 set_key text NOT NULL CHECK (set_key ~ '^(kssr|kp2027)/[1-6]/[A-Z0-9_]{2,40}$'),
 archive_sha text NOT NULL CHECK (archive_sha ~ '^[a-f0-9]{64}$'),
 amount_sen integer NOT NULL DEFAULT 500 CHECK (amount_sen = 500),
 currency text NOT NULL DEFAULT 'MYR' CHECK (currency = 'MYR'),
 status text NOT NULL DEFAULT 'creating' CHECK (status IN ('creating','pending','paid','expired','refunded')),
 provider_purchase_id uuid UNIQUE,
 provider_brand_id uuid NOT NULL,
 is_test boolean NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 paid_at timestamptz,
 CHECK ((status='creating')=(provider_purchase_id IS NULL)),
 CHECK ((status IN ('paid','refunded'))=(paid_at IS NOT NULL))
);
ALTER TABLE public.rph_zip_chip_orders ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.rph_zip_chip_orders FROM PUBLIC,anon,authenticated;
GRANT SELECT,INSERT,UPDATE ON TABLE public.rph_zip_chip_orders TO service_role;
CREATE UNIQUE INDEX IF NOT EXISTS rph_zip_chip_one_active
 ON public.rph_zip_chip_orders(buyer_id,set_key,is_test)
 WHERE status IN ('creating','pending','paid');
CREATE INDEX IF NOT EXISTS rph_zip_chip_buyer_set
 ON public.rph_zip_chip_orders(buyer_id,set_key,is_test,created_at DESC);
