-- Additive, isolated from bot_payment_requests, Rakan, quotas and existing paid plans.
CREATE TABLE IF NOT EXISTS public.transisi_zip_orders (
  id uuid PRIMARY KEY,
  buyer_id bigint NOT NULL CHECK (buyer_id > 0),
  sku text NOT NULL DEFAULT 'transisi-zip-sk-2027' CHECK (sku = 'transisi-zip-sk-2027'),
  amount_sen integer NOT NULL DEFAULT 1000 CHECK (amount_sen = 1000),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  receipt_path text NOT NULL,
  receipt_mime text NOT NULL CHECK (receipt_mime IN ('application/pdf','image/jpeg','image/png','image/webp')),
  receipt_sha text NOT NULL UNIQUE CHECK (receipt_sha ~ '^[a-f0-9]{64}$'),
  created_at timestamptz NOT NULL DEFAULT now(),
  reviewer_id bigint CHECK (reviewer_id > 0),
  reviewed_at timestamptz,
  bank_ref text CHECK (bank_ref ~ '^[A-Z0-9]{6,64}$'),
  CHECK (receipt_path ~ ('^transisi-zip-receipts/' || buyer_id::text || '/' || id::text || '\.(pdf|jpg|png|webp)$')),
  CHECK ((status='pending' AND reviewer_id IS NULL AND reviewed_at IS NULL AND bank_ref IS NULL) OR
         (status='approved' AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND bank_ref IS NOT NULL) OR
         (status='rejected' AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND bank_ref IS NULL))
);
ALTER TABLE public.transisi_zip_orders ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.transisi_zip_orders FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.transisi_zip_orders TO service_role;
CREATE UNIQUE INDEX IF NOT EXISTS transisi_zip_active_order
  ON public.transisi_zip_orders (sku,buyer_id)
  WHERE status IN ('pending','approved');
CREATE UNIQUE INDEX IF NOT EXISTS transisi_zip_bank_ref_once
  ON public.transisi_zip_orders (bank_ref) WHERE status='approved';
CREATE INDEX IF NOT EXISTS transisi_zip_pending_queue
  ON public.transisi_zip_orders (created_at) WHERE status='pending';
CREATE INDEX IF NOT EXISTS transisi_zip_order_lookup
  ON public.transisi_zip_orders (sku,buyer_id,created_at DESC);
