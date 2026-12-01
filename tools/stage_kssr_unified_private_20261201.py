"""Build the full 56-pair KSSR package on a trusted host.
HOLD only. No source, production route or existing object is overwritten.
Never run with upload flags in public CI; do not publish document artifacts.
"""
import argparse,json,os,re,tempfile
from pathlib import Path
from hashlib import sha256
from urllib.request import Request,build_opener
from urllib.error import HTTPError
from web.rpt_kssr_bm_private_storage import _server_settings, NoRedirects
from tools.migrate_rpt_bm_kssr_word_private import private_bucket_ready,_config
from web.rpt_kssr_unified_private_candidate import KEYS,MIME,PREFIX,BUCKET
from tools import kssr_rpt_cover_batch_20261201 as batch
from tools import kssr_rpt_special_20_unified_cover_20261201 as special
from tools import build_english_rpt_merged_week_word_pdf_20261126 as english
from tools import build_kssr_rpt_rtl_native_20261126 as rtl
from tools import build_rpt_math_upper_native_word_20261126 as math
from tools import build_rpt_science_approved_word_20261126 as science
from web.rpt_compact_pdf import RTL_PINS
from rpt_2027.matematik.sk_documents import DIGESTS

def digest(raw):return sha256(raw).hexdigest()
def record(subject,year,word,pdf,audit,source_sha,status,release,files,objects):
    k=f"{subject}:{year}"
    assert k in KEYS and k not in files
    assert re.fullmatch(r"[0-9a-f]{64}",source_sha)
    assert re.fullmatch(r"[0-9a-f]{64}",audit["cover_image_sha256"])
    row={"source_sha256":source_sha,"cover_image_sha256":audit["cover_image_sha256"],"academic_status":status}
    for fmt,path in (("docx",word),("pdf",pdf)):
        blob=path.read_bytes()
        assert 8000<=len(blob)<=25*1024*1024
        assert digest(blob)==audit["word_sha256" if fmt=="docx" else "pdf_sha256"]
        rel=f"{release}/{subject}/tahun_{year}.{fmt}"
        row[fmt]={"path":rel,"sha256":digest(blob),"bytes":len(blob)}
        objects[rel]=path
    files[k]=row

def build(folder,release,subject_filter=None):
    if subject_filter is not None and subject_filter not in {k.split(':')[0] for k in KEYS}:raise ValueError('Unknown subject')
    expected={k for k in KEYS if subject_filter is None or k.split(':')[0]==subject_filter}
    manifest=json.loads((batch.existing.ROOT/"manifest.json").read_text())
    lock=json.loads((batch.existing.ROOT/"original_cover_layout_verified.json").read_text())
    files={};objects={}
    for subject,years in batch.existing.SCOPE.items():
        if subject_filter is not None and subject!=subject_filter:continue
        out=folder/"batch36"/subject;out.mkdir(parents=True)
        for year in years:
            audit=batch.make(subject,year,out,manifest,lock)
            assert audit["profile_qa"]=="PASSED_GENERIC_FULL_LONG_UNICODE_PARTIAL"
            stem=f"RPT_KSSR_SK_{subject}_TAHUN_{year}_2027"
            record(subject,year,out/(stem+".docx"),out/(stem+".pdf"),audit,audit["source_sha256"],"DRAF",release,files,objects)
    scope={"english":range(2,7),"pendidikan_islam":range(2,7),"bahasa_arab":range(2,7),"matematik":range(4,7),"sains":range(5,7)}
    for subject,years in scope.items():
        if subject_filter is not None and subject!=subject_filter:continue
        baseline=folder/"baseline"/subject;baseline.mkdir(parents=True)
        out=folder/"special20"/subject;out.mkdir(parents=True)
        for year in years:
            if subject=="english":
                _,source_sha=english.source_identity(year)
                english.render(year,baseline)
                stem=f"RPT_English_SK_2027_Year_{year}_A_B"
            elif subject in ("pendidikan_islam","bahasa_arab"):
                source_sha=RTL_PINS[f"{subject}:{year}"];rtl.render(subject,year,baseline)
                stem=f"RPT_{subject}_{year}_2027"
            elif subject=="matematik":
                source_sha=DIGESTS[year];math.render(year,baseline)
                stem=f"RPT_MATEMATIK_SK_TAHUN_{year}_2027"
            else:
                source_sha=science.PINS[year];science.render(year,baseline)
                stem=f"RPT_SAINS_SK_TAHUN_{year}_2027"
            word=baseline/(stem+".docx");pdf=baseline/(stem+".pdf")
            audit=special.pair(subject,year,word,pdf,out)
            assert audit["body_unchanged"] and audit["profile_qa"]=="PASSED"
            status="TERSEDIA" if subject in special.APPROVED else "DRAF"
            record(subject,year,out/word.name,out/pdf.name,audit,source_sha,status,release,files,objects)
    assert set(files)==expected and len(objects)==2*len(expected)
    return {"status":"HOLD","year":2027,"groups":["A","B"],"release_id":release,"subject":subject_filter,"files":files},objects

