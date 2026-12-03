"""Pure catalog operations for universal material delivery.
This module does not modify Storage, database, access or quota.
Callers must persist the returned catalog with compare-and-swap on revision.
Only explicitly approved and verified immutable objects may be activated.
"""
from copy import deepcopy
import re

TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
FORMATS = {"word", "pdf", "zip", "json", "mp3", "png", "jpg"}

def identity(key):
    parts = key.split("/")
    if len(parts) != 7 or not all(TOKEN.fullmatch(p) for p in parts) or parts[-1] not in FORMATS:
        raise ValueError("Invalid material identity")
    return key

def empty():
    return {"schema": 1, "revision": 0, "items": {}}

def activate(catalog, entries, expected_revision):
    """Return next catalog; invalid entries are isolated, never delete unrelated items.

    entries are trusted server-side release decisions, not client input.
    Each requires matching verified checksum, size, and explicit approval.
    """
    if catalog["schema"] != 1 or catalog["revision"] != expected_revision:
        raise ValueError("Stale catalog revision")
    keys = [identity(e["key"]) for e in entries]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate release identity")
    result = deepcopy(catalog)
    report = []
    changed = False
    for entry in entries:
        key = entry["key"]
        digest = entry.get("sha256")
        size = entry.get("size")
        if (entry.get("approved") is not True or entry.get("storage_verified") is not True
                or not isinstance(digest, str) or not DIGEST.fullmatch(digest)
                or type(size) is not int or not 0 < size <= 50 * 1024 * 1024):
            report.append({"key": key, "status": "held"})
            continue
        obj = {"sha256": digest, "size": size,
               "path": "materials-universal/v1/" + key + "/" + digest}
        previous = result["items"].get(key)
        if previous and previous["active"] == obj:
            report.append({"key": key, "status": "unchanged"})
            continue
        history = list(previous["history"]) if previous else []
        if previous and previous["active"] not in history:
            history.append(previous["active"])
        result["items"][key] = {"active": obj, "history": history}
        report.append({"key": key, "status": "replaced" if previous else "added"})
        changed = True
    if changed:
        result["revision"] += 1
    return result, report

def rollback(catalog, key, digest, expected_revision):
    """Restore only the named identity to a retained version."""
    identity(key)
    if catalog["schema"] != 1 or catalog["revision"] != expected_revision:
        raise ValueError("Stale catalog revision")
    item = catalog["items"][key]
    if item["active"]["sha256"] == digest:
        return deepcopy(catalog)
    matches = [v for v in item["history"] if v["sha256"] == digest]
    if len(matches) != 1:
        raise ValueError("Retained version not found")
    selected = matches[0]
    result = deepcopy(catalog)
    target = result["items"][key]
    target["history"] = [v for v in target["history"] if v != selected]
    if target["active"] not in target["history"]:
        target["history"].append(target["active"])
    target["active"] = selected
    result["revision"] += 1
    return result
