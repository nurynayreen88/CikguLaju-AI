create or replace function public.cikgulaju_partner_math_more_current(p_year integer)
returns boolean language sql stable security invoker set search_path='' as $$
with catalog as (
 select c.catalog from public.cikgulaju_universal_material_catalog_v1 c
 where c.id=1 and p_year between 3 and 6
 and c.catalog->>'schema'='1' and c.catalog->>'revision'=c.revision::text
), expected as (
 select f, n, pin from (values
 (3, 'pdf', 111, '57fa3d0175e294aeedcc9f49dbbc4d765a9ff9e0c3ea612751c67fba790361c9'),
 (3, 'word', 111, '9ac62e0db4fd88fc4893b9856f7154732f389e14fa6e4d6aa3bb010ffd2e2f9a'),
 (4, 'pdf', 117, '852cb02efbae3e19da215a28b468f083bd2f276d5dd6eb69a6991ef5951d18b7'),
 (4, 'word', 117, '7d6b2c315342f6321450b7fd69afcc2f83a43231db1f64e019614da099e7129f'),
 (5, 'pdf', 117, 'a889e97e97a16e4aa10e8dca536b4a177eb9064103740d50f74288c3525e2832'),
 (5, 'word', 117, 'c50a19ff842ca6faeac39b16c98af0a0895c30c1f294575b0073c687233ef08a'),
 (6, 'pdf', 117, 'e3be41364fece599e4a3eae0e568f35a95a6b57c919e712b2a5f486edaa0883a'),
 (6, 'word', 117, '83d11d9f6bc50b4b70b9d199745bb314d12bef21799f27c280e4e7b4fae11f4b')
 ) v(y,f,n,pin) where v.y=p_year
), ids as (
 select e.f, (case p_year when 3 then 'MT3-PDP-' else 'SK27-MATH-Y'||p_year::text||'-L' end)
              ||lpad(s.n::text,3,'0') as lesson
 from expected e cross join lateral generate_series(1,e.n) s(n)
), keys as (
 select i.*,format('kssr/sk/%s/matematik/%s/rph/%s', p_year,i.lesson,i.f) as key from ids i
), scoped as (
 select k.*,c.catalog->'items'->k.key->'active' as doc,c.catalog->'visibility' as flags
 from keys k cross join catalog c
), pins as (
 select f,count(*) n,encode(sha256(convert_to(string_agg(lesson||'|'||(doc->>'sha256')||'|'||(doc->>'size'),chr(10) order by lesson),'UTF8')),'hex') as pin,
 bool_and(coalesce(doc->>'path'='materials-universal/v1/'||key||'/'||(doc->>'sha256'),false) and not exists(
 select 1 from jsonb_each(coalesce(flags,'{}'::jsonb)) v where v.value='false'::jsonb and (v.key=scoped.key or starts_with(scoped.key,v.key||'/'))
 )) as visible from scoped group by f
)
select count(*)=2 and coalesce(bool_and(p.n=e.n and p.pin=e.pin and p.visible),false)
from pins p join expected e using(f)
$$;
revoke all on function public.cikgulaju_partner_math_more_current(integer) from public,anon,authenticated;
grant execute on function public.cikgulaju_partner_math_more_current(integer) to service_role;
