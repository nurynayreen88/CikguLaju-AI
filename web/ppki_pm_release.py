"""Provisional PPKI Moral Year 1 index, independently gated from other banks."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

from web.ppki_pi_duration_release import read_private_publication

SLUG = "pendidikan-moral"
CODE = "PM_PK_RUJUKAN"
LABEL = "Pendidikan Moral (Rujukan sementara)"
INDEX = Path(__file__).with_name("ppki_pm_release_manifest.json")
CONTROL = "kp2027-ppki/preview-publication-pm.json"
NOTE = "Rujukan sementara; padanan dengan DK akhir BPK belum disahkan. Dua aktiviti Sayangi Ahli Keluarga disediakan tanpa kod SP."

@lru_cache(maxsize=1)
def manifest():
    row = json.loads(INDEX.read_bytes())
    if (row["code"], row["label"]) != (CODE, LABEL):
        raise ValueError("Wrong edition")
    regular, extras = row["items"][:17], row["items"][17:]
    if [r["id"] for r in row["items"]] != list(range(1, 20)):
        raise ValueError("Wrong inventory")
    if len({r["sp"] for r in regular}) != 17 or any(
        not re.fullmatch(r"[1-3]\.\d\.\d", r["sp"]) or not r["weeks"]
        or any(type(w) is not int or not 5 <= w <= 40 for w in r["weeks"])
        for r in regular
    ):
        raise ValueError("Wrong SP")
    if any(r["sp"] is not None or r["field"] != "2.2 Sayangi Ahli Keluarga"
           or r["weeks"] for r in extras):
        raise ValueError("Unverified SP must remain unnumbered")
    if len(row["archives"]) != 1:
        raise ValueError("Wrong archive count")
    a = row["archives"][0]
    if (a["name"] != "kp2027-ppki/Pendidikan-Moral-PPKI-Tahun-1-Rujukan-Sementara.zip"
        or type(a["bytes"]) is not int or not 0 < a["bytes"] <= 21_000_000
        or not re.fullmatch(r"[0-9a-f]{64}", a["sha256"])):
        raise ValueError("Wrong archive")
    paths = set()
    for item, folder in [(row["rpt"], "RPT"), *((r, "RPH") for r in row["items"])]:
        for fmt in ("docx", "pdf"):
            n, path = item[fmt]
            if type(n) is not int or n != 0 or path in paths or not re.fullmatch(
                rf"{folder}/[A-Za-z0-9]+[A-Za-z0-9.-]*[.]{fmt}", path
            ):
                raise ValueError("Wrong document reference")
            paths.add(path)
    return row

@lru_cache(maxsize=1)
def manifest_digest():
    return sha256(INDEX.read_bytes()).hexdigest()

def publication(cfg):
    try:
        return read_private_publication(cfg, CONTROL, manifest_digest())
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None

def available_item(row):
    return {k: row[k] for k in ("id", "field", "title", "sp", "weeks")}
