"""Isolated Y5/Y6 5P bank for private QA only. No published route."""
import base64, hashlib, json, re, zlib
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
AUDIT="audits/math_sk_y5_y6_5p_"
PACK="audits/math_y56_pinned_source/"
END="_20261130.json"
NAMES=("first10",*(f"batch{i:02}" for i in range(2,9)),"objectives","source_register")
HASHES=dict(zip(NAMES,("d97061c378d588791da9021c675e6c777d1c80c8","ec54b82f6150d772623324bab27ba92186b24b70","dbdd4b91118286ac356e183b18474952c2480453","bc55bf5df1d6f500bf45d7cf93d0a87de9b97613","5ee48b2b1adcf4a402023075f9c744ad27450ebb","b02e919a4c2a932d883bef6041d159b8c0eb99c3","cc2f6fbf5b87d7196afa9c9c9e49c50c0d3c0e2f","7ec8f3680c35604d2b8ef279a591fa930a93f7a6","ad9d0b526372d6440bf55490cd7fcedc45c5e776","fd141d9b7a16de33fd91cedad00f96f21edcfc31"),strict=True))
PACK_HASHES={"manifest.json":"3b635782267a41c32ff0cac12d278c052b594dd4","Tahun_5.json.zlib.b64.txt":"7bc0065a9ee1ad445512c525ab4924f40662e9b4","Tahun_6.json.zlib.b64.txt":"daf67c4a071220051f7a050084ef1780f5ac41e2"}
FIELD=re.compile(r"^\*\*(.+?):\*\* (.+)$",re.M)
CODE=re.compile(r"\b\d+\.\d+\.\d+(?=\s+—)")
IDS=frozenset(f"SK27-MATH-Y{y}-L{n:03d}" for y in (5,6) for n in range(1,118))
KEYS=("engagement","exploration","explanation","elaboration","evaluation")
def require(ok,message):
    if not ok: raise ValueError(message)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def checked(path,digest):
    raw=(ROOT/path).read_bytes()
    actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(actual==digest,f"Candidate source changed: {path}: expected {digest}, got {actual}")
    return raw
def read(name): return json.loads(checked(AUDIT+name+END,HASHES[name]))
def pack(name): return checked(PACK+name,PACK_HASHES[name])
@lru_cache(maxsize=2)
def originals(year):
    require(type(year) is int and year in (5,6),"Wrong year")
    m=json.loads(pack("manifest.json"))
    spec=m["year_packs"][str(year)]
    raw=pack(spec["filename"])
    require(sha(raw)==spec["b64_text_sha256"],"Base64 hash mismatch")
    compressed=base64.b64decode(b"".join(raw.splitlines()),validate=True)
    require(sha(compressed)==spec["compressed_sha256"],"Compressed hash mismatch")
    data=zlib.decompress(compressed)
    require(len(data)==spec["raw_bytes"] and sha(data)==spec["raw_sha256"],"Original source hash mismatch")
    j=json.loads(data)
    require(j["year"]==year and len(j["lessons"])==117,"Original inventory mismatch")
    result=[]
    for n,item in enumerate(j["lessons"],1):
        md=item["markdown"]
        require(item["lesson"]==n and sha(md.encode())==item["sha256"],"Markdown identity mismatch")
        result.append(md)
    return tuple(result)
@lru_cache(maxsize=1)
def inventory():
    records=[r for name in NAMES[:8] for r in read(name)["records"]]
    o=read("objectives")["records"]
    register=read("source_register")
    expected={(g["year"],r["lesson"]):(g["minutes"],r) for g in register["source_sets"] for r in g["rows"]}
    rows={r["lesson_id"]:r for r in records}
    overlay={r["lesson_id"]:r for r in o}
    require(len(records)==len(o)==len(expected)==234 and set(rows)==set(overlay)==IDS,"Candidate inventory mismatch")
    return rows,overlay,expected

