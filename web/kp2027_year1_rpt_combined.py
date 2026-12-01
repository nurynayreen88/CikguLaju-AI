"""Source-hash-checked single RPT (A/B together) for each KP2027 Year 1 subject."""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, BadZipFile

BUNDLE=(Path(__file__).resolve().parents[1]/"rpt_2027"/"kp2027"/
        "year1_rpt_bm_math_alam_gabungan_ab_kulit_asal_20261122.zip")
BUNDLE_SHA="859a78af79f2741c9caa074cab36fbb16d376028178b77fb2aaf993a297f2ff9"
SUBJECTS={"matematik":"MATH","alam_dan_manusia":"ALAM","bahasa_melayu":"BM_SK"}
FORMATS={"docx":"WORD","pdf":"PDF"}
COUNTS={"matematik":(125,124),"alam_dan_manusia":(93,93),
        "bahasa_melayu":(178,175)}

class BundleUnavailable(ValueError):
    pass

def _member(subject,fmt):
    if subject not in SUBJECTS or fmt not in FORMATS:
        raise BundleUnavailable("Pilihan RPT KP2027 tidak sah")
    basename=(f"CIKGULAJU_RPT_KP2027_T1_{SUBJECTS[subject]}"
              f"_KUMPULAN_AB_GABUNGAN_2027.{fmt}")
    return f"{FORMATS[fmt]}/{basename}",basename

@lru_cache(maxsize=1)
def _approved():
    if BUNDLE.is_symlink() or not BUNDLE.is_file():
        raise BundleUnavailable("Arkib RPT KP2027 gabungan belum dipasang")
    data=BUNDLE.read_bytes()
    if not 300_000<=len(data)<=2_000_000 or sha256(data).hexdigest()!=BUNDLE_SHA:
        raise BundleUnavailable("SHA sumber RPT KP2027 gabungan tidak sah")
    try:
        with ZipFile(BytesIO(data),"r") as z:
            expected={_member(subject,fmt)[0]
                      for subject in SUBJECTS for fmt in FORMATS}
            members={item.filename for item in z.infolist() if not item.is_dir()}
            if members!=expected|{"BACA_DULU.txt","MANIFEST_QA.json"}:
                raise BundleUnavailable("Arkib mengandungi senarai fail tidak sah")
            manifest=json.loads(z.read("MANIFEST_QA.json"))
            if (manifest.get("version")!="2026-11-22" or
                manifest.get("edition")!="AB_GABUNGAN_FORMAT_UMUM" or
                manifest.get("total_pdp_a")!=396 or
                manifest.get("total_pdp_b")!=392):
                raise BundleUnavailable("Manifest gabungan bukan edisi diluluskan")
            entries=manifest.get("files")
            if not isinstance(entries,dict):
                raise BundleUnavailable("Manifest sumber hilang")
            out={}
            for subject in SUBJECTS:
                for fmt in FORMATS:
                    path,name=_member(subject,fmt)
                    entry=entries.get(name)
                    payload=z.read(path)
                    digest=sha256(payload).hexdigest()
                    if (not isinstance(entry,dict) or entry.get("path")!=path
                        or len(payload)!=entry.get("bytes")
                        or digest!=entry.get("sha256")
                        or (fmt=="pdf" and not payload.startswith(b"%PDF-"))
                        or (fmt=="docx" and not payload.startswith(b"PK\x03\x04"))
                        or not 20_000<len(payload)<1_500_000):
                        raise BundleUnavailable("RPT KP2027 gagal semakan SHA")
                    out[(subject,fmt)]=(payload,name,digest)
            return out
    except (BadZipFile,KeyError,TypeError,ValueError,OSError) as ex:
        raise BundleUnavailable("Arkib RPT KP2027 gabungan rosak") from ex

RELEASE_BUNDLE = BUNDLE.parent / "year1_three_subject_layout_release.zip"
RELEASE_SHA = "2cff12f9b216f6b17731838a603c92fbbb050012f5db9e97be73d3a2dac56454"

@lru_cache(maxsize=1)
def _release():
    try:
        if RELEASE_BUNDLE.is_symlink() or not RELEASE_BUNDLE.is_file():
            raise BundleUnavailable("Arkib format baharu belum tersedia")
        raw = RELEASE_BUNDLE.read_bytes()
        if len(raw)!=934899 or sha256(raw).hexdigest()!=RELEASE_SHA:
            raise BundleUnavailable("Checksum format baharu tidak sah")
        with ZipFile(BytesIO(raw)) as z:
            m=json.loads(z.read("MANIFEST_QA.json"))
            if (m["status"]!="SEMAKAN_PELAKSANAAN" or m["source_bundle_sha256"]!=BUNDLE_SHA
                or m["corrected_layout_qa_run_id"]!=46563862579
                or m["qa_candidate_sha256"]!="74fa3561833adafa83e8a7f9de0fcb35ae2c9f3334762a1ec86ebb059a41d53a"
                or m["layout_revision"]!="2026-12-01-v2" or set(m["subjects"])!=set(SUBJECTS)):
                raise BundleUnavailable("Manifest format baharu tidak sah")
            names={f"RPT_KP2027_T1_{s}_AB_FORMAT_SEMAKAN.{f}":(s,f) for s in SUBJECTS for f in FORMATS}
            if len(z.namelist())!=7 or set(z.namelist())!=set(names)|{"MANIFEST_QA.json"} or set(m["files"])!=set(names):
                raise BundleUnavailable("Senarai fail tidak sah")
            source=_approved()
            out={}
            for name,(subject,fmt) in names.items():
                q=m["subjects"][subject]
                if (q["counts"]!=list(COUNTS[subject]) or q["source_word_sha256"]!=source[(subject,"docx")][2]
                    or q["table_text_unchanged"] is not True):
                    raise BundleUnavailable("Sumber atau jumlah PdP berubah")
                data=z.read(name)
                entry=m["files"][name]
                digest=sha256(data).hexdigest()
                if len(data)!=entry["bytes"] or digest!=entry["sha256"] or not data.startswith(b"%PDF-" if fmt=="pdf" else b"PK\x03\x04"):
                    raise BundleUnavailable("Fail format baharu rosak")
                out[(subject,fmt)]=(data,f"RPT_KP2027_T1_{SUBJECTS[subject]}_KUMPULAN_AB_GABUNGAN_2027.{fmt}",digest)
            return out
    except (BadZipFile,KeyError,TypeError,ValueError,OSError) as ex:
        raise BundleUnavailable("Arkib format baharu tidak sah") from ex

def ready():
    try:
        _release()
        return True
    except (BundleUnavailable,OSError):
        return False

def document(subject,fmt):
    try:
        return _release()[(subject,fmt)]
    except KeyError as ex:
        raise BundleUnavailable("Pilihan RPT KP2027 tidak sah") from ex
