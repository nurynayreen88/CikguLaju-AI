"""Hash-pinned private Activity 3 corrections for reviewed KSSRPK Life Skills.
Server-side only. Any mismatch leaves the existing approved revision untouched.
"""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic
from urllib.request import Request,build_opener
from lxml import etree
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings

N={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
FORMAT="ppki-pk-aktiviti3-v1"
BUCKET="cikgulaju-materials"
INDEX=Path(__file__).with_name("ppki_life_activity3_manifest.json")
ORIGINAL="1. Semak kriteria kejayaan dan rekod bukti pentaksiran seperti di atas."
SIZES={2:71,3:73}
def _parse(xml):
    return etree.fromstring(xml.encode(),parser=etree.XMLParser(resolve_entities=False,no_network=True))
def _norm(s):
    return " ".join(s.split())
def _text(element):
    return _norm("".join(
        (" " if node.tag=="{"+N["w"]+"}tab" else node.text or "")
        for node in element.xpath(".//w:t | .//w:tab",namespaces=N)
    ))
def _locate(doc):
    t=doc.xpath("./w:body/w:tbl",namespaces=N)
    if len(t)!=4:
        raise ValueError("Unexpected reviewed Word structure")
    cell=t[2].xpath("./w:tr[2]/w:tc[2]",namespaces=N)
    if len(cell)!=1:
        raise ValueError("Unexpected activities")
    item=cell[0].xpath("./w:p",namespaces=N)
    if len(item)!=8 or not _text(item[-2]).startswith("Aktiviti 3") or _text(item[-1])!=ORIGINAL:
        raise ValueError("Original Activity 3 missing")
    cells=t[1].xpath("./w:tr[position()<=4]/w:tc[2]",namespaces=N)
    if len(cells)!=4:
        raise ValueError("Missing standards")
    title=[_text(x) for x in t[0].xpath("./w:tr[1]/w:tc[1]/w:p",namespaces=N) if _text(x).startswith("Tajuk")]
    if len(title)!=1:
        raise ValueError("Missing title")
    fingerprint=sha256(json.dumps(title+[_text(x) for x in cells]+[_text(x) for x in item],
                                   ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    return item[-1],fingerprint
def _steps(p, steps):
    def replace(node, number, text):
        for child in list(node):
            if child.tag!="{"+N["w"]+"}pPr":
                node.remove(child)
        r=etree.SubElement(node,"{"+N["w"]+"}r")
        etree.SubElement(r,"{"+N["w"]+"}t").text=f"{number}."
        etree.SubElement(r,"{"+N["w"]+"}tab")
        etree.SubElement(r,"{"+N["w"]+"}t").text=text
    next_=deepcopy(p)
    replace(p,1,steps[0])
    replace(next_,2,steps[1])
    p.addnext(next_)
def apply(xml, row):
    doc=_parse(xml)
    target,key=_locate(doc)
    if key!=row["source"]:
        raise ValueError("Wrong source lesson")
    _steps(target,row["steps"])
    return etree.tostring(doc,encoding="unicode")
def _download(meta):
    from web_v1_telegram_auth_routes import _config
    base,key=_server_settings(_config())
    h={"apikey":key,"Accept":"application/json","Cache-Control":"no-store"}
    if not key.startswith("sb_secret_"):
        h["Authorization"]="Bearer "+key
    req=Request(f"{base}/storage/v1/object/authenticated/{BUCKET}/{meta['name']}",headers=h,method="GET")
    with build_opener(NoRedirects()).open(req,timeout=3) as r:
        if r.status!=200:raise ValueError("Private correction not available")
        raw=r.read(meta["bytes"]+1)
    if len(raw)!=meta["bytes"] or sha256(raw).hexdigest()!=meta["sha256"]:
        raise ValueError("Private correction digest mismatch")
    return raw
@lru_cache(maxsize=2)
def _bank(year):
    meta=json.loads(INDEX.read_text())[str(year)]
    if meta["name"]!=f"ppki-pk-t{year}-aktiviti3-v1.json" or not 0<meta["bytes"]<=60000:
        raise ValueError("Invalid correction manifest")
    doc=json.loads(_download(meta))
    rows=doc["rows"]
    if doc["edition"]!=FORMAT or doc["year"]!=year or set(rows)!={f"{n:03}" for n in range(1,SIZES[year]+1)}:
        raise ValueError("Correction inventory mismatch")
    for row in rows.values():
        if set(row)!={"source","steps"} or len(row["steps"])!=2 or not all(
            isinstance(t,str) and 10<=len(t)<=230 and not any(c in t for c in "\n\t\r")
            for t in row["steps"]
        ):
            raise ValueError("Invalid correction rows")
    return rows
_retry_after={}
def apply_reviewed(xml, release_id, lesson):
    if type(release_id) is not int or release_id not in SIZES:
        return xml
    if monotonic()<_retry_after.get(release_id,0):
        return xml
    try:
        rows=_bank(release_id)
    except (KeyError,TypeError,ValueError,OSError,RuntimeError):
        _retry_after[release_id]=monotonic()+15
        return xml
    try:
        return apply(xml,rows[lesson])
    except (KeyError,TypeError,ValueError,etree.XMLSyntaxError):
        return xml
