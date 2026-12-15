"""Private immutable textbook-based English Year 1 V2 delivery; never replace V1."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zipfile import ZipFile
from pathlib import Path
import json
import os
import re

FLAG = "CIKGULAJU_KP2027_ENGLISH_Y1_V2_ENABLED"
LABEL = "V2 (Text Book Based)"
DIGEST = "7551991cee13bcbcb3e8b8f91412d9bc293f36355e5094af6182bf6e6854a053"
ARCHIVE_BYTES = 10578885
PART_BYTES = [1050000] * 10 + [78885]
TABLE = "kp2027_english_v2_private_archive_parts"
EXPECTED = tuple(range(1,151))
HOST = "https://soxakntcanbycjoygrcx.supabase.co"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def normalized(value):
    return " ".join(str(value).split())

def contains_pdf_field(pdf_text, expected):
    """Accept an existing hyphen when PDF layout wraps the compound word."""
    wanted = normalized(expected)
    return (wanted in normalized(pdf_text)
            or ("-" in wanted and wanted in normalized(
                re.sub(r"(?<=\w)-[^\S\r\n]*\r?\n[^\S\r\n]*(?=\w)", "-", pdf_text))))


def assemble(parts):
    if not isinstance(parts,list) or len(parts)!=len(PART_BYTES):
        raise ValueError("Archive incomplete")
    raw=[]
    for n,(row,size) in enumerate(zip(parts,PART_BYTES),1):
        if not isinstance(row,dict) or row.get("part_no")!=n:
            raise ValueError("Archive ordering")
        value=row.get("payload")
        if not isinstance(value,str) or len(value)!=2+2*size or not value.startswith("\\x"):
            raise ValueError("Archive encoding")
        raw.append(bytes.fromhex(value[2:]))
    joined=b"".join(raw)
    if len(joined)!=ARCHIVE_BYTES or sha256(joined).hexdigest()!=DIGEST:
        raise ValueError("Archive integrity")
    return joined

def fetch_archive(url,key,opener=None):
    if url.rstrip("/")!=HOST or not isinstance(key,str) or len(key)<30 or key.startswith("sb_publishable_"):
        raise ValueError("Private server configuration required")
    headers={"apikey":key,"Accept":"application/json"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"]="Bearer "+key
    query=urlencode({"select":"part_no,payload","archive_sha256":"eq."+DIGEST,
                     "order":"part_no.asc","limit":"12"})
    req=Request(HOST+"/rest/v1/"+TABLE+"?"+query,headers=headers)
    call=opener or build_opener(NoRedirect()).open
    cap=2*ARCHIVE_BYTES+12000
    with call(req,timeout=25) as response:
        if response.status!=200:
            raise ValueError("Private archive unavailable")
        result=response.read(cap+1)
    if len(result)>cap:
        raise ValueError("Oversized archive response")
    return assemble(json.loads(result))

def verify_member(z,row,fmt):
    name=("Word" if fmt=="word" else "PDF")+"/BI_SK_T1_KP2027_V2_L%03d."%row["lesson"]+("docx" if fmt=="word" else "pdf")
    if row[fmt]!=name:
        raise ValueError("Member identity")
    info=z.getinfo(name)
    if not 0<info.file_size<=500000:
        raise ValueError("Member size")
    raw=z.read(name)
    if sha256(raw).hexdigest()!=row["sha256_"+fmt]:
        raise ValueError("Member digest")
    if not raw.startswith(b"PK\x03\x04" if fmt=="word" else b"%PDF-"):
        raise ValueError("Member signature")
    return raw

def validate_archive(raw,standards):
    from docx import Document
    import fitz
    if len(raw)!=ARCHIVE_BYTES or sha256(raw).hexdigest()!=DIGEST:
        raise ValueError("Unpinned archive")
    with ZipFile(BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)!=308 or len(set(names))!=len(names):
            raise ValueError("Unexpected inventory")
        rows=json.loads(z.read("manifest.json"))
        if not isinstance(rows,list) or tuple(r["lesson"] for r in rows)!=EXPECTED:
            raise ValueError("Invalid lesson numbering")
        covered=set()
        for row in rows:
            if (row["version"]!=LABEL or row["status"]!="PRA-READY"
                or not 1<=row["unit"]<=10 or not 0<len(row["title"])<=150
                or not 0<len(row["unit_name"])<=100):
                raise ValueError("Invalid metadata")
            s=standards[row["learning_standard"]]
            if row["content_standard"]!=s["content_topic_code"]:
                raise ValueError("DK code mismatch")
            w=verify_member(z,row,"word")
            p=verify_member(z,row,"pdf")
            d=Document(BytesIO(w))
            if tuple(len(t.rows) for t in d.tables)!=(1,9,4,2):
                raise ValueError("RPH layout")
            cs=normalized(row["content_standard"]+" "+s["content_topic"])
            ls=normalized(row["learning_standard"]+" "+s["statement"])
            if normalized(d.tables[1].cell(0,1).text)!=cs or normalized(d.tables[1].cell(1,1).text)!=ls:
                raise ValueError("DK full-text mismatch")
            if d.tables[-1].cell(1,0).text!="Reflection" or d.tables[-1].cell(1,1).text!=row["reflection"]:
                raise ValueError("Reflection mismatch")
            if "____" not in row["reflection"]:
                raise ValueError("Missing pupil counts")
            fields=d.tables[0].cell(0,1).paragraphs
            if tuple(x.text.split("\t")[0] for x in fields)!=("Class","Date","Time","Number of Pupils"):
                raise ValueError("Teacher panel mismatch")
            with fitz.open(stream=p,filetype="pdf") as pdf:
                if len(pdf)!=1 or abs(pdf[0].rect.width-595.28)>2 or abs(pdf[0].rect.height-841.89)>2:
                    raise ValueError("Source not one A4")
                content=normalized(pdf[0].get_text())
                if ls not in content or normalized(row["reflection"]) not in content:
                    raise ValueError("Source PDF parity")
            covered.add(row["learning_standard"])
        if covered!=set(standards):
            raise ValueError("DK coverage mismatch")
        return {r["lesson"]:r for r in rows}

@lru_cache(maxsize=1)
def load_private(url,key):
    from web.kp2027_english_y1_rph_web import read_locked,MAPPING_BLOB
    mapping=read_locked("kp2027_rpt_t1_bahasa_inggeris_sk_20261130.json",MAPPING_BLOB)
    raw=fetch_archive(url,key)
    return raw,validate_archive(raw,mapping["standards"])

def inventory(config):
    return load_private(config["supabase_url"],config["supabase_key"])[1]

# Derived from the verified private release. Only the already-visible menu fields are stored.
CATALOGUE_SHA256 = "bbf7c5c4ef46d2b32f6efdb470dc1ce63d8d222a0e0e6147f239942fc77e5719"
SOURCE_MANIFEST_SHA256 = "47002a62efd303a4d96a804976329e0c391932ce84276f1a0b572a2c74ff585d"

@lru_cache(maxsize=1)
def _read_catalogue():
    raw = Path(__file__).with_name("kp2027_english_y1_v2_menu.json").read_bytes()
    if len(raw) > 25000 or sha256(raw).hexdigest() != CATALOGUE_SHA256:
        raise ValueError("Unpinned English textbook catalogue")
    index = json.loads(raw)
    if (set(index) != {"archive_sha256", "source_manifest_sha256", "items"}
            or index["archive_sha256"] != DIGEST
            or index["source_manifest_sha256"] != SOURCE_MANIFEST_SHA256):
        raise ValueError("Wrong English textbook release")
    items = index["items"]
    if (not isinstance(items, list) or tuple(x["no"] for x in items) != EXPECTED
            or any(set(x) != {"no", "unit", "tajuk", "sp"} or type(x["no"]) is not int
                   or any(not isinstance(x[f], str) or not 0 < len(x[f]) <= 160
                          for f in ("unit", "tajuk", "sp")) for x in items)):
        raise ValueError("English textbook catalogue incomplete")
    return items

def _verify_catalogue_parts(url, key, opener=None):
    if url.rstrip("/") != HOST or not isinstance(key, str) or len(key) < 30 or key.startswith("sb_publishable_"):
        raise ValueError("Private server configuration required")
    headers = {"apikey": key, "Accept": "application/json"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    # One indexed metadata query; never pull payload bytes for browsing PdP.
    query = urlencode({"select": "part_no,archive_sha256", "archive_sha256": "eq." + DIGEST,
                       "order": "part_no.asc", "limit": str(len(PART_BYTES) + 1)})
    req = Request(HOST + "/rest/v1/" + TABLE + "?" + query, headers=headers)
    call = opener or build_opener(NoRedirect()).open
    with call(req, timeout=8) as response:
        if response.status != 200:
            raise ValueError("Private archive unavailable")
        raw = response.read(2049)
    if len(raw) > 2048:
        raise ValueError("Invalid archive part metadata")
    rows = json.loads(raw)
    if (not isinstance(rows, list) or len(rows) != len(PART_BYTES)
            or any(not isinstance(row, dict) or type(row.get("part_no")) is not int
                   or row["part_no"] != n or row.get("archive_sha256") != DIGEST
                   for n, row in enumerate(rows, 1))):
        raise ValueError("Incomplete English textbook release")

def catalogue(config):
    items = _read_catalogue()
    _verify_catalogue_parts(config["supabase_url"], config["supabase_key"])
    return items

def public_items(rows):
    return [{"no":n,"unit":f"Unit {r['unit']}: {r['unit_name']}",
             "tajuk":r["title"],"sp":r["learning_standard"]}
            for n,r in sorted(rows.items())]

def personalize(word,row,fields):
    from docx import Document
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields
    from docx.shared import Pt
    parsed=parse_teacher_fields(fields)
    d=Document(BytesIO(word))
    header=d.tables[0].cell(0,1).paragraphs
    for paragraph,label,value in zip(header,("Class","Date","Time","Number of Pupils"),
            (parsed["Kelas:"],parsed["Tarikh:"],parsed["Masa:"],parsed["Bil. Murid:"])):
        runs=paragraph.runs
        matches=[i for i,run in enumerate(runs) if run.text==label+"\t"]
        if len(matches)!=1 or matches[0]!=len(runs)-2 or not all(not run.text for run in runs[:matches[0]]) or set(runs[-1].text)-{"_"}:
            raise ValueError("Unexpected teacher field")
        runs[-1].text=value
    topic=d.tables[0].cell(0,0).paragraphs[2]
    if not topic.text.startswith("Topic\t"):
        raise ValueError("Unexpected topic")
    topic.runs[0].text=f"Topic\tUnit {row['unit']}: {row['unit_name']} — {row['title']}"
    for old in topic.runs[1:]:
        old.text=""
    ref=d.tables[-1].cell(1,1).paragraphs[0]
    if ref.text!=row["reflection"] or len(ref.runs)!=1:
        raise ValueError("Unexpected reflection")
    if parsed["_reflection_mode"]=="manual":
        ref.runs[0].text=parsed["_reflection"]
    ref.runs[0].font.size=Pt(9)
    out=BytesIO()
    d.save(out)
    expected=[d.tables[1].cell(0,1).text,d.tables[1].cell(1,1).text,
              d.tables[1].cell(3,1).text,ref.text,row["title"],
              *[parsed[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:")]]
    return out.getvalue(),expected

def _prepare_word(number,fields,config):
    if type(number) is not int or number not in EXPECTED:
        raise ValueError("Invalid V2 lesson")
    raw,rows=load_private(config["supabase_url"],config["supabase_key"])
    row=rows[number]
    with ZipFile(BytesIO(raw)) as z:
        original=verify_member(z,row,"word")
        word,expected=personalize(original,row,fields)
    from web.kp27_review_overlay import LESSONS, approved_spec, apply_overlay
    reviewed_spec=approved_spec(config,number,row["reflection"]) if number in LESSONS else None
    if reviewed_spec is not None:
        from web.kp2027_pilot_teacher_fields import parse_teacher_fields
        mode=parse_teacher_fields(fields)["_reflection_mode"]
        word,additions=apply_overlay(word,original,number,reviewed_spec,mode)
        if mode=="auto":
            expected.remove(reviewed_spec["prior_reflection"])
        expected.extend(additions)
    if number not in LESSONS:
        from web.kp2027_english_sk_book_individual import approved_revision, apply_revision
        latest = approved_revision(config, number)
        word, additions = apply_revision(word, row["sha256_word"], latest)
        expected.extend(additions)
    if os.getenv("CIKGULAJU_RPH_BLACK_TYPE_KP2027_BI_BOOK") == "1":
        from web.rph_black_type import normalize_word_master
        word = normalize_word_master(word)
    if os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_EN_SK_BOOK") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.25)
    from web.rph_subject_palette import recolor_rph
    word = recolor_rph(word, "ENGLISH", ("E8F0F8", "E4F0F6"))
    # Format the final approved Word, not the original before an overlay.
    # PDF checks use the final reflection text; manual reflection stays intact.
    from web.english_sk_book_house_header import align_book_delivery
    from web.kp2027_pilot_teacher_fields import parse_teacher_fields
    auto = parse_teacher_fields(fields)["_reflection_mode"] == "auto"
    word, change = align_book_delivery(word, automatic=auto)
    if change is not None:
        old, new = change
        expected = [value for value in expected if normalized(value) != normalized(old)]
        expected.append(new)
    return word,expected


def render_word(number,fields,config):
    """Return the same verified, personalised master without a remote PDF job."""
    word,_=_prepare_word(number,fields,config)
    return word


def render_pair(number,fields,config,converter=None):
    from web import rpt_word_master_remote
    import fitz
    word,expected=_prepare_word(number,fields,config)
    pdf=(converter or rpt_word_master_remote.convert)(word,1,timeout=22)
    with fitz.open(stream=pdf,filetype="pdf") as doc:
        if len(doc)!=1 or abs(doc[0].rect.width-595.28)>2 or abs(doc[0].rect.height-841.89)>2:
            raise ValueError("Personalized RPH not one A4")
        content=doc[0].get_text()
        for value in expected:
            if value and not contains_pdf_field(content,value):
                raise ValueError("Personalized PDF text parity")
        for block in doc[0].get_text("blocks"):
            if block[0]<5 or block[1]<5 or block[2]>doc[0].rect.width-5 or block[3]>doc[0].rect.height-5:
                raise ValueError("Text outside safe bounds")
    return word,pdf

