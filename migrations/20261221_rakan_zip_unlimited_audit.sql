-- PROPOSAL ONLY. Do not run until approved/reviewed against current production.
-- Record usage without a daily cap for existing authenticated Rakan path.
BEGIN;
ALTER TABLE public.rph_partner_word_zip_usage
  DROP CONSTRAINT rph_partner_word_zip_usage_signed_count_check,
  ALTER COLUMN signed_count TYPE bigint USING signed_count::bigint,
  ADD CONSTRAINT rph_partner_word_zip_usage_signed_count_check CHECK (signed_count >= 1);
-- Same oid/signature; CREATE OR REPLACE preserves existing privileges/ownership.
-- Invoker/security, empty search_path, language and return type preserved.
CREATE OR REPLACE FUNCTION public.cikgulaju_reserve_partner_word_zip(p_uid bigint)
 RETURNS boolean
 LANGUAGE sql
 SECURITY INVOKER
 SET search_path TO ''
AS $function$
  with claimed as (
    insert into public.rph_partner_word_zip_usage as usage (partner_id,day_my,signed_count)
    select p_uid, (now() at time zone 'Asia/Kuala_Lumpur')::date, 1 where p_uid>0
    on conflict(partner_id,day_my) do update
      set signed_count=case when usage.signed_count < 9223372036854775807::bigint
         then usage.signed_count+1 else usage.signed_count end
    returning 1
  ) select exists(select 1 from claimed)
$function$;
COMMIT;
-- RLS=true, FORCE RLS=false, no policies; do not alter.
-- Expected ACL function {postgres=X/postgres,service_role=X/postgres};
-- table {postgres=arwdDxtm/postgres,service_role=arw/postgres}.
-- No new grants, no user/account/other quota changes.
