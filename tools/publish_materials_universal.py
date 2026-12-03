"""Explicit release of verified local manifest items; never changes legacy routes.
Run: python -m tools.publish_materials_universal --manifest /private/manifest.json --publish
Manifest entries require approved=true and expected_active_sha256 (null for new).
A conflicting same-identity release is held rather than silently overwritten.
RPH Word/PDF are activated as pairs, with matching release_id.
"""
import argparse
import json
import os
from pathlib import Path
from collections import defaultdict
from tools.import_materials_universal import prepare, PrivateStorage
from web.universal_material_catalog import activate, identity
from web.universal_material_catalog_store import CatalogStore, CatalogConflict

PAIRED = {"rph", "rph_5p", "rpt"}

def publish(manifest, storage, store):
    items = json.loads(manifest.read_text(encoding="utf-8"))["items"]
    if not isinstance(items, list) or not items:
        raise ValueError("Empty manifest")
    keys = [identity(item["key"]) for item in items]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate identity")
    groups = defaultdict(list)
    for item in items:
        parts = item["key"].split("/")
        group = "/".join(parts[:-1]) if parts[5] in PAIRED else item["key"]
        groups[group].append(item)
    ready = []
    held = 0
    root = manifest.resolve().parent
    for group, entries in groups.items():
        try:
            if any(e.get("approved") is not True or "expected_active_sha256" not in e for e in entries):
                raise ValueError("Explicit approval and previous version required")
            if entries[0]["key"].split("/")[5] in PAIRED:
                if ({e["key"].split("/")[-1] for e in entries} != {"word", "pdf"}
                        or len(entries) != 2 or not entries[0].get("release_id")
                        or any(e.get("release_id") != entries[0]["release_id"] for e in entries)):
                    raise ValueError("Matching Word/PDF pair required")
            for e in entries:
                key, raw, mime = prepare(root, e)
                storage.stage(key, raw, mime)
            ready.append(entries)
        except Exception as exc:
            held += len(entries)
            print(json.dumps({"group": group, "status": "held", "error_type": type(exc).__name__}), flush=True)
    for attempt in range(3):
        current = store.load()
        candidates = []
        conflicting = []
        for entries in ready:
            def matches(e):
                active = current["items"].get(e["key"], {}).get("active", {})
                return active.get("sha256") in (e["expected_active_sha256"], e["sha256"])
            if all(matches(e) for e in entries):
                candidates.extend(dict(e, storage_verified=True) for e in entries)
            else:
                conflicting.extend(e["key"] for e in entries)
        updated, report = activate(current, candidates, current["revision"])
        if updated["revision"] != current["revision"]:
            try:
                store.save(updated, current["revision"])
            except CatalogConflict:
                if attempt == 2:
                    raise
                continue
        for entry in report:
            print(json.dumps(entry), flush=True)
        for key in conflicting:
            print(json.dumps({"key": key, "status": "held_version_conflict"}), flush=True)
        return held + len(conflicting)
    raise CatalogConflict("Retry limit")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--publish", action="store_true", required=True)
    args = parser.parse_args()
    secret = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    raise SystemExit(1 if publish(args.manifest, PrivateStorage(secret), CatalogStore(secret)) else 0)

if __name__ == "__main__":
    main()
