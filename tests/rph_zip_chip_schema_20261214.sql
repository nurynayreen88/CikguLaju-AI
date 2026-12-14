\set ON_ERROR_STOP on
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN BYPASSRLS;
\ir ../migrations/20261214_rph_zip_chip_orders.sql
DO $$
BEGIN
 IF has_table_privilege('anon','public.rph_zip_chip_orders','SELECT') OR
    has_table_privilege('authenticated','public.rph_zip_chip_orders','UPDATE') OR
    NOT has_table_privilege('service_role','public.rph_zip_chip_orders','UPDATE') OR
    NOT (SELECT relrowsecurity FROM pg_class WHERE oid='public.rph_zip_chip_orders'::regclass) THEN
  RAISE EXCEPTION 'Wrong access';
 END IF;
END $$;
INSERT INTO public.rph_zip_chip_orders(id,buyer_id,set_key,archive_sha,provider_brand_id,is_test)
VALUES ('00000000-0000-4000-8000-000000000001',11,'kssr/4/MATH',repeat('a',64),
        '00000000-0000-4000-8000-000000000021',true);
DO $$
BEGIN
 BEGIN
  INSERT INTO public.rph_zip_chip_orders(id,buyer_id,set_key,archive_sha,provider_brand_id,is_test)
  VALUES ('00000000-0000-4000-8000-000000000002',11,'kssr/4/MATH',repeat('a',64),
          '00000000-0000-4000-8000-000000000021',true);
  RAISE EXCEPTION 'Concurrent duplicate permitted';
 EXCEPTION WHEN unique_violation THEN NULL;
 END;
 BEGIN
  UPDATE public.rph_zip_chip_orders SET status='paid'
  WHERE id='00000000-0000-4000-8000-000000000001';
  RAISE EXCEPTION 'Paid before provider association';
 EXCEPTION WHEN check_violation THEN NULL;
 END;
END $$;
