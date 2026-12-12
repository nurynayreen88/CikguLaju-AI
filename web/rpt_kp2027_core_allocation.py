"""SHA-pinned alternative to three private RPT pairs. Never changes old rows."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, build_opener
from zipfile import ZipFile

from web.ppki_pi_duration_release import read_private_publication
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings

INDEX = Path(__file__).with_name("rpt_kp2027_core_allocation_manifest.json")
CONTROL = "rpt-sk-kp2027-agihan-v1/publication.json"
SUBJECTS = frozenset(("bahasa_melayu", "matematik", "alam_dan_manusia"))
FORMATS = {"docx":b"PK\x03\x04","pdf":b"%PDF-"}

@lru_cache(maxsize=1)
def _index():
    data = INDEX.read_bytes()
    index = json.loads(data)
    if (set(index["subjects"]) != SUBJECTS or
        index["name"] != "rpt-sk-kp2027-agihan-v1/rpt-sk-kp2027-agihan-v1.zip"
        or not 0 < index["bytes"] <= 4_000_000):
        raise ValueError("RPT pack not approved")
    return sha256(data).hexdigest(), index

def _validated(raw, index):
    if len(raw) != index["bytes"] or sha256(raw).hexdigest() != index["sha256"]:
        raise ValueError("RPT pack hash mismatch")
    result = {}
    with ZipFile(BytesIO(raw)) as z:
        expected = {f"{subject}.{fmt}" for subject in SUBJECTS for fmt in FORMATS}
        if len(z.namelist()) != len(expected) or set(z.namelist()) != expected:
            raise ValueError("RPT pair missing")
        for subject in SUBJECTS:
            result[subject] = {}
            for fmt, magic in FORMATS.items():
                name = f"{subject}.{fmt}"
                checksum, size = index["subjects"][subject][fmt]
                entry = z.getinfo(name)
                if not 0 < size <= 2_000_000 or entry.file_size != size:
                    raise ValueError("RPT file size mismatch")
                data = z.read(entry)
                if not data.startswith(magic) or sha256(data).hexdigest() != checksum:
                    raise ValueError("RPT file hash mismatch")
                result[subject][fmt] = data
    return result

@lru_cache(maxsize=1)
def _bundle(base, key):
    _, idx = _index()
    headers={"apikey":key,"Accept":"application/zip"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"]="Bearer "+key
    path=quote(idx["name"],safe="")
    url=f"{base}/storage/v1/object/authenticated/cikgulaju-materials/{path}"
    with build_opener(NoRedirects()).open(Request(url,headers=headers),timeout=8) as res:
        if res.status!=200:
            raise ValueError("Private RPT amendment unavailable")
        raw=res.read(idx["bytes"]+1)
    return _validated(raw,idx)

def candidate(config, subject):
    if subject not in SUBJECTS:
        return None
    try:
        digest,_=_index()
        if read_private_publication(config,CONTROL,digest)!=("live",None):
            return None
        return _bundle(*_server_settings(config))[subject]
    except (OSError,TypeError,KeyError,ValueError,RuntimeError):
        return None
