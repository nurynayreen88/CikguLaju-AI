"""Exact-content DPK Edisi 3 Year 2/3 bank; private QA only."""
import hashlib,json
from pathlib import Path
from functools import lru_cache
from collections import Counter
from web.rph_5p_v5_layout import PHASE_KEYS
ROOT=Path(__file__).resolve().parents[1]
LOCKS={
  "2:source_register": "aa688e749973646c4a07c7430b588019b5657748",
  "2:batch01": "eb3eea3742f29306d814c983983a6583e66357a6",
  "2:batch02": "2206df234d572110f0fd88d32f9ed734a09fa09f",
  "2:batch03": "a35c2632fbf39649319dda95df2615e077797c25",
  "2:batch04": "ebe7c8af66bf92889c93c08b5a189d758f39d82e",
  "2:batch05": "66e7827689d74b9337bdbab8902f20bc74d496b7",
  "3:source_register": "479429e03b97e78441487ead9c9c04246f3baa71",
  "3:batch01": "c4e7094bdf66baf689a07d2376d1e90346de7775",
  "3:batch02": "e8f0da24b0040d6a5cc7a1390c988eb96e4dc156",
  "3:batch03": "a3380a927b5e4ac83608d4af678103ba119e19f8",
  "3:batch04": "e4448d4ec83ea72563b97efea3251e66b7a95f4d",
  "3:batch05": "13d1224f1d21a04bbbe31dd005a31cd436b64685",
  "2:special_review": "a46d906f5adbdef1d7f80f4cd047eac3e94d36fb"
}
def require(ok,message):
    if not ok: raise ValueError(message)
def read(year,name):
    raw=(ROOT/"audits"/f"math_dpk_y{year}_5p_{name}_20261130.json").read_bytes()
    require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==LOCKS[f"{year}:{name}"],"DPK content lock mismatch")
    return json.loads(raw)
@lru_cache(maxsize=1)
def inventory():
    result={}
    for y in (2,3):
        register=read(y,"source_register")
        require(register["source_commit"]=="1ca403698362ceddc850b0ac8f0aab758920bd48","Source commit drift")
        rows=[]
        for i in range(1,6):
            batch=read(y,f"batch{i:02}")
            require(batch["source_blob"]==LOCKS[f"{y}:source_register"],"Source register drift")
            rows.extend(batch["records"])
        rows.sort(key=lambda r:r["lesson"])
        require([r["lesson"] for r in rows]==list(range(1,118)) and len(register["records"])==117,"Wrong inventory")
        require(Counter(r["duration_minutes"] for r in rows)=={30:42,60:75},"Wrong slots")
        for r,s in zip(rows,register["records"],strict=True):
            lesson=r["lesson_id"]
            require(lesson==s["lesson_id"]==f"SK27-DPK3-MATH-Y{y}-L{r['lesson']:03d}" and lesson not in result,"Identity mismatch")
            require(r["ready"] is False and s["ready"] is False,"Unexpected approval")
            require(r["sk"]==s["sk"] and r["sp"]==s["sp"] and r["title"]==s["title"],"Curriculum drift")
            require(r["phases"]["evaluation"]==s["source_pbd_task"] and r["teacher_evidence"]==s["source_evidence"],"PBD drift")
            require(r["duration_minutes"]==s["minutes"]==sum(r["phase_minutes"])+r["closure_minutes"],"Timing drift")
            result[lesson]=(r,s)
    require(len(result)==234,"Wrong bank size")
    return result
@lru_cache(maxsize=1)
def pbd_overlay():
    raw=(ROOT/"audits/math_dpk_y2_y3_5p_pbd_clarification_20261130.json").read_bytes()
    require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="5c6f6a7a994984a14e8ac5512f2d77e046a827c2","PBD overlay lock mismatch")
    data=json.loads(raw)
    rows=data["records"]
    require(data["status"]=="QA_HOLD" and len(rows)==15 and len({r["lesson_id"] for r in rows})==15,"PBD overlay inventory")
    for row in rows:
        r,_=inventory()[row["lesson_id"]]
        require(row["ready"] is False and row["original_task"]==r["phases"]["evaluation"] and row["original_evidence"]==r["teacher_evidence"],"Original PBD drift")
        require(bool(row["revised_task"].strip()) and bool(row["revised_evidence"].strip()),"Incomplete PBD clarification")
    return {r["lesson_id"]:r for r in rows}
@lru_cache(maxsize=1)
def measurable_objectives():
    locks={2:"2a06a2ffccc8f58d04b96867b6b5030c905ac953",3:"d7c0bfd997df79ecd61026a6d330fc7002bd3cbb"}
    result={}
    for y in (2,3):
        raw=(ROOT/"audits"/f"math_dpk_y{y}_5p_measurable_objectives_20261130.json").read_bytes()
        require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==locks[y],"Objective lock mismatch")
        rows=json.loads(raw)["records"]
        require(len(rows)==117,"Objective inventory")
        for row in rows:
            lesson=row["lesson_id"]
            draft,_=inventory()[lesson]
            require(lesson not in result and draft["year"]==y and row["ready"] is False and row["original"]==draft["objective"],"Original objective drift")
            require(row["revised"].startswith("Pada akhir PdP, murid dapat ") and "kriteria kejayaan" not in row["revised"],"Incomplete objective")
            result[lesson]=row["revised"]
    require(set(result)==set(inventory()),"Objective identity")
    return result
