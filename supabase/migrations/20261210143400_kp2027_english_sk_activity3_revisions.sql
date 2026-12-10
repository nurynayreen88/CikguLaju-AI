-- Independent Bright Minds SK Activity 3 overlays. No original table or data changes.
begin;

create table public.kp2027_en_sk_activity3_revisions (
    revision_sha256 text primary key
        check (revision_sha256 ~ '^[0-9a-f]{64}$'),
    approval_status text not null default 'draft'
        check (approval_status in ('draft', 'approved')),
    payload text not null
        check (octet_length(payload) between 2 and 300000),
    check (revision_sha256 = encode(sha256(convert_to(payload, 'UTF8')), 'hex'))
);

alter table public.kp2027_en_sk_activity3_revisions enable row level security;
revoke all on public.kp2027_en_sk_activity3_revisions from public, anon, authenticated, service_role;
grant select on public.kp2027_en_sk_activity3_revisions to service_role;

commit;
