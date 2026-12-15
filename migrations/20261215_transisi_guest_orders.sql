begin;
create table public.transisi_guest_orders (
 id uuid primary key,
 email text not null check(length(email) between 5 and 254),
 ip_key text not null check(ip_key ~ '^[0-9a-f]{64}$'),
 email_key text not null check(email_key ~ '^[0-9a-f]{64}$'),
 reference text not null unique check(reference ~ '^TR-[A-F0-9]{16}$'),
 revision text not null check(revision ~ '^[a-f0-9]{32}$'),
 issued_at bigint not null,
 status text not null default 'email_pending' check
   (status in ('email_pending','open','review_pending','approved','rejected')),
 sku text not null default 'transisi-zip-sk-2027' check(sku='transisi-zip-sk-2027'),
 amount_sen integer not null default 1000 check(amount_sen=1000),
 created_at timestamptz not null default now(),
 receipt_path text, receipt_mime text, receipt_sha text unique,
 reviewer_id bigint, bank_ref text unique, reviewed_at timestamptz,
 approved_revision text check(approved_revision ~ '^[a-f0-9]{32}$'),
 approved_issued_at bigint, sent_at timestamptz, send_claimed_at timestamptz,
 check(status not in ('review_pending','approved','rejected') or
       (receipt_path is not null and receipt_mime is not null and receipt_sha ~ '^[0-9a-f]{64}$')),
 check(status <> 'approved' or (bank_ref is not null and reviewer_id is not null and
       approved_issued_at is not null and approved_revision is not null and reviewed_at is not null))
);
alter table public.transisi_guest_orders enable row level security;
revoke all on public.transisi_guest_orders from public, anon, authenticated;
grant select,insert,update on public.transisi_guest_orders to service_role;
create index transisi_guest_orders_queue on public.transisi_guest_orders(status,created_at desc);
create index transisi_guest_orders_ip_window on public.transisi_guest_orders(ip_key,created_at);
create index transisi_guest_orders_email_window on public.transisi_guest_orders(email_key,created_at);

create function public.start_transisi_guest_order(
 p_id uuid,p_email text,p_ip_key text,p_email_key text,p_reference text,p_revision text,p_issued_at bigint
) returns boolean language plpgsql security invoker set search_path='' as $$
begin
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('guest-ip:' || p_ip_key, 0));
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('guest-email:' || p_email_key, 0));
 if (select count(*) from public.transisi_guest_orders
     where ip_key=p_ip_key and created_at>=now()-interval '1 hour') >= 12
 or (select count(*) from public.transisi_guest_orders
     where email_key=p_email_key and created_at>=now()-interval '1 hour') >= 3
 or (select count(*) from public.transisi_guest_orders
     where email_key=p_email_key and created_at>=now()-interval '1 day') >= 5 then
   return false;
 end if;
 insert into public.transisi_guest_orders(id,email,ip_key,email_key,reference,revision,issued_at)
 values (p_id,p_email,p_ip_key,p_email_key,p_reference,p_revision,p_issued_at);
 return true;
end $$;
revoke all on function public.start_transisi_guest_order(uuid,text,text,text,text,text,bigint) from public, anon, authenticated;
grant execute on function public.start_transisi_guest_order(uuid,text,text,text,text,text,bigint) to service_role;
commit;
