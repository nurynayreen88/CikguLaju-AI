"""Private, manifest-pinned RBT SK Year 4; legacy remains when not approved."""
from base64 import b64decode
from datetime import date
from hashlib import sha256
from io import BytesIO
from json import loads
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import ZipFile

from web.kp2027_pj_private_web import NoRedirects, _headers, _settings
from web.native_telegram_rph_client import NativeRPHUnavailable
from web.rph_teacher_reflection import clean_reflection, valid_teacher_fields

MANIFEST=loads(Path(__file__).with_name("kssr_rbt_t4_reviewed.json").read_text(encoding="utf-8"))
EDITION,BATCHES=MANIFEST["edition"],MANIFEST["batches"]
ITEMS={x["no"]:x for x in MANIFEST["lessons"]}
SOURCE="kssr-rbt-t4-reviewed-files"
TABLE="kssr_sk_reviewed_rph_private"
if EDITION!="rbt-sk-t4-kssr-2027-v1" or len(BATCHES)!=8 or sorted(ITEMS)!=[f"{i:03d}" for i in range(1,33)]:
    raise RuntimeError("Invalid RBT release index")

def _rows(name=None):
    from web_v1_telegram_auth_routes import _config
    base,key=_settings(_config())
    query={"select":"asset_id,payload_bytes,payload_sha256","edition":"eq."+EDITION,
           "approval_status":"eq.approved","limit":"9"}
    expected=BATCHES
    limit=8192
    if name is not None:
        p=BATCHES[name]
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
    if year!=4:return False
    try:return len(_rows())==8
    except Exception:return False

def selection(unit,lesson):
    item=ITEMS.get(lesson)
    if not item or item["unit"]!=unit:
        raise NativeRPHUnavailable("Invalid RBT Year 4 selection")
    return item

def choices(unit=None):
    if unit is None:
        return [{"value":u,"label":label,"status":"READY"} for u,label in
                dict((v["unit"],v["unit_label"]) for v in ITEMS.values()).items()]
    return [{"value":n,"label":f"PdP {n}: {v['title']}","status":"READY",
             "formats":["word","pdf"],"textbook_ref":""}
            for n,v in ITEMS.items() if v["unit"]==unit]

def _matched(raw,pin,magic):
    if len(raw)!=pin["bytes"] or sha256(raw).hexdigest()!=pin["sha256"] or not raw.startswith(magic):
        raise ValueError("Source pin mismatch")
    return raw

def _asset(item,fmt):
    k=item["batch"]
    row,=_rows(k)
    raw=_matched(b64decode(row["payload_b64"],validate=True),BATCHES[k],b"PK\x03\x04")
    pin=item["assets"][fmt]
    with ZipFile(BytesIO(raw)) as z:
        info=z.getinfo(f"{item['no']}.{fmt}")
        if info.file_size!=pin["bytes"]:
            raise ValueError("Size mismatch")
        data=z.read(info)
    return _matched(data,pin,b"PK\x03\x04" if fmt=="docx" else b"%PDF-")

def personalize(raw,teacher):
    from docx import Document
    when=teacher["date"] or ""
    day=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")[date.fromisoformat(when).weekday()] if when else ""
    vals=[teacher["class"],when,day,teacher["time"],teacher["students"]]
    reflection=clean_reflection(teacher.get("reflection") or "")
    if not any(vals) and not reflection:return raw
    doc=Document(BytesIO(raw))
    ps=doc.tables[0].rows[0].cells[-1].paragraphs
    if len(ps)!=6 or ps[0].text!="Maklumat Kelas":
        raise ValueError("Unexpected class panel")
    for p,label,val in zip(ps[1:],["Kelas","Tarikh","Hari","Masa","Bil. Murid"],vals):
        if len(p.runs)!=1 or not p.text.startswith(label+":"):
            raise ValueError("Unexpected class field")
        if val:p.runs[0].text=label+": "+str(val)
    if reflection:
        row=doc.tables[-1].rows[-1]
        if row.cells[0].text!="Refleksi" or len(row.cells[1].paragraphs)!=2:
            raise ValueError("Unexpected reflection")
        p1,p2=row.cells[1].paragraphs
        p1.runs[0].text=reflection
        p2._p.getparent().remove(p2._p)
    out=BytesIO();doc.save(out)
    return out.getvalue()

def document(selected,fmt):
    try:
        if (selected["year"],selected["subject"],selected["source"])!=(4,"RBT",SOURCE) or fmt not in ("word","pdf"):
            raise ValueError("Invalid RBT request")
        teacher=selected["teacher"]
        if not valid_teacher_fields(teacher) or not ready(4):
            raise ValueError("Unavailable RBT bank")
        item=selection(selected["unit"],selected["lesson"])
        if fmt=="pdf" and not any(teacher.values()):
            return BytesIO(_asset(item,"pdf"))
        word=personalize(_asset(item,"docx"),teacher)
        if fmt=="word":return BytesIO(word)
        from web.rpt_word_master_remote import convert
        pdf=convert(word,1)
        if not isinstance(pdf,bytes) or not pdf.startswith(b"%PDF-"):
            raise ValueError("Conversion failed")
        return BytesIO(pdf)
    except Exception as exc:
        raise NativeRPHUnavailable("Approved RBT file unavailable") from exc
