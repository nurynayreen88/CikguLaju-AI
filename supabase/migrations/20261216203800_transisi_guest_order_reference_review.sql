begin;
set local lock_timeout = '2s';
alter table public.transisi_guest_orders add column review_method text;
alter table public.transisi_guest_orders
  drop constraint transisi_guest_orders_check1,
  add constraint transisi_guest_orders_review_integrity check (
    (status in ('open', 'review_pending')
      and reviewer_id is null and reviewed_at is null and bank_ref is null and review_method is null)
    or (status = 'rejected'
      and reviewer_id is not null and reviewed_at is not null and bank_ref is null and review_method is null)
    or (status = 'approved' and reviewer_id is not null and reviewed_at is not null and
      ((bank_ref is not null and review_method is null)
       or (bank_ref is null and review_method is not distinct from 'bank_order_reference')))
  );
commit;
