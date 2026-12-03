"""Stage immutable material versions in private Storage. No publication or DB changes.
Run in an authorized server environment, with an explicit local JSON manifest.
Manifest: {"items":[{"key":"kssr/sk/2/matematik/MT2-PDP-001/rph/word",
"file":"relative.docx","sha256":"...","size":123}]}
Default is dry-run. --upload stages verified bytes, never changes active pointers.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler

BASE = "https://soxakntcanbycjoygrcx.supabase.co"
BUCKET = "cikgulaju-materials"
PREFIX = "materials-universal/v1"
TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
MIME = {"word": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "pdf": "application/pdf", "zip": "application/zip", "json": "application/json",
        "mp3": "audio/mpeg", "png": "image/png", "jpg": "image/jpeg"}
MAX_SIZE = 50 * 1024 * 1024

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def prepare(root, item):
    parts = item["key"].split("/")
    if len(parts) != 7 or not all(TOKEN.fullmatch(p) for p in parts):
        raise ValueError("Invalid material identity")
    if parts[-1] not in MIME:
        raise ValueError("Unsupported format")
    digest = item["sha256"]
    size = item["size"]
    if not DIGEST.fullmatch(digest) or type(size) is not int or not 0 < size <= MAX_SIZE:
        raise ValueError("Invalid source checksum or size")
    path = (root / item["file"]).resolve()
    if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size != size:
        raise ValueError("Invalid source file")
    raw = path.read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Source mismatch")
    key = "/".join((PREFIX, *parts, digest))
    return key, raw, MIME[parts[-1]]

class PrivateStorage:
    def __init__(self, secret):
        if len(secret) < 30 or secret.startswith("sb_publishable_"):
            raise ValueError("Server credential required")
        self.headers = {"apikey": secret}
        if not secret.startswith("sb_secret_"):
            self.headers["Authorization"] = "Bearer " + secret
        self.opener = build_opener(NoRedirect())
        bucket = json.loads(self.request("/storage/v1/bucket/" + BUCKET))
        if bucket.get("id") != BUCKET or bucket.get("public") is not False:
            raise ValueError("Private bucket required")

    def request(self, path, method="GET", data=None, mime=None, limit=MAX_SIZE):
        headers = dict(self.headers)
        if mime:
            headers.update({"Content-Type": mime, "x-upsert": "false"})
        with self.opener.open(Request(BASE + path, data=data, headers=headers, method=method), timeout=90) as response:
            result = response.read(limit + 1)
            if len(result) > limit:
                raise ValueError("Unexpected response size")
            return result

    def stage(self, key, raw, mime):
        path = "/storage/v1/object/" + BUCKET + "/" + quote(key, safe="/")
        read_path = path.replace("/object/", "/object/authenticated/", 1)
        try:
            existing = self.request(read_path, limit=len(raw))
        except HTTPError as exc:
            if exc.code not in (400, 404):
                raise
            # Storage may report missing objects as 400; POST is create-only,
            # and exact authenticated readback remains mandatory.
        else:
            if existing != raw:
                raise ValueError("Existing immutable object mismatch")
            return "unchanged"
        try:
            self.request(path, "POST", raw, mime)
        except HTTPError as exc:
            if exc.code not in (400, 409):
                raise
            # A concurrent import may have created the identical object.
        if self.request(read_path, limit=len(raw)) != raw:
            raise ValueError("Storage readback mismatch")
        return "staged"

def run(manifest, storage=None):
    root = manifest.resolve().parent
    items = json.loads(manifest.read_text(encoding="utf-8"))["items"]
    if not isinstance(items, list) or not items:
        raise ValueError("Empty manifest")
    keys = [item["key"] for item in items]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate material identities")
    failed = 0
    for item in items:
        try:
            key, raw, mime = prepare(root, item)
            status = storage.stage(key, raw, mime) if storage else "validated"
            print(json.dumps({"key": item["key"], "version": item["sha256"], "status": status}), flush=True)
        except Exception as exc:
            failed += 1
            print(json.dumps({"key": item["key"], "status": "failed", "error_type": type(exc).__name__}), flush=True)
    return failed

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    storage = PrivateStorage(os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")) if args.upload else None
    raise SystemExit(1 if run(args.manifest, storage) else 0)

if __name__ == "__main__":
    main()