@lru_cache(maxsize=1)
def evidence_overlay():
    data=json.loads(checked("audits/math_sk_y5_y6_5p_pbd_evidence_overlay_20261130.json","35227c028ca49639f247e4e7e3bd9081120d365d"))
    rows=data["records"]
    expected={"SK27-MATH-Y5-L032","SK27-MATH-Y5-L049","SK27-MATH-Y5-L113","SK27-MATH-Y5-L114","SK27-MATH-Y6-L032","SK27-MATH-Y6-L053"}
    require(data["status"]=="QA_HOLD" and len(rows)==6 and {r["lesson_id"] for r in rows}==expected,"Evidence overlay inventory mismatch")
    require(all(r["ready"] is False and r["status"] in ("CLARIFIED","TEXTBOOK_TRANSCRIPTION_VERIFIED") for r in rows),"Invalid evidence review status")
    return {r["lesson_id"]:r for r in rows}

def candidate(lesson):
    require(isinstance(lesson,str) and lesson in IDS,"Unknown candidate")
    rows,overlay,expected=inventory()
    r=rows[lesson]
    o=overlay[lesson]
    y,n=r["year"],r["lesson"]
    minutes,src=expected[y,n]
    require(lesson==f"SK27-MATH-Y{y}-L{n:03d}" and o["year"]==y and o["lesson"]==n,"Identity mismatch")
    require(r["ready"] is False and o["ready"] is False,"Unexpected approval")
    require(minutes==r["duration_minutes"]==o["duration_minutes"] and sum(r["phase_minutes"])+r["closure_minutes"]==minutes,"Duration mismatch")
    require(r["source_row"]==src["source_row"] and r["phases"]["evaluation"]==src["pbd_task"] and r["teacher_answer"]==src["pbd_evidence"],"PBD mismatch")
    fields=dict(FIELD.findall(originals(y)[n-1]))
    sk,sp=fields["SK"],fields["SP"]
    codes=CODE.findall(sp)
    require(bool(codes) and bool(sk.strip()),"Missing standards")
    if minutes==30: require(codes==r["sp_code"].split(", "),"SP mismatch")
    phases={k:f"({t} minit) "+r["phases"][k] for k,t in zip(KEYS,r["phase_minutes"],strict=True)}
    source={"subject":"Matematik","year":y,"lesson_id":lesson,"curriculum":"KSSR SK","topic":r["title"],"sk":sk,"sp":sp,"objective":o["objective"],"criteria":o["success_criteria"],"closure":f"({r['closure_minutes']} minit) "+r["closure"],"aids_pak21_emk":r["materials"]+" / "+r["pak21"]+" / "+r["emk"],"remedial_enrichment":"Pemulihan: "+r["remedial"]+" Pengayaan: "+r["enrichment"],"reflection":"","reference":f"Rujukan: DSKP Matematik Tahun {y}; Buku Teks hlm. {r['pages']}. DRAF QA DALAMAN — BELUM TERBIT."}
    c={k:source[k] for k in ("subject","year","lesson_id","curriculum")}
    c.update(source_sha256=sha(json.dumps(source,ensure_ascii=False,sort_keys=True).encode()),phases=phases)
    evidence=r["teacher_answer"]
    review=evidence_overlay().get(lesson)
    if review:
        require(review["original_task"]==r["pbd_task"] and review["original_evidence"]==evidence,"Evidence overlay source mismatch")
        evidence=review["reviewed_evidence"]
    return source,c,{"teacher_evidence":evidence,"lesson_id":lesson,"year":y,"curriculum":"KSSR SK","title":r["title"],"sp_codes":codes,"duration_minutes":minutes,"ready":False}

@lru_cache(maxsize=1)
def pedagogy_overlay():
    data=json.loads(checked(AUDIT+"pedagogy_overlay"+END,"1952b25db1f0393bd8e7233627aba47d2f7ab776"))
    require(data["status"]=="QA_HOLD" and len(data["records"])==36,"Wrong pedagogy overlay")
    result={}
    for r in data["records"]:
        require(r["lesson_id"] in IDS and r["phase"] in KEYS[:4] and r["ready"] is False,"Unexpected phase revision")
        key=(r["lesson_id"],r["phase"])
        require(key not in result and r["revised"].strip() and r["revised"]!=r["original"],"Invalid phase revision")
        result[key]=r
    require(len({k[0] for k in result})==21,"Wrong revised inventory")
    return result

@lru_cache(maxsize=1)
def measurable_objectives():
    data=json.loads(checked(AUDIT+"measurable_objectives"+END,"d926509c4efb45c12a20e779c27d1963e5f9c40f"))
    rows=data["records"]
    require(data["status"]=="QA_HOLD" and len(rows)==234 and {r["lesson_id"] for r in rows}==IDS,"Wrong objectives inventory")
    require(all(r["ready"] is False and r["revised"].startswith("Pada akhir PdP, murid dapat ") and r["revised"]!=r["original"] for r in rows),"Invalid revised objective")
    return {r["lesson_id"]:r for r in rows}

