create table if not exists public.rpt_math_dpk_layout_20261210 (
 school_year smallint not null check (school_year in (2,3)),
 format text not null check (format in ('pdf','docx')),
 ordinal smallint not null check (ordinal between 0 and 19),
 content bytea not null check (octet_length(content) between 1 and 65536),
 primary key(school_year,format,ordinal)
);
alter table public.rpt_math_dpk_layout_20261210 enable row level security;
revoke all on table public.rpt_math_dpk_layout_20261210 from public, anon, authenticated, service_role;
grant select on table public.rpt_math_dpk_layout_20261210 to service_role;