@lru_cache(maxsize=1)
def pedagogy_overlay():
    raw=(ROOT/"audits/math_dpk_y2_y3_5p_pedagogy_followup_20261130.json").read_bytes()
    require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()=="d2e48f7a618946db956c98e4447ca8132864289a","Pedagogy overlay lock mismatch")
    data=json.loads(raw)
    rows=data["records"]
    expected={f"SK27-DPK3-MATH-Y2-L{n:03d}":"evaluation" for n in (92,96,97,102,103,105)}
    expected.update({"SK27-DPK3-MATH-Y2-L108":"engagement","SK27-DPK3-MATH-Y3-L108":"exploration"})
    require(data["status"]=="QA_HOLD" and data["ready"] is False and len(rows)==8 and {r["lesson_id"]:r["phase"] for r in rows}==expected,"Wrong pedagogy inventory")
    for row in rows:
        draft,_=inventory()[row["lesson_id"]]
        require(row["ready"] is False and draft["phases"][row["phase"]]==row["original"] and row["revised"].strip() and row["revised"]!=row["original"],"Pedagogy baseline mismatch")
        require(row["phase"]!="evaluation" or row["lesson_id"] not in pbd_overlay(),"Overlapping PBD amendment")
    return {r["lesson_id"]:r for r in rows}

def candidate(lesson):
    require(isinstance(lesson,str) and lesson in inventory(),"Unknown DPK lesson")
    r,s=inventory()[lesson]
    y=r["year"]
    source={"subject":"Matematik","year":y,"lesson_id":lesson,"curriculum":"KSSR SK (DPK Edisi 3)","topic":r["title"],"sk":"\n".join(x["code"]+" "+x["text"] for x in r["sk"]),"sp":"\n".join(x["code"]+" — "+x["text"] for x in r["sp"]),"objective":r["objective"],"criteria":r["criteria"],"closure":f"({r['closure_minutes']} minit) "+r["closure"],"aids_pak21_emk":r["materials"]+" / "+r["pak21"]+" / "+r["emk"],"remedial_enrichment":"Pemulihan: "+r["remedial"]+" Pengayaan: "+r["enrichment"],"reflection":"","reference":"Rujukan: "+r["reference"]+". DRAF QA DALAMAN — BELUM TERBIT."}
    if lesson=="SK27-DPK3-MATH-Y2-L017":
        special=read(2,"special_review")
        require(special["lesson_id"]==lesson and special["ready"] is False,"Special lesson identity")
        require(special["source_catalogue_pages"]==f"Jilid {s['volume']}, hlm. {s['pages']}","Special catalogue drift")
        source["reference"]="Rujukan: "+special["reviewed_session_reference"]+". DRAF QA DALAMAN — BELUM TERBIT."
        source["criteria"]=special["criteria"]
        source["objective"]="Pada akhir PdP, murid dapat menolak dua nombor dalam lingkungan 1000 dengan mengumpul semula serta menyemak satu hasil melalui operasi tambah."
    source["objective"]=measurable_objectives()[lesson]
    raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
    c={k:source[k] for k in ("subject","year","lesson_id","curriculum")}
    phases={k:f"({t} minit) "+r["phases"][k] for k,t in zip(PHASE_KEYS,r["phase_minutes"],strict=True)}
    c.update(source_sha256=hashlib.sha256(raw).hexdigest(),phases=phases)

    overlay=pbd_overlay().get(lesson)
    if overlay:
        c["phases"]["evaluation"]=f"({r['phase_minutes'][4]} minit) "+overlay["revised_task"]
    edit=pedagogy_overlay().get(lesson)
    if edit:
        phase=edit["phase"]
        prefix=f"({r['phase_minutes'][PHASE_KEYS.index(phase)]} minit) "
        require(c["phases"][phase]==prefix+edit["original"],"Pedagogy phase baseline mismatch")
        c["phases"][phase]=prefix+edit["revised"]
    item={"lesson_id":lesson,"year":y,"unit_title":s["unit_title"],"title":r["title"],"sp_codes":[x["code"] for x in r["sp"]],"sk_sp_pairs":[(x["code"].rsplit(".",1)[0],x["code"]) for x in r["sp"]],"duration_minutes":r["duration_minutes"],"teacher_evidence":overlay["revised_evidence"] if overlay else r["teacher_evidence"],"ready":False}
    return source,c,item
def render_private(lesson,fmt,teacher):
    return _render(lesson,fmt,teacher,published=False)
def render_published(lesson,fmt,teacher):
    from web.math_dpk_5p_y23_release import is_released
    _,_,item=candidate(lesson)
    require(is_released(item['year'],lesson),"DPK release not approved")
    return _render(lesson,fmt,teacher,published=True)
def _render(lesson,fmt,teacher,*,published):
    from web.rph_5p_v5_layout import render_word,MATH_V5
    from tools.audit_science_5p_native_pdf_20261128 import render_pdf
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields
    source,c,item=candidate(lesson)
    if published:
        source["reference"]=source["reference"].removesuffix(" DRAF QA DALAMAN — BELUM TERBIT.")
    parsed=parse_teacher_fields(teacher)
    profile=dict(zip(("class","date","time","students"),(parsed[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:"))))
    source["reflection"]=parsed["_reflection"] if parsed["_reflection_mode"]=="manual" else "Bil. murid menguasai:     Belum menguasai:\nTindakan: Pemulihan seperti di atas dan pentaksiran semula."
    raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
    c["source_sha256"]=hashlib.sha256(raw).hexdigest()
    heading=f"MATEMATIK SK (DPK EDISI 3)\nTAHUN {item['year']}"
    if fmt=="word": return render_word(source,c,source_bytes=raw,palette=MATH_V5,subject_heading=heading,profile=profile)
    if fmt=="pdf": return render_pdf(source,c,raw,profile,MATH_V5,heading)
    raise ValueError("Unsupported format")
