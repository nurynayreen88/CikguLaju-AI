-- One-click manual verification, scoped to Set ZIP RPH (RM5).
-- No changes to historical rows or table privileges.
SET LOCAL lock_timeout = '3s';
ALTER TABLE public.rph_zip_orders
  ADD COLUMN review_method text,
  ADD CONSTRAINT rph_zip_orders_review_state_check CHECK (
    (status IN ('awaiting_receipt','pending') AND reviewer_id IS NULL
       AND reviewed_at IS NULL AND bank_ref IS NULL AND review_method IS NULL)
    OR (status='rejected' AND reviewer_id IS NOT NULL
       AND reviewed_at IS NOT NULL AND bank_ref IS NULL AND review_method IS NULL)
    OR (status='approved' AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND
        ((bank_ref IS NOT NULL AND review_method IS NULL)
         OR (bank_ref IS NULL AND review_method IS NOT DISTINCT FROM 'bank_order_reference')))
  ) NOT VALID,
  DROP CONSTRAINT rph_zip_orders_check2;
ALTER TABLE public.rph_zip_orders VALIDATE CONSTRAINT rph_zip_orders_review_state_check;
NOTIFY pgrst, 'reload schema';