def upload_hold(manifest,objects,opener=None):
    if os.environ.get("CIKGULAJU_KSSR_HOLD_UPLOAD_OK")!="YES" or os.environ.get("CIKGULAJU_KSSR_HOLD_TRUSTED_HOST")!="YES" or os.environ.get("GITHUB_ACTIONS"):
        raise RuntimeError("Trusted host and explicit HOLD upload approval required")
    base,key=_server_settings(_config())
    do=opener or build_opener(NoRedirects()).open
    private_bucket_ready(base,key,do)
    def request(rel,method="GET",data=None,mime="application/octet-stream"):
        headers={"apikey":key,"Cache-Control":"no-store"}
        if not key.startswith("sb_secret_"):headers["Authorization"]="Bearer "+key
        if method=="POST":headers.update({"Content-Type":mime,"x-upsert":"false"})
        path="object/authenticated" if method=="GET" else "object"
        return Request(f"{base}/storage/v1/{path}/{BUCKET}/{PREFIX}/{rel}",headers=headers,data=data,method=method)
    def ensure(rel,blob,mime):
        def check():
            try:
                with do(request(rel),timeout=30) as resp:
                    if resp.status!=200:raise RuntimeError("Private GET failed")
                    got=resp.read(len(blob)+1)
                if got!=blob:raise RuntimeError("Existing HOLD object differs; never overwrite")
                return True
            except HTTPError as e:
                if e.code==404:return False
                raise
        if not check():
            try:
                with do(request(rel,"POST",blob,mime),timeout=60) as resp:
                    if resp.status not in (200,201):raise RuntimeError("Private POST failed")
            except HTTPError as e:
                if e.code not in (400,409):raise
            if not check():raise RuntimeError("Uploaded object missing or differs")
    for rel,path in sorted(objects.items()):
        ensure(rel,path.read_bytes(),MIME[path.suffix[1:]])
    # Manifest last: partial uploads are never represented as a complete set.
    raw=json.dumps(manifest,ensure_ascii=False,sort_keys=True,indent=2).encode()
    ensure(manifest["release_id"]+"/"+(manifest.get("subject") or "all")+"/manifest-HOLD.json",raw,"application/json")
    return digest(raw)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--release-id",required=True)
    p.add_argument("--upload-hold",action="store_true")
    p.add_argument("--subject",choices=sorted({k.split(":")[0] for k in KEYS}),help="Generate only one complete subject; default all 56 pairs")
    a=p.parse_args()
    if not re.fullmatch(r"[a-z0-9-]{8,64}",a.release_id):p.error("Invalid release ID")
    if a.upload_hold and (os.environ.get("CIKGULAJU_KSSR_HOLD_UPLOAD_OK")!="YES" or os.environ.get("CIKGULAJU_KSSR_HOLD_TRUSTED_HOST")!="YES" or os.environ.get("GITHUB_ACTIONS")):p.error("Upload approval missing")
    with tempfile.TemporaryDirectory() as tmp:
        m,objects=build(Path(tmp),a.release_id,a.subject)
        print(f"HOLD LOCAL VERIFIED: {len(m['files'])} pairs, {len(objects)} documents",flush=True)
        if a.upload_hold:
            digest_value=upload_hold(m,objects)
            print(f"HOLD PRIVATE VERIFIED: {len(objects)} objects, manifest SHA256="+digest_value,flush=True)
    # No active manifest or release flag created, even after successful upload.
if __name__=="__main__":main()
