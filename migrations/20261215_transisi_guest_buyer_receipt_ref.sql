-- Optional, unverified buyer-submitted receipt/transfer number.
-- It is distinct from bank_ref, which is still entered/verified only by an admin.
-- Column stays in the existing RLS-protected, service-role-only table.
begin;
set local lock_timeout = '3s';
alter table public.transisi_guest_orders
  add column buyer_receipt_ref text,
  add constraint transisi_guest_buyer_receipt_ref_check
  check (buyer_receipt_ref is null or (
    status <> 'open'
    and buyer_receipt_ref = btrim(buyer_receipt_ref)
    and buyer_receipt_ref ~ '^[A-Za-z0-9][A-Za-z0-9 ./_()-]{0,79}$'
  ));
commit;
