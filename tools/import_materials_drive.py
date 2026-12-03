"""Fetch an explicitly pinned private Drive ZIP and pass it to the universal importer.
Requires an authorized read-only Drive access token in the server environment;
never use a public link, log credentials or alter sharing.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener, HTTPRedirectHandler
from tools.import_materials_zip import unpack, MAX_TOTAL
from tools.import_materials_universal import run, PrivateStorage
from tools.publish_materials_universal import publish
from web.universal_material_catalog_store import CatalogStore

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def fetch(file_id,size,digest,token,destination):
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,200}",file_id):
        raise ValueError("Invalid Drive file ID")
    if type(size) is not int or not 0 < size <= MAX_TOTAL or not re.fullmatch(r"[0-9a-f]{64}",digest):
        raise ValueError("Invalid source lock")
    if not token or any(c.isspace() for c in token):
        raise ValueError("Authorized Drive token required")
    req=Request("https://www.googleapis.com/drive/v3/files/"+file_id+"?alt=media&supportsAllDrives=true",
                headers={"Authorization":"Bearer "+token})
    h=hashlib.sha256()
    count=0
    with build_opener(NoRedirect()).open(req,timeout=90) as stream, destination.open("xb") as out:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            count+=len(chunk)
            if count>size:
                raise ValueError("Drive source exceeds locked size")
            h.update(chunk)
            out.write(chunk)
    if count!=size or h.hexdigest()!=digest:
        raise ValueError("Drive source lock mismatch")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--upload",action="store_true")
    mode.add_argument("--publish",action="store_true")
    a=p.parse_args()
    try:
        data=json.loads(a.manifest.read_text(encoding="utf-8"))
        with TemporaryDirectory(prefix="private-drive-import-") as td:
            root=Path(td)
            archive=root/"source.zip"
            fetch(data["drive_file_id"],data["archive_size"],data["archive_sha256"],
                  os.environ.get("CIKGULAJU_DRIVE_READ_TOKEN",""),archive)
            local,held=unpack(archive,a.manifest,root)
            if not json.loads(local.read_text())["items"]:
                raise ValueError("No valid members")
            if a.publish or a.upload:
                secret=os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
                storage=PrivateStorage(secret)
                failed=publish(local,storage,CatalogStore(secret)) if a.publish else run(local,storage)
            else:
                failed=run(local)
            return 1 if held or failed else 0
    except Exception as exc:
        print(json.dumps({"status":"held","error_type":type(exc).__name__}),flush=True)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
