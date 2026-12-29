"""Exact reviewed RPH Biasa + Terbeza complete-set archive pins."""
import hashlib, hmac, json, re
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from web.rph_terbeza_contract import HEX, DRIVE_ID, REVIEW
MIME="application/zip"
MAX_ZIP=40*1024*1024
MAX_UNPACKED=160*1024*1024
ZIP_MANIFEST=Path("/etc/secrets/cikgulaju-rph-terbeza-zip-release.json")
KEYS=("curriculum","year","subject")
def zip_selection(value):
    if not isinstance(value,dict) or set(value)!=set(KEYS):
        raise ValueError("zip selection")
    if value["curriculum"] not in ("kssr","kp2027","ppki","ppki_kp2027") or value["year"] not in tuple(map(str,range(1,7))) or not isinstance(value["subject"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",value["subject"]):
        raise ValueError("zip selection identity")
    return {k:value[k] for k in KEYS}
def zip_identity(value):
    return tuple(zip_selection(value)[k] for k in KEYS)
def zip_pin(value,private=False):
    if not isinstance(value,dict) or set(value)!={"size","sha256"}|({"drive_id"} if private else set()) or type(value["size"]) is not int or not 1000<=value["size"]<=MAX_ZIP or not isinstance(value["sha256"],str) or not HEX.fullmatch(value["sha256"]):
        raise ValueError("zip pin")
    if private and (not isinstance(value["drive_id"],str) or not DRIVE_ID.fullmatch(value["drive_id"])):
        raise ValueError("zip drive id")
    return dict(value)
def _hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
def _member(value,ext):
    if not isinstance(value,dict) or set(value)!={"name","sha256"} or not isinstance(value["name"],str) or not 1<=len(value["name"])<=400 or not isinstance(value["sha256"],str) or not HEX.fullmatch(value["sha256"]):
        raise ValueError("member pin")
    n=value["name"]
    if n.startswith("/") or "\\" in n or any(p in ("",".","..") or p.startswith(".") for p in n.split("/")) or any(ord(c)<32 or ord(c)==127 for c in n) or not n.lower().endswith(ext):
        raise ValueError("member path")
    return dict(value)
def load_zip_catalog(path=ZIP_MANIFEST):
    with Path(path).open("rb") as f: raw=f.read(8*1024*1024+1)
    if len(raw)>8*1024*1024: raise ValueError("zip manifest bound")
    data=json.loads(raw)
    if not isinstance(data,dict) or set(data)!={"schema","entries"} or data["schema"]!=1 or not isinstance(data["entries"],list):
        raise ValueError("zip catalog")
    result={}
    for e in data["entries"]:
        if not isinstance(e,dict): raise ValueError("zip entry")
        if e.get("status")!="READY": continue
        if set(e)!={"selection","status","review","release_id","source_coverage_sha256","label","coverage","archive","pairs"}:
            raise ValueError("zip entry fields")
        r=e["review"]
        if not isinstance(r,dict) or set(r)!=REVIEW|{"complete_coverage"} or not all(v is True for v in r.values()): continue
        k=zip_identity(e["selection"])
        if k in result: raise ValueError("duplicate zip")
        if not isinstance(e["label"],str) or not 1<=len(e["label"])<=160 or any(ord(c)<32 for c in e["label"]): raise ValueError("zip label")
        if not isinstance(e["source_coverage_sha256"],str) or not HEX.fullmatch(e["source_coverage_sha256"]): raise ValueError("coverage source")
        a=zip_pin(e["archive"],True)
        coverage=e["coverage"]
        if not isinstance(coverage,list) or not 1<=len(coverage)<=1000 or any(not isinstance(x,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",x) for x in coverage) or len(coverage)!=len(set(coverage)):
            raise ValueError("coverage")
        pairs=e["pairs"]
        if not isinstance(pairs,dict) or set(pairs)!=set(coverage): raise ValueError("incomplete archive")
        members={}
        for pair in pairs.values():
            if not isinstance(pair,dict) or set(pair)!={"biasa_word","terbeza_word"}: raise ValueError("paired Word")
            for item in pair.values():
                m=_member(item,".docx")
                if m["name"].casefold() in (x.casefold() for x in members): raise ValueError("duplicate member")
                members[m["name"]]=m["sha256"]
        rid=e["release_id"]
        if not isinstance(rid,str) or not HEX.fullmatch(rid) or not hmac.compare_digest(rid,_hash({k:v for k,v in e.items() if k!="release_id"})):
            raise ValueError("archive release id")
        result[k]={"selection":e["selection"],"release_id":rid,"label":e["label"],"lesson_count":len(coverage),"word_count":2*len(coverage),"archive":a,"members":members}
    return result
def public_zip(entry):
    return {**{k:entry[k] for k in ("selection","release_id","label","lesson_count","word_count")},"archive":{k:entry["archive"][k] for k in ("size","sha256")}}
def verify_public_zip(value):
    if not isinstance(value,dict) or set(value)!={"selection","release_id","label","lesson_count","word_count","archive"} or not isinstance(value["release_id"],str) or not HEX.fullmatch(value["release_id"]) or not isinstance(value["label"],str) or not 1<=len(value["label"])<=160 or any(ord(c)<32 for c in value["label"]) or type(value["lesson_count"]) is not int or not 1<=value["lesson_count"]<=1000 or type(value["word_count"]) is not int or value["word_count"]!=2*value["lesson_count"]:
        raise ValueError("public archive")
    return {**value,"selection":zip_selection(value["selection"]),"archive":zip_pin(value["archive"])}
def checked_zip(data,entry):
    pin=entry["archive"]
    if not isinstance(data,bytes) or len(data)!=pin["size"] or not hmac.compare_digest(hashlib.sha256(data).hexdigest(),pin["sha256"]):
        raise ValueError("zip bytes")
    with ZipFile(BytesIO(data)) as z:
        infos=z.infolist()
        if len(infos)>2000 or len(infos)!=len(entry["members"]) or set(z.namelist())!=set(entry["members"]) or sum(i.file_size for i in infos)>MAX_UNPACKED:
            raise ValueError("zip members")
        for info in infos:
            if info.is_dir() or info.flag_bits&1 or info.file_size>15*1024*1024:
                raise ValueError("zip member size")
            raw=z.read(info)
            if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),entry["members"][info.filename]): raise ValueError("zip member integrity")
            with ZipFile(BytesIO(raw)) as doc:
                if not {"[Content_Types].xml","word/document.xml"}.issubset(doc.namelist()): raise ValueError("Word identity")
    return data
