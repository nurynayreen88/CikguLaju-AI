-- Isolated teacher-owned workspace. No existing tables, payments, quotas or records modified.
create table public.web_teacher_workspace_records (
 id uuid primary key,
 teacher_id bigint not null check (teacher_id > 0),
 version uuid not null,
 kind text not null check (kind in ('relief','intervention','report','minutes','proposal','calendar','panel','cocurricular','certificate')),
 title text not null check (length(title) between 1 and 200),
 event_date date not null,
 status text not null check (status in ('draft','pending','done')),
 details jsonb not null check (jsonb_typeof(details)='array' and jsonb_array_length(details) between 3 and 7),
 created_at timestamptz not null default now()
);
create index web_teacher_workspace_owner_date_idx on public.web_teacher_workspace_records(teacher_id,event_date desc,id);
alter table public.web_teacher_workspace_records enable row level security;
revoke all on public.web_teacher_workspace_records from public, anon, authenticated, service_role;
grant select, insert, update on public.web_teacher_workspace_records to service_role;
