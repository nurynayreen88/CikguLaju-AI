"""Exact batch 02–04 source bank and print locks, no heavy renderer imports."""
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BATCHES={
    "02":("d1b7002d4c9708c1093905d985039575cfaaec1c",("005","011","015","017","019","021","023","028","030","034","037","040")),
    "03":("80d648e1e089feac2cd4c63e23666abb0d2e5a00",("058","061","064","066","067","074","077","082","084","086","088","092")),
    "04":("afde972f4449ef672288d4bffc3512ae2f075245",("057","094","100","103","106","108","112","113","115","117")),
}
NEW_IDS=frozenset("SK27-MATH-Y4-L"+n for _,ids in BATCHES.values() for n in ids)
UNIT_NAMES={"1":"Nombor dan operasi","2":"Pecahan, perpuluhan dan peratus","3":"Wang","4":"Masa dan waktu","5":"Ukuran dan sukatan","6":"Ruang","7":"Koordinat, nisbah dan kadaran","8":"Pengurusan data"}
LOCK_PATH="audits/rph_5p_math_sk_t4_batches02_04_print_locks_20261130.json"
LOCK_SHA="209898478fc16f5326903664151d7fd7b85e20c1"

def checked_json(path,digest):
    raw=(ROOT/path).read_bytes()
    actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if actual!=digest:
        raise ValueError("Batch source integrity failure")
    return json.loads(raw)

def record_for(lesson):
    if not isinstance(lesson,str) or lesson not in NEW_IDS:
        raise ValueError("Unapproved expansion lesson")
    n=lesson[-3:]
    batch,digest,ids=next((b,d,ids) for b,(d,ids) in BATCHES.items() if n in ids)
    data=checked_json(f"audits/rph_5p_math_sk_t4_batch{batch}_20261130.json",digest)
    if data["status"]!="QA_HOLD" or len(data["records"])!=len(ids) or {r["lesson_id"] for r in data["records"]}!={"SK27-MATH-Y4-L"+x for x in ids}:
        raise ValueError("Batch inventory mismatch")
    records=[r for r in data["records"] if r["lesson_id"]==lesson]
    if len(records)!=1:
        raise ValueError("Non-unique lesson")
    item=records[0]
    if item["ready"] is not False or item["year"]!=4 or item["curriculum"]!="KSSR SK" or item["duration_minutes"]!=30:
        raise ValueError("Unexpected candidate metadata")
    return item

def print_lock(lesson):
    if lesson not in NEW_IDS:
        raise ValueError("Invalid expansion lock")
    locks=checked_json(LOCK_PATH,LOCK_SHA)
    if locks["status"]!="QA_HOLD" or locks["qa_runs"]!=[46368696279,46369142708,46369870763] or set(locks["records"])!={x[-3:] for x in NEW_IDS}:
        raise ValueError("Unexpected print evidence")
    return locks["records"][lesson[-3:]]

def source_for(item):
    if record_for(item["lesson_id"])!=item:
        raise ValueError("Candidate content changed")
    sk,sp,digest=print_lock(item["lesson_id"])
    row=item["original_source_row"].split("|")
    support=item["support"]
    source={
        "subject":"Matematik","year":4,"lesson_id":item["lesson_id"],"curriculum":"KSSR SK",
        "topic":UNIT_NAMES[row[1][0]]+" / "+row[3],
        "sk":sk,"sp":sp,"objective":"Murid dapat "+row[3]+" berdasarkan tugasan PBD.",
        "criteria":item["success_criteria"],
        "closure":f"({item['closure_minutes']} minit) Murid menjelaskan satu langkah pengiraan atau padanan dan membetulkan respons.",
        "aids_pak21_emk":row[4]+" / "+support["pak21"]+" / "+support["emk"],
        "remedial_enrichment":"Pemulihan: "+support["remedial"]+" Pengayaan: "+support["enrichment"],
        "reflection":"",
        "reference":"Rujukan: DSKP Matematik Tahun 4; Buku Teks hlm. "+row[2]+". DRAF QA DALAMAN — BELUM TERBIT.",
    }
    raw=json.dumps(source,ensure_ascii=False,sort_keys=True).encode()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("Expansion source differs from print QA")
    return source,digest
