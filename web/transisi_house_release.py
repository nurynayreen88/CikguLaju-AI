"""Checksum-pinned replacement format; old access, assets and links stay independent."""
from functools import lru_cache
from pathlib import Path
from time import monotonic
import json,re

_PIN=Path(__file__).resolve().parents[1]/'config/transisi_house_v2_release.json'
_MARKER='transisi-house-v2-release.json'
_NAMES={'web':'transisi-sk-133-rph-bbm-house-v2.zip','checkout':'transisi-zip-sk-2027-rm10-house-v2.zip'}
@lru_cache(maxsize=1)
def pins():
    obj=json.loads(_PIN.read_text(encoding='utf-8'))
    if set(obj)!={'version','web','checkout'} or obj['version']!='house-v2':
        raise ValueError('Unexpected Transisi edition')
    if any(set(spec)!={'name','bytes','sha256'} or spec['name']!=_NAMES[k]
           or type(spec['bytes']) is not int or not 1_000_000<=spec['bytes']<=50_000_000
           or not re.fullmatch('[a-f0-9]{64}',spec['sha256']) for k,spec in ((k,obj[k]) for k in _NAMES)):
        raise ValueError('Unexpected Transisi descriptors')
    return obj

@lru_cache(maxsize=3)
def active(slot):
    from web.transisi_sk_133 import _read
    try:
        return json.loads(_read(_MARKER,512))==pins()
    except Exception:
        return False

def item(kind):
    if kind not in _NAMES:
        raise ValueError('Unknown Transisi asset')
    return pins()[kind] if active(int(monotonic()//30)) else None
