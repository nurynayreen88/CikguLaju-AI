"""Reuse an already stored immutable source ZIP; no reupload of source archive.
The explicit manifest pins both the archive and every member. Only the server
can access the private bucket. Default is verification; --upload stages members.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import quote
from tools.import_materials_universal import PrivateStorage,run
from tools.import_materials_zip import unpack
from tools.publish_materials_universal import publish
from web.universal_material_catalog_store import CatalogStore

def source_archive(storage, source_path, size, digest, destination):
    if not re.fullmatch(r"[A-Za-z0-9_./-]+",source_path) or any(
        p in ("",".","..") for p in source_path.split("/")):
        raise ValueError("Invalid private source path")
    if type(size) is not int or not 0<size<=50*1024*1024 or not re.fullmatch(r"[a-f0-9]{64}",digest):
        raise ValueError("Invalid source lock")
    raw=storage.request("/storage/v1/object/authenticated/cikgulaju-materials/"+quote(source_path,safe="/"),limit=size)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("Private source checksum mismatch")
    destination.write_bytes(raw)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--source-path",required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--upload",action="store_true")
    mode.add_argument("--publish",action="store_true")
    a=p.parse_args()
    try:
        data=json.loads(a.manifest.read_text(encoding="utf-8"))
        secret=os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
        storage=PrivateStorage(secret)
        with TemporaryDirectory(prefix="private-source-import-") as td:
            root=Path(td)
            archive=root/"source.zip"
            source_archive(storage,a.source_path,data["archive_size"],data["archive_sha256"],archive)
            local,held=unpack(archive,a.manifest,root)
            if not json.loads(local.read_text())["items"]:
                raise ValueError("No valid members")
            failed=publish(local,storage,CatalogStore(secret)) if a.publish else run(local,storage if a.upload else None)
            return 1 if failed or held else 0
    except Exception as exc:
        print(json.dumps({"status":"held","error_type":type(exc).__name__}),flush=True)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
