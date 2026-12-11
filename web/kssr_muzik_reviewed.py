"""Private, manifest-pinned Pendidikan Muzik SK Years 2–6; legacy remains when not approved."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from json import loads
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import ZipFile

from web.kp2027_pj_private_web import NoRedirects, _headers, _settings
from web.native_telegram_rph_client import NativeRPHUnavailable
from web.rph_teacher_reflection import valid_teacher_fields
from web.kssr_rbt_t4_reviewed import personalize

SOURCE="kssr-muzik-t2-t3-reviewed-files"
TABLE="kssr_sk_reviewed_rph_private"
BANKS={}
for year in range(2,7):
    data=loads(Path(__file__).with_name(f"kssr_muzik_t{year}_reviewed.json").read_text(encoding="utf-8"))
    edition,batches=data["edition"],data["batches"]
    items={x["no"]:x for x in data["lessons"]}
    if (edition!=f"muzik-sk-t{year}-kssr-2027-v1" or len(batches)!=9
            or len(data["lessons"])!=35 or sorted(items)!=[f"{i:03d}" for i in range(1,36)]):
        raise RuntimeError("Invalid Muzik release index")
    BANKS[year]=(edition,batches,items)

def _rows(year,name=None):
    edition,batches,_=BANKS[year]
    from web_v1_telegram_auth_routes import _config
    base,key=_settings(_config())
    query={"select":"asset_id,payload_bytes,payload_sha256","edition":"eq."+edition,
           "approval_status":"eq.approved","limit":"10"}
    expected=batches
    limit=8192
    if name is not None:
        p=batches[name]
        limit=4*((p["bytes"]+2)//3)+2048
        expected={name:p}
        query.update(asset_id="eq."+name,limit="2")
        query["select"]+=",payload_b64"
    url=f"{base}/rest/v1/{TABLE}?"+urlencode(query)
    with build_opener(NoRedirects()).open(Request(url,headers=_headers(key)),timeout=8) as response:
        if response.status!=200:
            raise ValueError("Unavailable inventory")
        data=response.read(limit+1)
    if len(data)>limit:
        raise ValueError("Oversized inventory")
    rows=loads(data)
    if not isinstance(rows,list) or len(rows)!=len(expected):
        raise ValueError("Incomplete inventory")
    seen=set()
    for row in rows:
        name=row["asset_id"]
        if name in seen or name not in expected:
            raise ValueError("Unexpected asset")
        seen.add(name)
        p=expected[name]
        if (row["payload_bytes"],row["payload_sha256"])!=(p["bytes"],p["sha256"]):
            raise ValueError("Asset pin mismatch")
    return rows

def ready(year):
    if type(year) is not int or year not in BANKS:return False
    try:return len(_rows(year))==9
    except Exception:return False

def selection(unit,lesson,year=2):
    if type(year) is not int or year not in BANKS:
        raise NativeRPHUnavailable("Invalid Muzik year")
    item=BANKS[year][2].get(lesson)
    if not item or item["unit"]!=unit:
        raise NativeRPHUnavailable("Invalid Muzik selection")
    return item

def choices(unit=None,year=2):
    items=BANKS[year][2]
    if unit is None:
        return [{"value":u,"label":label,"status":"READY"} for u,label in
                dict((v["unit"],v["unit_label"]) for v in items.values()).items()]
    return [{"value":n,"label":f"PdP {n}: {v['title']}","status":"READY",
             "formats":["word","pdf"],"textbook_ref":""}
            for n,v in items.items() if v["unit"]==unit]

def _matched(raw,pin,magic):
    if len(raw)!=pin["bytes"] or sha256(raw).hexdigest()!=pin["sha256"] or not raw.startswith(magic):
        raise ValueError("Source pin mismatch")
    return raw

def _asset(year,item,fmt):
    k=item["batch"]
    row,=_rows(year,k)
    raw=_matched(b64decode(row["payload_b64"],validate=True),BANKS[year][1][k],b"PK\x03\x04")
    pin=item["assets"][fmt]
    with ZipFile(BytesIO(raw)) as z:
        info=z.getinfo(f"{item['no']}.{fmt}")
        if info.file_size!=pin["bytes"]:
            raise ValueError("Size mismatch")
        data=z.read(info)
    return _matched(data,pin,b"PK\x03\x04" if fmt=="docx" else b"%PDF-")

def document(selected,fmt):
    try:
        year=selected["year"]
        if (selected["subject"],selected["source"])!=("MUZIK",SOURCE) or fmt not in ("word","pdf"):
            raise ValueError("Invalid Muzik request")
        teacher=selected["teacher"]
        if not valid_teacher_fields(teacher) or not ready(year):
            raise ValueError("Unavailable Muzik bank")
        item=selection(selected["unit"],selected["lesson"],year)
        if fmt=="pdf" and not any(teacher.values()):
            return BytesIO(_asset(year,item,"pdf"))
        word=personalize(_asset(year,item,"docx"),teacher)
        if fmt=="word":return BytesIO(word)
        from web.rpt_word_master_remote import convert
        pdf=convert(word,1)
        if not isinstance(pdf,bytes) or not pdf.startswith(b"%PDF-"):
            raise ValueError("Conversion failed")
        return BytesIO(pdf)
    except Exception as exc:
        raise NativeRPHUnavailable("Approved Muzik file unavailable") from exc
