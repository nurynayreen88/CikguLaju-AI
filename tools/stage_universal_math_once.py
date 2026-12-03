"""One bounded, resumable migration of the six locked Mathematics archives.
Default is local verification; server startup requires two explicit flags.
Staging never activates catalog pointers, changes sharing or touches legacy routes.
The only missing source is an already link-accessible Drive archive.
"""
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.parse import urlencode,urlparse
from zipfile import ZipFile
from tools.import_materials_private_archive import source_archive
from tools.import_materials_universal import PrivateStorage,run

ROOT=Path(__file__).resolve().parents[1]
PREFIX="rph-premium/matematik-sk/20261202/"
PLAN=((2,111,"rph"),(3,111,"rph"),(4,117,"rph"),(5,117,"rph"),(6,117,"rph"),(0,222,"rph_5p"))

class GoogleOnly(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        p=urlparse(newurl)
        if p.scheme!="https" or p.username or p.password or p.port not in (None,443) or not (
            p.hostname in ("drive.google.com","drive.usercontent.google.com") or
            (p.hostname or "").endswith(".googleusercontent.com")):
            raise ValueError("Unexpected Drive redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def missing_source(spec,dest,storage):
    # This is a pinned source already shared by its owner. Never change permissions.
    query=urlencode({"id":spec["id"],"export":"download","confirm":"t"})
    req=Request("https://drive.usercontent.google.com/download?"+query)
    with build_opener(GoogleOnly()).open(req,timeout=60) as response:
        raw=response.read(spec["size"]+1)
    if len(raw)!=spec["size"] or hashlib.sha256(raw).hexdigest()!=spec["sha256"]:
        raise ValueError("Source mismatch")
    dest.write_bytes(raw)
    # Stage only the locked ZIP in the new immutable namespace, not a legacy object.
    storage.stage("materials-universal/source-archives/"+spec["sha256"]+".zip",raw,"application/zip")

def manifest_for(archive,spec,year,count,kind,folder):
    entries=[]
    with ZipFile(archive) as z:
        if len(z.namelist())!=len(set(z.namelist())):
            raise ValueError("Duplicate ZIP member")
        years=(2,3) if year==0 else (year,)
        expected=set()
        for y in years:
            for n in range(1,(111 if year==0 else count)+1):
                lesson=f"MT{y}-PDP-{n:03d}" if y<=3 else f"SK27-MATH-Y{y}-L{n:03d}"
                for fmt,sub,ext in (("word","Word","docx"),("pdf","PDF","pdf")):
                    if year==0:
                        member=f"Tahun_{y}/{sub}/Matematik_SK_T{y}_5P_{n:03d}.{ext}"
                    elif y<=3:
                        member=f"{sub}/Y{y}_{n:03d}.{ext}"
                    else:
                        member=f"{sub}/{lesson}.{ext}"
                    expected.add(member)
                    info=z.getinfo(member)
                    if not 0<info.file_size<=50*1024*1024:
                        raise ValueError("Member size invalid")
                    raw=z.read(info)
                    name=f"asset-{len(entries):05d}"
                    (folder/name).write_bytes(raw)
                    entries.append({"key":f"kssr/sk/{y}/matematik/{lesson}/{kind}/{fmt}",
                        "file":name,"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                        "approved":False,"release_id":spec["sha256"]})
        actual={n for n in z.namelist() if n.endswith((".docx",".pdf"))}
        if actual!=expected or len(entries)!=count*2:
            raise ValueError("Unexpected document inventory")
    path=folder/"manifest.json"
    path.write_text(json.dumps({"items":entries}),encoding="utf-8")
    return path

def stage():
    secret=os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
    storage=PrivateStorage(secret)
    sources=json.loads((ROOT/"config/universal_math_drive_sources_20261203.json").read_text())["sources"]
    if len(sources)!=len(PLAN):
        raise ValueError("Unexpected source plan")
    total=0
    for spec,(year,count,kind) in zip(sources,PLAN):
        try:
            with TemporaryDirectory(prefix="math-private-stage-") as td:
                root=Path(td)
                archive=root/"source.zip"
                if year==2:
                    try:
                        source_archive(storage,"materials-universal/source-archives/"+spec["sha256"]+".zip",
                                       spec["size"],spec["sha256"],archive)
                    except Exception:
                        missing_source(spec,archive,storage)
                else:
                    name="tahun-2-3.zip" if year==0 else f"tahun-{year}.zip"
                    source_archive(storage,PREFIX+name,spec["size"],spec["sha256"],archive)
                m=manifest_for(archive,spec,year,count,kind,root)
                failed=run(m,storage)
                total+=count*2-failed
                print(f"UNIVERSAL_MATH_STAGE year={year} verified={count*2-failed} held={failed}",flush=True)
        except Exception as exc:
            print(f"UNIVERSAL_MATH_STAGE_HELD year={year} type={type(exc).__name__}",flush=True)
    print(f"UNIVERSAL_MATH_STAGE_TOTAL verified={total} expected=1590",flush=True)
    return total

def stage_only_when_approved():
    if os.getenv("CIKGULAJU_UNIVERSAL_MATH_STAGE")!="1" or os.getenv("CIKGULAJU_UNIVERSAL_MATH_STAGE_APPROVED")!="YES":
        return 0
    try:
        return stage()
    except Exception as exc:
        print("UNIVERSAL_MATH_STAGE_UNAVAILABLE",type(exc).__name__,flush=True)
        return 0
