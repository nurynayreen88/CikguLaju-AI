begin;
set local lock_timeout = '2s';
alter table public.transisi_support_threads
 add column reply_email text check (reply_email is null or
  (char_length(reply_email) between 3 and 254 and reply_email ~ '^[^[:space:][:cntrl:]@]+@[^[:space:][:cntrl:]@]+$'));

create function public.reserve_transisi_support_with_email(
 p_thread uuid, p_id uuid, p_author text, p_body text, p_ip text,
 p_mime text, p_sha text, p_revision text, p_issued bigint, p_ref text, p_email text
) returns boolean language plpgsql security invoker set search_path = '' as $$
begin
 if p_author is distinct from 'guest' or p_revision is null or p_email is null then
  return false;
 end if;
 if public.reserve_transisi_support(p_thread,p_id,p_author,p_body,p_ip,p_mime,p_sha,
      p_revision,p_issued,p_ref) is not true then
  return false;
 end if;
 update public.transisi_support_threads set reply_email=p_email where id=p_thread;
 return true;
end $$;
revoke all on function public.reserve_transisi_support_with_email(uuid,uuid,text,text,text,text,text,text,bigint,text,text)
 from public,anon,authenticated;
grant execute on function public.reserve_transisi_support_with_email(uuid,uuid,text,text,text,text,text,text,bigint,text,text)
 to service_role;
commit;
