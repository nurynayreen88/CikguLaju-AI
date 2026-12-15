begin;
set local lock_timeout = '3s';

create table public.transisi_support_threads (
 id uuid primary key,
 revision text not null check (revision ~ '^[a-f0-9]{32}$'),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 issued_at bigint not null,
 first_sent boolean not null default false,
 created_by_ip text not null check (created_by_ip ~ '^[a-f0-9]{64}$'),
 order_ref text check (order_ref ~ '^TR-[A-F0-9]{16}$'),
 waiting_admin boolean not null default true
);
create table public.transisi_support_messages (
 id uuid primary key,
 thread_id uuid not null references public.transisi_support_threads(id),
 created_at timestamptz not null default now(),
 author text not null check (author in ('guest','admin')),
 body text not null check (char_length(body) between 1 and 2000),
 file_mime text check (file_mime in ('image/jpeg','image/png','image/webp','application/pdf')),
 file_sha text check (file_sha ~ '^[a-f0-9]{64}$'),
 state text not null check (state in ('pending','sent','failed')),
 ip_hash text not null check (ip_hash ~ '^[a-f0-9]{64}$'),
 check ((file_mime is null) = (file_sha is null)),
 check (file_mime is not null or state='sent')
);

alter table public.transisi_support_threads enable row level security;
alter table public.transisi_support_messages enable row level security;
revoke all on public.transisi_support_threads,public.transisi_support_messages from public,anon,authenticated;
grant select,insert,update on public.transisi_support_threads,public.transisi_support_messages to service_role;
create index transisi_support_inbox on public.transisi_support_threads(waiting_admin,updated_at desc);
create index transisi_support_message_thread on public.transisi_support_messages(thread_id,created_at desc);
create index transisi_support_thread_ip on public.transisi_support_threads(created_by_ip,created_at desc);
create index transisi_support_message_window on public.transisi_support_messages(created_at desc);
create index transisi_support_message_ip on public.transisi_support_messages(ip_hash,created_at desc);

-- Rate reservation and record creation are transactional. No file is accessible
-- to either side until the server confirms the private upload.
create function public.reserve_transisi_support(
 p_thread uuid, p_id uuid, p_author text, p_body text, p_ip text,
 p_mime text, p_sha text, p_revision text, p_issued bigint, p_ref text
) returns boolean language plpgsql security invoker set search_path = '' as $$
declare t public.transisi_support_threads%rowtype;
begin
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('transisi-support-write-v1'));
 if p_author not in ('admin','guest') then return false; end if;
 -- Includes failed/pending uploads, so repeated uploads cannot skip budgets.
 if (select count(*) from public.transisi_support_messages where created_at>now()-interval '1 hour' and author=p_author) >=
    (case when p_author='guest' then 180 else 300 end) then return false; end if;
 if p_author='guest' and
    (select count(*) from public.transisi_support_messages where ip_hash=p_ip and created_at>now()-interval '1 hour') >= 16
 then return false; end if;
 if p_author='guest' and p_mime is not null and
    (select count(*) from public.transisi_support_messages where file_mime is not null and created_at>now()-interval '24 hours') >= 100
 then return false; end if;
 if p_revision is not null then
  if p_author <> 'guest' or p_issued is null or abs(p_issued-extract(epoch from now()))>120 or
     (select count(*) from public.transisi_support_threads where created_at>now()-interval '1 hour') >= 55 or
     (select count(*) from public.transisi_support_threads where created_by_ip=p_ip and created_at>now()-interval '1 hour') >= 5
  then return false; end if;
  insert into public.transisi_support_threads(id,revision,issued_at,order_ref,created_by_ip)
  values(p_thread,p_revision,p_issued,p_ref,p_ip);
 else
  select * into t from public.transisi_support_threads where id=p_thread for update;
  if not found or t.created_at<=now()-interval '30 days' then return false; end if;
  if (select count(*) from public.transisi_support_messages where thread_id=p_thread)>=80 or
     (select count(*) from public.transisi_support_messages where thread_id=p_thread and author=p_author and created_at>now()-interval '1 hour')>=10
  then return false; end if;
 end if;
 insert into public.transisi_support_messages(id,thread_id,author,body,ip_hash,file_mime,file_sha,state)
 values(p_id,p_thread,p_author,p_body,p_ip,p_mime,p_sha,case when p_mime is null then 'sent' else 'pending' end);
 if p_mime is null then
  update public.transisi_support_threads set updated_at=now(),first_sent=true,waiting_admin=(p_author='guest') where id=p_thread;
 end if;
 return true;
end $$;

create function public.finish_transisi_support(p_thread uuid,p_id uuid,p_ok boolean)
returns boolean language plpgsql security invoker set search_path = '' as $$
declare who text;
begin
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('transisi-support-write-v1'));
 update public.transisi_support_messages
 set state=case when p_ok then 'sent' else 'failed' end
 where id=p_id and thread_id=p_thread and state='pending' and created_at>now()-interval '15 minutes'
 returning author into who;
 if not found then return false; end if;
 if p_ok then
  update public.transisi_support_threads set updated_at=now(),first_sent=true,waiting_admin=(who='guest') where id=p_thread;
 end if;
 return true;
end $$;

revoke all on function public.reserve_transisi_support(uuid,uuid,text,text,text,text,text,text,bigint,text) from public,anon,authenticated;
revoke all on function public.finish_transisi_support(uuid,uuid,boolean) from public,anon,authenticated;
grant execute on function public.reserve_transisi_support(uuid,uuid,text,text,text,text,text,text,bigint,text) to service_role;
grant execute on function public.finish_transisi_support(uuid,uuid,boolean) to service_role;
commit;
