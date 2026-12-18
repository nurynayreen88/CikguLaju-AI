\set ON_ERROR_STOP on
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN BYPASSRLS;
\ir ../migrations/20261214_rph_zip_orders.sql
DO $$
BEGIN
 IF has_table_privilege('anon','public.rph_zip_orders','SELECT') OR
    has_table_privilege('authenticated','public.rph_zip_orders','INSERT') OR
    NOT has_table_privilege('service_role','public.rph_zip_orders','UPDATE') OR
    NOT (SELECT relrowsecurity FROM pg_class WHERE oid='public.rph_zip_orders'::regclass) THEN
  RAISE EXCEPTION 'Wrong data scope';
 END IF;
END $$;
INSERT INTO public.rph_zip_orders(id,buyer_id,set_key,archive_sha,order_code)
VALUES ('00000000-0000-4000-8000-000000000001',41,'kssr/4/MATH',repeat('a',64),'RZ000000000001');
DO $$
BEGIN
 BEGIN
  INSERT INTO public.rph_zip_orders(id,buyer_id,set_key,archive_sha,order_code,amount_sen)
  VALUES ('00000000-0000-4000-8000-000000000002',42,'kssr/4/MATH',repeat('a',64),'RZ000000000002',1000);
  RAISE EXCEPTION 'Accepted wrong amount';
 EXCEPTION WHEN check_violation THEN NULL;
 END;
 BEGIN
  INSERT INTO public.rph_zip_orders(id,buyer_id,set_key,archive_sha,order_code)
  VALUES ('00000000-0000-4000-8000-000000000003',41,'kssr/4/MATH',repeat('a',64),'RZ000000000003');
  RAISE EXCEPTION 'Accepted duplicate active order';
 EXCEPTION WHEN unique_violation THEN NULL;
 END;
 BEGIN
  UPDATE public.rph_zip_orders SET status='approved'
  WHERE order_code='RZ000000000001';
  RAISE EXCEPTION 'Accepted approval without proof/reviewer';
 EXCEPTION WHEN check_violation THEN NULL;
 END;
END $$;
BEGIN;
\ir ../migrations/20261218_rph_zip_order_reference_review.sql
COMMIT;
UPDATE public.rph_zip_orders
SET status='pending', receipt_sha=repeat('a',64), receipt_mime='application/pdf',
    receipt_path='rph-zip-receipts/41/00000000-0000-4000-8000-000000000001/'||repeat('a',64)||'.pdf',
    submitted_at=now()
WHERE order_code='RZ000000000001';
DO $$
BEGIN
 BEGIN
  UPDATE public.rph_zip_orders SET status='approved', reviewer_id=9, reviewed_at=now()
  WHERE order_code='RZ000000000001';
  RAISE EXCEPTION 'Accepted review without review method or old bank reference';
 EXCEPTION WHEN check_violation THEN NULL;
 END;
 BEGIN
  UPDATE public.rph_zip_orders SET status='approved', review_method='bank_order_reference'
  WHERE order_code='RZ000000000001';
  RAISE EXCEPTION 'Accepted review without reviewer';
 EXCEPTION WHEN check_violation THEN NULL;
 END;
END $$;
UPDATE public.rph_zip_orders
SET status='approved', reviewer_id=9, reviewed_at=now(), review_method='bank_order_reference'
WHERE order_code='RZ000000000001';
DO $$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM public.rph_zip_orders
   WHERE order_code='RZ000000000001' AND status='approved' AND bank_ref IS NULL
     AND review_method='bank_order_reference' AND reviewer_id=9) THEN
  RAISE EXCEPTION 'One-click approval not recorded correctly';
 END IF;
END $$;
