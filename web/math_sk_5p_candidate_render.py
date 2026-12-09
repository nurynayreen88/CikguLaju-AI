"""Render locked Mathematics SK 5P batch 01 candidates, without publication."""
import hashlib
import json
from pathlib import Path
from web.rph_5p_v5_layout import MATH_V5, PHASE_KEYS, render_word
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
from tools.audit_science_5p_native_pdf_20261128 import render_pdf
from tools.build_math_sk_t4_5p_batch01_qa import SUPPORT
from web.math_sk_5p_batch_expansion import NEW_IDS, source_for
from web import math_sk_5p_hour_batch as hour_batch

ROOT=Path(__file__).resolve().parents[1]
BANK=ROOT/"audits/rph_5p_math_sk_t4_batch01_20261130.json"
LOCKS=ROOT/"audits/rph_5p_math_sk_t4_batch01_print_locks_20261130.json"

def locked_source(item):
    lesson = item.get('lesson_id')
    if lesson in NEW_IDS or lesson in hour_batch.HOUR_IDS:
        get_source = hour_batch.source_for if lesson in hour_batch.HOUR_IDS else source_for
        source,digest=get_source(item)
        phases={k:f"({m} minit) "+item['phases'][k] for k,m in zip(PHASE_KEYS,item['phase_minutes'],strict=True)}
        c={k:source[k] for k in ('subject','year','lesson_id','curriculum')}
        c.update(source_sha256=digest,phases=phases)
        return source,c
    bank= BANK.read_bytes()
    if hashlib.sha1(b"blob "+str(len(bank)).encode()+b"\0"+bank).hexdigest()!="fdb79706533334c0e2974cb69f23f1ad09373b2b":
        raise ValueError("Candidate bank changed after print QA")
    records=json.loads(bank)["records"]
    if len([r for r in records if r==item])!=1 or item["ready"] is not False:
        raise ValueError("Unknown candidate")
    n=item["lesson_id"][-3:]
    locks=json.loads(LOCKS.read_text(encoding="utf-8"))
    if locks["status"]!="QA_HOLD" or locks["qa_run"]!=46365214860:
        raise ValueError("Wrong print QA lock")
    sk,sp,digest=locks["records"][n]
    row=item["original_source_row"].split("|")
    pak,remedial,enrichment=SUPPORT[n]
    source={
        "subject":"Matematik","year":4,"lesson_id":item["lesson_id"],"curriculum":"KSSR SK",
        "topic":("Wang / " if row[1].startswith("3.") else "Masa dan waktu / ")+row[3],
        "sk":sk,"sp":sp,"objective":"Murid dapat "+row[3]+" berdasarkan tugasan PBD.",
        "criteria":item["success_criteria"],
        "closure":f"({item['closure_minutes']} minit) Murid menjelaskan satu langkah pengiraan atau padanan dan membetulkan respons.",
        "aids_pak21_emk":row[4]+" / "+pak,
        "remedial_enrichment":"Pemulihan: "+remedial+" Pengayaan: "+enrichment,
        "reflection":"",
        "reference":"Rujukan: DSKP Matematik Tahun 4; Buku Teks hlm. "+row[2]+". DRAF QA DALAMAN — BELUM TERBIT.",
    }
    raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("Source changed since print QA")
    phases={k:f"({m} minit) "+item["phases"][k] for k,m in zip(PHASE_KEYS,item["phase_minutes"],strict=True)}
    c={k:source[k] for k in ("subject","year","lesson_id","curriculum")}
    c.update(source_sha256=digest,phases=phases)
    return source,c

def render_selected(item,fmt,teacher,*,published=False):
    source,c=locked_source(item)
    if published:
        from web.math_sk_5p_release import is_released
        if not is_released(item['year'],item['lesson_id']):
            raise ValueError('Math SK 5P lesson not approved')
        source['reference']=source['reference'].removesuffix(' DRAF QA DALAMAN — BELUM TERBIT.')
    parsed=parse_teacher_fields(teacher)
    profile=dict(zip(("class","date","time","students"),(parsed[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:"))))
    source["reflection"]=parsed["_reflection"] if parsed["_reflection_mode"]=="manual" else "Bil. murid menguasai:     Belum menguasai:\nTindakan: Pemulihan seperti di atas dan pentaksiran semula."
    raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
    c["source_sha256"]=hashlib.sha256(raw).hexdigest()
    heading="MATEMATIK SK\nTAHUN 4"
    palette=MATH_V5
    if published:
        from web.rph_subject_palette import enabled, subject_color
        if enabled():
            from dataclasses import replace
            fill=subject_color("MATH")
            palette=replace(palette,title=fill,header=fill,label=fill)
    if fmt=="word":
        return render_word(source,c,source_bytes=raw,palette=palette,subject_heading=heading,profile=profile)
    if fmt=="pdf":
        return render_pdf(source,c,raw,profile,palette,heading)
    raise ValueError("Unsupported format")
