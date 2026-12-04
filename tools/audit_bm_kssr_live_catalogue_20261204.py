"""Read-only BM SK catalogue inventory from the same authoritative API as Web.
No teacher sessions, quota changes, database writes, or release changes.
Reference counts are historical RPT staging totals, not assumed live totals.
Run only within an authorized environment with the existing source credentials.
"""
import json
import os
import re
from collections import Counter
from web.authoritative_http_source import AuthoritativeHttpCurriculumSource

REFERENCE = {2:164, 3:165, 4:165, 5:166, 6:165}

def number(item):
    for key in ("pdp_no","lesson_no","sequence_no"):
        n=item.get(key)
        if type(n) is int and n>0:
            return n
    m=re.match(r"^PdP\s+0*(\d+)\b",str(item.get("label","")),re.I)
    return int(m.group(1)) if m and int(m.group(1))>0 else None

def token(item):
    value=item.get("value")
    if not isinstance(value,str) or not value.strip():
        raise ValueError("Missing source token")
    return value

def inspect_year(source,year):
    themes=source.list_bm_themes(year)
    units=topics=0
    seen={}
    numbers=Counter()
    unnumbered=missing_skill=duplicate_tokens=empty_topics=0
    for theme in themes:
        t=token(theme)
        for unit in source.list_bm_units(year,t):
            units+=1
            u=token(unit)
            for topic in source.list_bm_topics(year,t,u):
                topics+=1
                p=token(topic)
                rows=source.list_bm_pdps(year,t,u,p)
                if not rows:empty_topics+=1
                for row in rows:
                    k=token(row)
                    if k in seen:
                        duplicate_tokens+=1
                        continue
                    seen[k]=(t,u,p)
                    n=number(row)
                    if n is None:unnumbered+=1
                    else:numbers[n]+=1
                    if not any(str(row.get(field) or "").strip() for field in ("skill_focus","skill","kemahiran")):
                        missing_skill+=1
    expected=set(range(1,REFERENCE[year]+1))
    return {"year":year,"themes":len(themes),"units":units,"topics":topics,
            "unique_source_tokens":len(seen),"numbered":sum(numbers.values()),
            "unnumbered":unnumbered,"missing_skill_metadata":missing_skill,
            "duplicate_source_tokens":duplicate_tokens,"empty_topics":empty_topics,
            "duplicate_numbers":sorted(n for n,v in numbers.items() if v>1),
            "reference_rpt_count":REFERENCE[year],
            "missing_reference_numbers":sorted(expected-set(numbers)),
            "numbers_outside_reference":sorted(set(numbers)-expected),
            "download_verified":False}

def main():
    source=AuthoritativeHttpCurriculumSource(
        os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL",""),
        os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN",""))
    result=[]
    for year in REFERENCE:
        try:result.append(inspect_year(source,year))
        except Exception as exc:
            result.append({"year":year,"failed":True,"error_type":type(exc).__name__})
    print(json.dumps({"audit":"BM_KSSR_live_catalogue","years":result,
                      "academic_or_download_approval":False},ensure_ascii=False))
    return int(any(row.get("failed") for row in result))

if __name__=="__main__":
    raise SystemExit(main())
