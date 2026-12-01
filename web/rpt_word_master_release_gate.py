"""Opt-in exact per-year Word-first release gate. Legacy RPTs untouched."""
import os,json,shutil
from web import rpt_word_master_remote as remote
from pathlib import Path
from web import rpt_kssr_unified_private_candidate as private
def ready():
    # Explicit runtime verification is mandatory in addition to executable.
    return os.environ.get("CIKGULAJU_WORD_MASTER_RUNTIME_VERIFIED")=="1" and bool(shutil.which("libreoffice") or shutil.which("soffice") or remote.configured())
def entry(subject,year,source_sha,academic_status,root):
    if not ready():return None
    key=f"{subject}:{year}"
    try:
        pins=json.loads(os.environ.get("CIKGULAJU_WORD_MASTER_YEAR_PINS","{}"))
        pin=pins.get(key)
        if not private.valid_sha(pin):return None
        if subject not in private.SCOPE or type(year) is not int or year not in private.SCOPE[subject]:return None
        folder=Path(root)/"kssr_unified_private_2027"
        raw=None
        for path in (folder/f"word_master_{subject}.json",folder/"word_master_20.json"):
            if not path.is_file() or path.is_symlink() or path.stat().st_size>512000:continue
            candidate=path.read_bytes()
            if private.digest(candidate)==pin:
                raw=candidate;break
        if raw is None:return None
        m=json.loads(raw)
        if m["status"]!="RELEASE_VERIFIED" or m["year"]!=2027 or m["groups"]!=["A","B"]:return None
        if m["release_id"] not in ("word-master-20-20261201","word-master-16-20261201","word-master-36-20261201"):return None
        e=m["files"][key]
        if e["source_sha256"]!=source_sha or e["academic_status"]!=academic_status:return None
        if e["pdf_derivation"]!="direct-word-render" or e["master_docx_sha256"]!=e["docx"]["sha256"]:return None
        if not private.valid_sha(e["cover_image_sha256"]) or type(e["pages"]) is not int or not 1<=e["pages"]<=250:return None
        for fmt in private.MIME:
            f=e[fmt]
            if f["path"]!=f'{e.get("release_id",m["release_id"])}/{subject}/tahun_{year}.{fmt}' or not private.valid_sha(f["sha256"]) or type(f["bytes"]) is not int or not 8000<=f["bytes"]<=25*1024*1024:return None
        return e
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return None
def output(e,fmt,account,config,identity):
    from web.kp2027_year1_rpt_personalize import _identity_fields
    from web.rpt_word_master_candidate_20261201 import personalize_word,convert_word_to_pdf
    fields=_identity_fields(identity)
    if fmt=="pdf" and not any(fields):return private.fetch_entry(e,"pdf",account,config)[0]
    word=private.fetch_entry(e,"docx",account,config)[0]
    updated=personalize_word(word,identity,e["cover_image_sha256"])
    if fmt=="docx":return updated
    if remote.configured():return remote.convert(updated,e["pages"])
    return convert_word_to_pdf(updated,e["pages"])
