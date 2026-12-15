begin;
create table public.transisi_guest_release (
 slug text primary key check(slug='guest-link'),
 state text not null check(state in ('off','fulfil_only','open'))
);
alter table public.transisi_guest_release enable row level security;
revoke all on public.transisi_guest_release from public,anon,authenticated;
grant select on public.transisi_guest_release to service_role;
insert into public.transisi_guest_release values ('guest-link','off');

create table public.transisi_guest_orders (
 id uuid primary key,
 ip_key text not null check(ip_key ~ '^[0-9a-f]{64}$'),
 reference text not null unique check(reference ~ '^TR-[A-F0-9]{16}$'),
 revision text not null check(revision ~ '^[a-f0-9]{32}$'),
 issued_at bigint not null,
 status text not null default 'open' check(status in ('open','review_pending','approved','rejected')),
 sku text not null default 'transisi-zip-sk-2027' check(sku='transisi-zip-sk-2027'),
 amount_sen integer not null default 1000 check(amount_sen=1000),
 created_at timestamptz not null default now(),
 receipt_path text, receipt_mime text, receipt_sha text unique check(receipt_sha ~ '^[a-f0-9]{64}$'),
 reviewer_id bigint, bank_ref text unique check(bank_ref ~ '^[A-Z0-9]{6,64}$'), reviewed_at timestamptz,
 check ((status='open' and receipt_sha is null and receipt_path is null and receipt_mime is null)
        or (status<>'open' and receipt_sha is not null and receipt_path is not null and
            receipt_mime in ('application/pdf','image/png','image/jpeg','image/webp'))),
 check ((status in ('open','review_pending') and reviewer_id is null and reviewed_at is null and bank_ref is null)
        or (status='approved' and reviewer_id is not null and reviewed_at is not null and bank_ref is not null)
        or (status='rejected' and reviewer_id is not null and reviewed_at is not null and bank_ref is null))
);
alter table public.transisi_guest_orders enable row level security;
revoke all on public.transisi_guest_orders from public,anon,authenticated;
grant select,insert,update on public.transisi_guest_orders to service_role;
create index transisi_guest_orders_queue on public.transisi_guest_orders(status,created_at desc);
create index transisi_guest_orders_ip_window on public.transisi_guest_orders(ip_key,created_at);
create index transisi_guest_orders_day on public.transisi_guest_orders(created_at);

create function public.start_transisi_guest_order(
 p_id uuid,p_ip_key text,p_reference text,p_revision text,p_issued_at bigint
) returns boolean language plpgsql security invoker set search_path='' as $$
begin
 if not exists(select 1 from public.transisi_guest_release where slug='guest-link' and state='open') then
   return false;
 end if;
 if abs(p_issued_at-extract(epoch from now())::bigint)>30 then return false; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('transisi-guest-rate-global',0));
 if (select count(*) from public.transisi_guest_orders
     where ip_key=p_ip_key and created_at>=now()-interval '1 hour') >= 18
 or (select count(*) from public.transisi_guest_orders
     where created_at>=now()-interval '1 day') >= 250 then
   return false;
 end if;
 insert into public.transisi_guest_orders(id,ip_key,reference,revision,issued_at)
 values (p_id,p_ip_key,p_reference,p_revision,p_issued_at);
 return true;
end $$;
revoke all on function public.start_transisi_guest_order(uuid,text,text,text,bigint) from public,anon,authenticated;
grant execute on function public.start_transisi_guest_order(uuid,text,text,text,bigint) to service_role;

-- Transisi scopes only. Shared claims close the race between legacy and guest reviews.
-- Existing duplicate historical values remain untouched. Claim uniqueness takes priority.
create table public.transisi_payment_claims (
 kind text not null check(kind in ('receipt','bank')),
 claim_value text not null,
 origin text not null check(origin in ('transisi_zip_orders','transisi_guest_orders')),
 order_id uuid not null,
 primary key (kind,claim_value)
);
alter table public.transisi_payment_claims enable row level security;
revoke all on public.transisi_payment_claims from public,anon,authenticated;
grant select,insert,update on public.transisi_payment_claims to service_role;
lock table public.transisi_zip_orders in share row exclusive mode;
insert into public.transisi_payment_claims(kind,claim_value,origin,order_id)
 select 'receipt',receipt_sha,'transisi_zip_orders',id from public.transisi_zip_orders where receipt_sha is not null
 on conflict do nothing;
insert into public.transisi_payment_claims(kind,claim_value,origin,order_id)
 select 'bank',bank_ref,'transisi_zip_orders',id from public.transisi_zip_orders where bank_ref is not null and status='approved'
 on conflict do nothing;
create function public.transisi_claim_transaction() returns trigger language plpgsql security invoker set search_path='' as $$
begin
 if new.receipt_sha is not null and (tg_op='INSERT' or old.receipt_sha is distinct from new.receipt_sha) then
   insert into public.transisi_payment_claims(kind,claim_value,origin,order_id)
   values('receipt',new.receipt_sha,tg_table_name,new.id)
   on conflict(kind,claim_value) do update set order_id=excluded.order_id
   where transisi_payment_claims.origin=excluded.origin and transisi_payment_claims.order_id=excluded.order_id;
   if not found then raise unique_violation using message='Transisi receipt already claimed'; end if;
 end if;
 if new.bank_ref is not null and new.status='approved' and
     (tg_op='INSERT' or old.bank_ref is distinct from new.bank_ref or old.status is distinct from new.status) then
   insert into public.transisi_payment_claims(kind,claim_value,origin,order_id)
   values('bank',new.bank_ref,tg_table_name,new.id)
   on conflict(kind,claim_value) do update set order_id=excluded.order_id
   where transisi_payment_claims.origin=excluded.origin and transisi_payment_claims.order_id=excluded.order_id;
   if not found then raise unique_violation using message='Transisi transaction already claimed'; end if;
 end if;
 return new;
end $$;
revoke all on function public.transisi_claim_transaction() from public,anon,authenticated;
grant execute on function public.transisi_claim_transaction() to service_role;
create trigger transisi_guest_claim_before before insert or update of receipt_sha,bank_ref,status
 on public.transisi_guest_orders for each row execute function public.transisi_claim_transaction();
-- Legacy always keeps its claims once the migration is deployed; no buyer access or SKU changed.
create trigger transisi_legacy_claim_before before insert or update of receipt_sha,bank_ref,status
 on public.transisi_zip_orders for each row execute function public.transisi_claim_transaction();
commit;
