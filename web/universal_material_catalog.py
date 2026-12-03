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


def set_visibility(catalog, scope, enabled, expected_revision):
    """Set an exact hierarchical visibility override without touching stored versions.
    Disabled ancestor always wins. Newly staged material is invisible until released.
    Scope is a canonical identity prefix of one to seven segments.
    """
    if catalog["schema"] != 1 or catalog["revision"] != expected_revision:
        raise ValueError("Stale catalog revision")
    parts = scope.split("/")
    if not 1 <= len(parts) <= 7 or not all(TOKEN.fullmatch(p) for p in parts):
        raise ValueError("Invalid scope")
    if len(parts) == 7:
        identity(scope)
    if type(enabled) is not bool:
        raise ValueError("Boolean visibility required")
    result = deepcopy(catalog)
    flags = result.setdefault("visibility", {})
    if flags.get(scope) is not enabled:
        flags[scope] = enabled
        result["revision"] += 1
    return result

def is_visible(catalog, key):
    """Only released objects appear; an OFF ancestor cannot be bypassed."""
    identity(key)
    item = catalog["items"].get(key)
    if not item or not item.get("active"):
        return False
    flags = catalog.get("visibility", {})
    parts = key.split("/")
    return not any(flags.get("/".join(parts[:n])) is False
                   for n in range(1, len(parts)+1))

def visible_materials(catalog):
    """Return public selection identities only, never storage paths or credentials."""
    return sorted(key for key in catalog["items"] if is_visible(catalog, key))

def visible_subjects(catalog):
    """Subjects appear only with at least one active, visible material."""
    return sorted({"/".join(key.split("/")[:4]) for key in visible_materials(catalog)})

def visible_types(catalog, subject_scope, lesson=None):
    parts = subject_scope.split("/")
    if len(parts) != 4 or not all(TOKEN.fullmatch(p) for p in parts):
        raise ValueError("Invalid subject scope")
    if lesson is not None and not TOKEN.fullmatch(lesson):
        raise ValueError("Invalid lesson")
    return sorted({(p[5], p[6]) for key in visible_materials(catalog)
                   for p in [key.split("/")] if p[:4] == parts
                   and (lesson is None or p[4] == lesson)})
