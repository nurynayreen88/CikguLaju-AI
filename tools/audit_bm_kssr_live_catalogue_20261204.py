"""Read-only BM SK catalogue inventory from the same authoritative API as Web.
No teacher sessions, quota changes, database writes, or release changes.
Reference counts are historical RPT staging totals, not assumed live totals.
Run only within an authorized environment with the existing source credentials.
"""
import json
import os
import re
import time
from collections import Counter
from pathlib import Path
from hashlib import sha1
import unicodedata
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

def reference_identities():
    path=Path(__file__).resolve().parents[1]/"audits/bm_kssr_y2_reference_identities_20261204.json"
    raw=path.read_bytes()
    if sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!="5f762753026f9b12ef8e27f88cabb6fd508f0057":
        raise ValueError("Unverified reference")
    data=json.loads(raw)
    if data["status"]!="DRAFT_REFERENCE_NOT_RELEASE":raise ValueError("Unexpected reference status")
    rows={r["pdp"]:r for r in data["records"]}
    if set(rows)!=set(range(1,165)):raise ValueError("Incomplete reference")
    return rows

def normalized(value):
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",str(value or "")).casefold()))

def labels(item,keys):
    return {normalized(item.get(k)) for k in keys if isinstance(item.get(k),str) and item[k].strip()}

def identity_status(ref,theme,unit,topic,row):
    # Compare only public curriculum metadata, never source tokens or account data.
    title=labels(row,("title","tajuk","topic_title","lesson_title"))
    label=str(row.get("label") or "")
    label=re.sub(r"^PdP\s+0*\d+\s*[:.·–—-]?\s*","",label,flags=re.I)
    if label:title.add(normalized(label))
    topic_titles=labels(topic,("label","title","name","tajuk"))
    # The authoritative API groups lessons under their actual topic label.
    # Lesson label may be a skill or SP label, not a title. Keep both exact
    # title candidates, but retain the independent theme and unit checks.
    title |= topic_titles
    theme_names=labels(theme,("label","name","title","theme","tema"))
    unit_names=labels(unit,("label","name","title","unit"))
    t=normalized(ref["title"]);th=normalized(ref["theme"]);u=normalized(ref["unit"])
    unit_variants={u,normalized("Unit "+str(ref["unit_no"])+" "+ref["unit"]),normalized("U"+str(ref["unit_no"])+" "+ref["unit"])}
    theme_variants={th,normalized("Tema "+str((ref["unit_no"]-1)//3+1)+" "+ref["theme"])}
    # Exact normalized labels; no fuzzy matches or assumptions of equivalence.
    flags={"title":t in title,"theme":bool(theme_variants&theme_names),"unit":bool(unit_variants&unit_names)}
    return "MATCH_METADATA" if all(flags.values()) else "REVIEW_REQUIRED",flags

def inspect_year(source,year,*,max_calls=240,max_seconds=150,pace=0.1,reference=None):
    start=time.monotonic()
    calls=0
    def read(method,*args):
        nonlocal calls
        if calls>=max_calls or time.monotonic()-start>=max_seconds:
            raise RuntimeError("Bounded inventory limit reached")
        calls+=1
        if calls>1 and pace:time.sleep(pace)
        return method(*args)
    themes=read(source.list_bm_themes,year)
    units=topics=0
    seen={}
    numbers=Counter()
    identity_rows=[]
    unnumbered=missing_skill=duplicate_tokens=empty_topics=0
    for theme in themes:
        t=token(theme)
        for unit in read(source.list_bm_units,year,t):
            units+=1
            u=token(unit)
            for topic in read(source.list_bm_topics,year,t,u):
                topics+=1
                p=token(topic)
                rows=read(source.list_bm_pdps,year,t,u,p)
                if not rows:empty_topics+=1
                for row in rows:
                    k=token(row)
                    if k in seen:
                        duplicate_tokens+=1
                        continue
                    seen[k]=(t,u,p)
                    n=number(row)
                    if n is None:unnumbered+=1
                    else:
                        numbers[n]+=1
                        if reference is not None:
                            if n in reference:
                                status,flags=identity_status(reference[n],theme,unit,topic,row)
                                matches=[ref_no for ref_no,ref in reference.items()
                                         if identity_status(ref,theme,unit,topic,row)[0]=="MATCH_METADATA"]
                                identity_rows.append({'pdp':n,'status':status,'fields':flags,
                                                      'candidate_reference_pdps':matches,
                                                      'cross_number_status':("UNIQUE" if len(matches)==1 else
                                                                             "AMBIGUOUS" if matches else "UNRESOLVED")})
                            else:identity_rows.append({'pdp':n,'status':'OUTSIDE_REFERENCE'})
                    if not any(str(row.get(field) or "").strip() for field in ("skill_focus","skill","kemahiran")):
                        missing_skill+=1
    expected=set(range(1,REFERENCE[year]+1))
    return {"year":year,"themes":len(themes),"units":units,"topics":topics,
            "api_calls":calls,"unique_source_tokens":len(seen),"numbered":sum(numbers.values()),
            "unnumbered":unnumbered,"missing_skill_metadata":missing_skill,
            "duplicate_source_tokens":duplicate_tokens,"empty_topics":empty_topics,
            "duplicate_numbers":sorted(n for n,v in numbers.items() if v>1),
            "reference_rpt_count":REFERENCE[year],
            "missing_reference_numbers":sorted(expected-set(numbers)),
            "numbers_outside_reference":sorted(set(numbers)-expected),
            "identity_comparison":identity_rows if reference is not None else None,
            "identity_matches":sum(x["status"]=="MATCH_METADATA" for x in identity_rows) if reference is not None else None,
            "unique_cross_number_candidates":sum(x.get("cross_number_status")=="UNIQUE" for x in identity_rows) if reference is not None else None,
            "ambiguous_cross_number_candidates":sum(x.get("cross_number_status")=="AMBIGUOUS" for x in identity_rows) if reference is not None else None,
            "download_verified":False}

def main():
    source=AuthoritativeHttpCurriculumSource(
        os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL",""),
        os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN",""))
    result=[]
    years=os.environ.get("CIKGULAJU_BM_KSSR_AUDIT_YEAR", "").strip()
    if years not in {str(y) for y in REFERENCE}:
        raise ValueError("Explicit single audit year required")
    for year in (int(years),):
        try:result.append(inspect_year(source,year,reference=reference_identities() if year==2 else None))
        except Exception as exc:
            result.append({"year":year,"failed":True,"error_type":type(exc).__name__})
    print("BM_KSSR_LIVE_CATALOGUE "+json.dumps({"audit":"BM_KSSR_live_catalogue","years":result,
                      "academic_or_download_approval":False},ensure_ascii=False),flush=True)
    return int(any(row.get("failed") for row in result))

def run_if_requested():
    if os.environ.get("CIKGULAJU_BM_KSSR_AUDIT_YEAR","") not in {"2","3","4","5","6"}:
        return
    try:
        main()
    except Exception as exc:
        print("BM_KSSR_LIVE_CATALOGUE_ERROR "+type(exc).__name__,flush=True)

if __name__=="__main__":
    raise SystemExit(main())
