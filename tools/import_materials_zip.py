"""Import a manifest-pinned ZIP without extracting unlisted files.
The ZIP may be downloaded from the owner's private Drive using an authorized
client first. No public sharing, no credential embedded in the manifest.
Run python -m tools.import_materials_zip --archive FILE --manifest FILE
Add --publish only for explicitly approved manifests.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from tools.import_materials_universal import MAX_SIZE, run, PrivateStorage
from tools.publish_materials_universal import publish
from web.universal_material_catalog import identity
from web.universal_material_catalog_store import CatalogStore

MAX_TOTAL = 1024 * 1024 * 1024

def unpack(archive, manifest, folder):
    folder = folder.resolve()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if type(data.get("archive_size")) is not int or not 0 < data["archive_size"] <= MAX_TOTAL:
        raise ValueError("Invalid archive size")
    if archive.stat().st_size != data["archive_size"]:
        raise ValueError("Archive size mismatch")
    with archive.open("rb") as f:
        if sha256_stream(f) != data["archive_sha256"]:
            raise ValueError("Archive hash mismatch")
    entries = data["items"]
    if not isinstance(entries, list) or not entries or len(entries)>10000:
        raise ValueError("Invalid inventory")
    keys = [identity(e["key"]) for e in entries]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate material identity")
    if any(type(e.get("size")) is not int or not 0 < e["size"] <= MAX_SIZE for e in entries):
        raise ValueError("Invalid member size")
    if sum(e["size"] for e in entries) > MAX_TOTAL:
        raise ValueError("Archive exceeds import budget")
    output = []
    failures = []
    with ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive member")
        for i, e in enumerate(entries):
            try:
                member = e["member"]
                p = PurePosixPath(member)
                if p.is_absolute() or ".." in p.parts or "\\" in member:
                    raise ValueError("Unsafe member path")
                info = z.getinfo(member)
                if info.is_dir() or info.file_size != e["size"]:
                    raise ValueError("Wrong member size")
                with z.open(info) as stream:
                    raw = stream.read(e["size"] + 1)
                if len(raw) != e["size"] or sha256(raw).hexdigest() != e["sha256"]:
                    raise ValueError("Member checksum mismatch")
                target = folder / ("asset-%06d" % i)
                target.write_bytes(raw)
                output.append(dict(e, file=target.name))
            except Exception as exc:
                failures.append(e["key"])
                print(json.dumps({"key":e["key"],"status":"held","error_type":type(exc).__name__}),flush=True)
    # Do not publish one half of a pair if extraction of the other half failed.
    blocked = {k.rsplit("/",1)[0] for k in failures if k.split("/")[5] in {"rph","rph_5p","rpt"}}
    output = [e for e in output if e["key"].rsplit("/",1)[0] not in blocked]
    target = folder / "manifest.json"
    target.write_text(json.dumps({"items":output}),encoding="utf-8")
    return target, len(entries)-len(output)

def sha256_stream(stream):
    h=sha256()
    for chunk in iter(lambda:stream.read(1024*1024),b""):
        h.update(chunk)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--upload",action="store_true")
    mode.add_argument("--publish",action="store_true")
    a=p.parse_args()
    with TemporaryDirectory(prefix="material-import-") as tmp:
        local,held=unpack(a.archive,a.manifest,Path(tmp))
        if not json.loads(local.read_text())["items"]:
            raise SystemExit(1)
        if a.publish or a.upload:
            secret=os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
            storage=PrivateStorage(secret)
            failed=publish(local,storage,CatalogStore(secret)) if a.publish else run(local,storage)
        else:
            failed=run(local)
        raise SystemExit(1 if held or failed else 0)

if __name__=="__main__":
    main()