@lru_cache(maxsize=1)
def alignment_overlay():
    data=json.loads(checked(AUDIT+"alignment_followup"+END,"0abda3eb970d5a6bfeff38ddb7ff64b6bec1237a"))
    expected={"SK27-MATH-Y5-L077":"evaluation","SK27-MATH-Y5-L092":"evaluation",
              "SK27-MATH-Y5-L109":"engagement","SK27-MATH-Y5-L115":"success_criteria",
              "SK27-MATH-Y6-L090":"success_criteria","SK27-MATH-Y6-L100":"evaluation"}
    rows=data["records"]
    require(data["status"]=="QA_HOLD" and data["ready"] is False and len(rows)==6
            and {r["lesson_id"]:r["field"] for r in rows}==expected,"Wrong alignment inventory")
    require(all(r["ready"] is False and r["proposed"].strip() and r["proposed"]!=r["original"] for r in rows),"Invalid alignment change")
    return {r["lesson_id"]:r for r in rows}

def revised_candidate(lesson):
    source,c,item=candidate(lesson)
    objective=measurable_objectives()[lesson]
    require(source["objective"]==objective["original"],"Objective baseline mismatch")
    source["objective"]=objective["revised"]
    c["source_sha256"]=sha(json.dumps(source,ensure_ascii=False,sort_keys=True).encode())
    for (key,phase),r in pedagogy_overlay().items():
        if key==lesson:
            old=c["phases"][phase]
            prefix=old.split(" minit) ",1)[0]+" minit) "
            require(old==prefix+r["original"],"Phase baseline mismatch")
            c["phases"][phase]=prefix+r["revised"]
    edit=alignment_overlay().get(lesson)
    if edit:
        field=edit["field"]
        if field=="success_criteria":
            require(source["criteria"]==edit["original"],"Alignment criteria baseline mismatch")
            source["criteria"]=edit["proposed"]
        else:
            old=c["phases"][field]
            prefix=old.split(" minit) ",1)[0]+" minit) "
            require(old==prefix+edit["original"],"Alignment phase baseline mismatch")
            c["phases"][field]=prefix+edit["proposed"]
    c["source_sha256"]=sha(json.dumps(source,ensure_ascii=False,sort_keys=True).encode())
    return source,c,item

def render_private(lesson,fmt,teacher):
    """Internal test only; never strips the QA watermark."""
    return _render(lesson,fmt,teacher,published=False)

def render_published(lesson,fmt,teacher):
    """Release gate checked before watermark removal; default denied."""
    return _render(lesson,fmt,teacher,published=True)

def _render(lesson,fmt,teacher,*,published):
    from web.rph_5p_v5_layout import MATH_V5, render_word
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields
    from tools.audit_science_5p_native_pdf_20261128 import render_pdf
    source,c,item=revised_candidate(lesson)
    if published:
        from web.math_sk_5p_y56_release import is_released
        if not is_released(item["year"],lesson): raise ValueError("Lesson not released")
        source["reference"]=source["reference"].removesuffix(" DRAF QA DALAMAN — BELUM TERBIT.")
    parsed=parse_teacher_fields(teacher)
    profile=dict(zip(("class","date","time","students"),(parsed[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:"))))
    source["reflection"]=parsed["_reflection"] if parsed["_reflection_mode"]=="manual" else "Bil. murid menguasai:     Belum menguasai:\nTindakan: Pemulihan seperti di atas dan pentaksiran semula."
    raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
    c["source_sha256"]=sha(raw)
    heading=f"MATEMATIK SK\nTAHUN {item['year']}"
    palette=MATH_V5
    if published:
        from web.rph_subject_palette import enabled, subject_color
        if enabled():
            from dataclasses import replace
            fill=subject_color("MATH")
            palette=replace(palette,title=fill,header=fill,label=fill)
    if fmt=="word": return render_word(source,c,source_bytes=raw,palette=palette,subject_heading=heading,profile=profile)
    if fmt=="pdf": return render_pdf(source,c,raw,profile,palette,heading)
    raise ValueError("Unsupported format")
