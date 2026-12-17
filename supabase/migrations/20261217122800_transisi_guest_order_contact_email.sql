-- Existing orders may not have a contact address. New receipt submissions require it in the application.
alter table public.transisi_guest_orders
  add column if not exists contact_email text
  check (contact_email is null or char_length(contact_email) between 3 and 254);
