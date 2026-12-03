"""Shared server-side material reader for Web and Telegram adapters.

This does not authorize users by itself. Route callers must supply the existing
session/entitlement/quota checks and subject-specific personalization renderer.
No public URL, no raw catalog, no fallback when a migrated item is OFF.
"""
import hashlib
from urllib.parse import quote
from web.universal_material_catalog import identity,is_visible,visible_materials

class MaterialUnavailable(LookupError):
    pass

def selection(catalog, permitted):
    """Return visible identities the caller's existing policy allows."""
    return [key for key in visible_materials(catalog) if permitted(key) is True]

def download(catalog, storage, key, authorize, render):
    """authorize and render are trusted server callbacks, never request fields.

    authorize enforces existing account/session/entitlement checks; the existing
    route remains responsible for quota accounting and successful delivery.
    render applies the existing profile/reflection/Word-to-PDF contract.
    """
    identity(key)
    if not is_visible(catalog,key):
        raise MaterialUnavailable("Material unavailable")
    if authorize(key) is not True:
        raise PermissionError("Material access denied")
    item=catalog["items"][key]["active"]
    digest=item["sha256"]
    size=item["size"]
    expected="materials-universal/v1/"+key+"/"+digest
    if item["path"] != expected or type(size) is not int or not 0 < size <= 50*1024*1024:
        raise MaterialUnavailable("Invalid material metadata")
    path="/storage/v1/object/authenticated/cikgulaju-materials/"+quote(expected,safe="/")
    raw=storage.request(path,limit=size)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
        raise MaterialUnavailable("Material integrity failure")
    result=render(key,raw)
    if not isinstance(result,bytes) or not result:
        raise MaterialUnavailable("Rendering failed")
    return result
