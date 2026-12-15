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
