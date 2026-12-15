begin;
alter table public.transisi_guest_release add column promo_starts_at timestamptz,
 add column promo_ends_at timestamptz,
 add constraint transisi_guest_promo_window_exact check (
 (promo_starts_at is null and promo_ends_at is null) or
 (promo_starts_at is not null and promo_ends_at is not null and promo_ends_at = promo_starts_at + interval '48 hours'));
alter table public.transisi_guest_orders drop constraint transisi_guest_orders_amount_sen_check,
 add constraint transisi_guest_orders_amount_sen_check check(amount_sen in (800,1000));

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
 select case when promo_starts_at<=tick and tick<promo_ends_at then 800 else 1000 end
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

-- Existing order price cannot be edited during review or after the window ends.
create function public.freeze_transisi_guest_price() returns trigger language plpgsql security invoker set search_path='' as $$
begin
 if new.amount_sen is distinct from old.amount_sen then
   raise check_violation using message='Transisi order price cannot be changed';
 end if;
 return new;
end $$;
revoke all on function public.freeze_transisi_guest_price() from public,anon,authenticated;
grant execute on function public.freeze_transisi_guest_price() to service_role;
create trigger transisi_guest_price_immutable before update of amount_sen on public.transisi_guest_orders
 for each row execute function public.freeze_transisi_guest_price();
commit;
