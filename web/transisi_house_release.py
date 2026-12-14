"""Checksum-pinned Transisi layouts, with previous layouts kept as fallback."""
from functools import lru_cache
from pathlib import Path
from time import monotonic
import json,re

_DIR=Path(__file__).resolve().parents[1]/"config"
_VERSIONS={"house-v2":2,"house-v3":3,"house-v4":4}
_GROUPS=("web","checkout")


@lru_cache(maxsize=3)
def pins(version="house-v2"):
    rev=_VERSIONS[version]
    name={"web":f"transisi-sk-133-rph-bbm-house-v{rev}.zip",
          "checkout":f"transisi-zip-sk-2027-rm10-house-v{rev}.zip"}
    obj=json.loads((_DIR/f"transisi_house_v{rev}_release.json").read_text(encoding="utf-8"))
    if set(obj)!={"version","web","checkout"} or obj["version"]!=version:
        raise ValueError("Unexpected Transisi edition")
    if any(set(spec)!={"name","bytes","sha256"} or spec["name"]!=name[k]
           or type(spec["bytes"]) is not int or not 1_000_000<=spec["bytes"]<=50_000_000
           or not re.fullmatch("[a-f0-9]{64}",spec["sha256"]) for k,spec in ((k,obj[k]) for k in _GROUPS)):
        raise ValueError("Unexpected Transisi descriptors")
    return obj


@lru_cache(maxsize=9)
def active(slot,version="house-v2"):
    from web.transisi_sk_133 import _read
    try:
        return json.loads(_read(f"transisi-{version}-release.json",512))==pins(version)
    except Exception:
        return False


def item(kind):
    if kind not in _GROUPS:
        raise ValueError("Unknown Transisi asset")
    slot=int(monotonic()//30)
    for version in ("house-v4","house-v3","house-v2"):
        if active(slot,version):
            return pins(version)[kind]
    return None
