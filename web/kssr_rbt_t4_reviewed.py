"""Private, manifest-pinned RBT SK Years 4–6; legacy remains when not approved."""
from base64 import b64decode
from datetime import date
from hashlib import sha256
from io import BytesIO
from json import loads
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from xml.dom import minidom
from zipfile import ZipFile

from web.kp2027_pj_private_web import NoRedirects, _headers, _settings
from web.native_telegram_rph_client import NativeRPHUnavailable
from web.ppki_pi_t3_teacher_fields import W, XML, children, text
from web.rph_teacher_reflection import clean_reflection, valid_teacher_fields

SOURCE="kssr-rbt-t4-reviewed-files"
TABLE="kssr_sk_reviewed_rph_private"
BANKS={}
for year in (4,5,6):
    data=loads(Path(__file__).with_name(f"kssr_rbt_t{year}_reviewed.json").read_text(encoding="utf-8"))
    edition,batches=data["edition"],data["batches"]
    items={x["no"]:x for x in data["lessons"]}
    if (edition!=f"rbt-sk-t{year}-kssr-2027-v1" or len(batches)!=8
            or len(data["lessons"])!=32 or sorted(items)!=[f"{i:03d}" for i in range(1,33)]):
        raise RuntimeError("Invalid RBT release index")
    BANKS[year]=(edition,batches,items)

def _rows(year,name=None):
    edition,batches,_=BANKS[year]
    from web_v1_telegram_auth_routes import _config
    base,key=_settings(_config())
    query={"select":"asset_id,payload_bytes,payload_sha256","edition":"eq."+edition,
           "approval_status":"eq.approved","limit":"9"}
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
    try:return len(_rows(year))==8
    except Exception:return False

def selection(unit,lesson,year=4):
    if type(year) is not int or year not in BANKS:
        raise NativeRPHUnavailable("Invalid RBT year")
    item=BANKS[year][2].get(lesson)
    if not item or item["unit"]!=unit:
        raise NativeRPHUnavailable("Invalid RBT selection")
    return item

def choices(unit=None,year=4):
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

def personalize(raw,teacher):
    when=teacher["date"] or ""
    day=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")[date.fromisoformat(when).weekday()] if when else ""
    vals=[teacher["class"],when,day,teacher["time"],teacher["students"]]
    reflection=clean_reflection(teacher.get("reflection") or "")
    if not any(vals) and not reflection:return raw
    part="word/document.xml"
    out=BytesIO()
    with ZipFile(BytesIO(raw)) as source:
        info=source.getinfo(part)
        if info.file_size>500_000:
            raise ValueError("Unexpected RPH XML size")
        xml=source.read(info)
        if b"<!DOCTYPE" in xml.upper():
            raise ValueError("Unexpected RPH XML declaration")
        doc=minidom.parseString(xml)
        bodies=doc.getElementsByTagNameNS(W,"body")
        if len(bodies)!=1:
            raise ValueError("Unexpected RPH body")
        tables=children(bodies[0],"tbl")
        boxes=children(children(tables[0],"tr")[0],"tc")
        ps=children(boxes[-1],"p")
        if len(ps)!=6 or text(ps[0])!="Maklumat Kelas":
            raise ValueError("Unexpected class panel")

        def update_run(run,value):
            for node in list(run.childNodes):
                if node.namespaceURI==W and node.localName in ("t","tab","br","cr"):
                    run.removeChild(node)
            prefix=(run.prefix+":") if run.prefix else ""
            for index,line in enumerate(str(value).split("\n")):
                if index:
                    run.appendChild(doc.createElementNS(W,prefix+"br"))
                t=doc.createElementNS(W,prefix+"t")
                t.setAttributeNS(XML,"xml:space","preserve")
                t.appendChild(doc.createTextNode(line))
                run.appendChild(t)

        for p,label,val in zip(ps[1:],["Kelas","Tarikh","Hari","Masa","Bil. Murid"],vals):
            runs=children(p,"r")
            if len(runs)!=1 or not text(p).startswith(label+":"):
                raise ValueError("Unexpected class field")
            if val:
                update_run(runs[0],label+": "+str(val))
        if reflection:
            row=children(children(tables[-1],"tr")[-1],"tc")
            ps=children(row[1],"p")
            if text(row[0])!="Refleksi" or len(ps)!=2 or len(children(ps[0],"r"))!=1:
                raise ValueError("Unexpected reflection")
            update_run(children(ps[0],"r")[0],reflection)
            row[1].removeChild(ps[1])
        changed=doc.toxml(encoding="utf-8")
        with ZipFile(out,"w") as target:
            for item in source.infolist():
                target.writestr(item,changed if item.filename==part else source.read(item))
    return out.getvalue()

def document(selected,fmt):
    try:
        year=selected["year"]
        if (selected["subject"],selected["source"])!=("RBT",SOURCE) or fmt not in ("word","pdf"):
            raise ValueError("Invalid RBT request")
        teacher=selected["teacher"]
        if not valid_teacher_fields(teacher) or not ready(year):
            raise ValueError("Unavailable RBT bank")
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
        raise NativeRPHUnavailable("Approved RBT file unavailable") from exc
