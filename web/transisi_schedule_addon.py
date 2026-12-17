"""Append the two independently approved Word schedules to an entitled delivery."""
import base64
import hashlib
import json
import shutil
from functools import lru_cache
from tempfile import SpooledTemporaryFile
from zipfile import BadZipFile, ZIP_STORED, ZipFile

from web.teacher_profile_store import ProfileUnavailable

PINS = {
    "2027-a-v1": ("Jadual-Harian-Transisi-Tahun-1-2027-Kumpulan-A.docx",
                  48086, "8eed97636bc9aa7fe1dede87c5a27147fb90e850e418848adbe08ecddbf9c179"),
    "2027-b-v1": ("Jadual-Harian-Transisi-Tahun-1-2027-Kumpulan-B.docx",
                  48690, "04d96e378038359656ee240497e089db5bd3b225165f8bf3f4c1d176d49a3cfc"),
}
FOLDER = "Jadual Pelaksanaan 2027/"


def _validate(rows):
    if not isinstance(rows, list) or len(rows) != 2:
        raise ValueError("Incomplete schedule pair")
    files = {}
    for row in rows:
        name, size, digest = PINS[row["code"]]
        raw = base64.b64decode(row["doc_b64"], validate=True)
        if name in files or len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Invalid schedule")
        files[name] = raw
    return files


@lru_cache(maxsize=2)
def _load(host, key):
    from urllib.parse import urlencode
    from web.transisi_zip_sales import _http
    query = urlencode({"select": "code,doc_b64", "code": "in.(2027-a-v1,2027-b-v1)", "limit": "2"})
    return _validate(json.loads(_http(
        {"supabase_url": host, "supabase_key": key}, "GET",
        "/rest/v1/cikgulaju_transisi_schedule_docs?" + query, limit=145000,
    )))


def _append_schedules(conf, original, original_size):
    """Return a new ZIP or the untouched verified original, positioned at byte zero."""
    target = None
    try:
        additions = _load(conf["supabase_url"], conf["supabase_key"])
        target = SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b")
        original.seek(0)
        shutil.copyfileobj(original, target, length=512 * 1024)
        if target.tell() != original_size:
            raise ValueError("Unexpected source size")
        target.seek(0)
        with ZipFile(target, "a", compression=ZIP_STORED) as archive:
            if not archive.namelist() or any(
                FOLDER + name in archive.namelist() for name in additions
            ):
                raise ValueError("Unexpected schedule path")
            for name, raw in additions.items():
                archive.writestr(FOLDER + name, raw)
        size = target.seek(0, 2)
        target.seek(0)
    except (OSError, ValueError, KeyError, TypeError, BadZipFile, ProfileUnavailable):
        if target is not None:
            target.close()
        original.seek(0)
        return original, original_size
    original.close()
    return target, size



def append_schedules(conf, original, original_size):
    """Preserve both paid paths; add formats only after entitlement verification."""
    from web.transisi_format_addon import append_formats
    current, size = _append_schedules(conf, original, original_size)
    return append_formats(current, size)
