begin;
alter table public.transisi_guest_release add column promo_amount_sen integer not null default 500
 check(promo_amount_sen in (500,800));
alter table public.transisi_guest_orders drop constraint transisi_guest_orders_amount_sen_check,
 add constraint transisi_guest_orders_amount_sen_check check(amount_sen in (500,800,1000));
create or replace function public.start_transisi_guest_order(
 p_id uuid,p_ip_key text,p_reference text,p_revision text,p_issued_at bigint
) returns boolean language plpgsql security invoker set search_path='' as $$
declare
 price integer;
 tick timestamptz;
begin
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('transisi-guest-rate-global',0));
 tick := clock_timestamp();
 if abs(p_issued_at-extract(epoch from tick)::bigint)>30 then return false; end if;
 select case when promo_starts_at<=tick and tick<promo_ends_at then promo_amount_sen else 1000 end
 into price from public.transisi_guest_release where slug='guest-link' and state='open'
;
 if not found then return false; end if;
 if (select count(*) from public.transisi_guest_orders
     where ip_key=p_ip_key and created_at>=tick-interval '1 hour') >= 18
 or (select count(*) from public.transisi_guest_orders
     where created_at>=tick-interval '1 day') >= 250 then
   return false;
 end if;
 insert into public.transisi_guest_orders(id,ip_key,reference,revision,issued_at,amount_sen)
 values (p_id,p_ip_key,p_reference,p_revision,p_issued_at,price);
 return true;
end $$;
revoke all on function public.start_transisi_guest_order(uuid,text,text,text,bigint) from public,anon,authenticated;
grant execute on function public.start_transisi_guest_order(uuid,text,text,text,bigint) to service_role;

commit;
