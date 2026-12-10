create or replace function public.cikgulaju_partner_math_t2_current()
returns boolean language sql stable security invoker set search_path='' as $$
with a as (
  select c.catalog, row_number() over () as r
  from public.cikgulaju_universal_material_catalog_v1 c
  where c.id=1 and c.catalog->>'schema'='1' and c.catalog->>'revision'=c.revision::text
), k as (
 select n,f,format('MT2-PDP-%s',lpad(n::text,3,'0')) as lesson,
        format('kssr/sk/2/matematik/MT2-PDP-%s/rph/%s',lpad(n::text,3,'0'),f) as key
 from pg_catalog.generate_series(1,111) n cross join (values ('pdf'),('word')) fmt(f)
), scoped as (
 select k.*, a.catalog->'items'->k.key->'active' as doc, a.catalog->'visibility' as flags
 from a cross join k
), pins as (
 select f, count(*) as n,
   encode(sha256(convert_to(string_agg(lesson||'|'||(doc->>'sha256')||'|'||(doc->>'size'),chr(10) order by lesson),'UTF8')),'hex') as pin,
   bool_and(coalesce(doc->>'path'='materials-universal/v1/'||key||'/'||(doc->>'sha256'),false) and not exists(
     select 1 from jsonb_each(coalesce(flags,'{}'::jsonb)) v
     where v.value='false'::jsonb and (v.key=scoped.key or starts_with(scoped.key,v.key||'/'))
   )) as visible
 from scoped group by f
)
select count(*)=2 and coalesce(bool_and(n=111 and visible and
 case f when 'word' then pin='33947d80d4061f011a9f816074eba67789738b54170e3850634371122aa9811a'
        when 'pdf' then pin='3ccb1041eed6ccd7f409e8ef7bbe607d410087c1f5f7ec4ed8b1f78bc638d497' else false end),false)
from pins;
$$;
revoke all on function public.cikgulaju_partner_math_t2_current() from public,anon,authenticated;
grant execute on function public.cikgulaju_partner_math_t2_current() to service_role;
