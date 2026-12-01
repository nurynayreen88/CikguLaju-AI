"""Read the latest revised combined A/B QA package. HOLD is never public."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, BadZipFile
import json

from web.kp2027_year1_rpt_combined import BundleUnavailable
from web.kp2027_year1_rpt_four_subject_registry import SUBJECTS

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "rpt_2027/kp2027/year1_four_subject_replacement_HOLD.zip"
BUNDLE_SHA = "11ec61b9552776b25f5fd8705d69496bb1a8586e26c627ab8b10d78c6e433d6d"
INNER_SHA = "87660f932f0ef152f1355571ebe7985684f9c0e129d6ff5f7223c837005654b4"
LABELS = {"bahasa_inggeris_sk":"Bahasa Inggeris SK", "bahasa_arab":"Bahasa Arab",
          "pendidikan_islam":"Pendidikan Islam", "pendidikan_moral":"Pendidikan Moral"}
SP_COUNTS = dict(zip(LABELS,(24,20,24,57)))
PAGES = dict(zip(LABELS,(18,13,11,12)))
# Deliberately empty. A future separately approved release must replace the
# HOLD source and explicitly approve each subject; not an environment toggle.
APPROVED_SUBJECTS = frozenset()

@lru_cache(maxsize=1)
def read_review():
    try:
        if BUNDLE.is_symlink() or not BUNDLE.is_file():
            raise ValueError("Missing revised package")
        payload = BUNDLE.read_bytes()
        if len(payload)!=623848 or sha256(payload).hexdigest()!=BUNDLE_SHA:
            raise ValueError("Outer digest mismatch")
        with ZipFile(BytesIO(payload)) as outer:
            member = "KP2027_RPT_4_SUBJEK_AB_REVISED_HOLD.zip"
            if outer.namelist()!=[member] or outer.getinfo(member).file_size!=626982:
                raise ValueError("Unexpected outer contents")
            inner = outer.read(member)
        if sha256(inner).hexdigest()!=INNER_SHA:
            raise ValueError("Inner digest mismatch")
        with ZipFile(BytesIO(inner)) as z:
            expected = {f"RPT_KP2027_T1_{s}_AB_GABUNGAN_SEMAKAN.{f}":(s,f)
                        for s in SUBJECTS for f in ("docx","pdf")}
            if len(z.namelist())!=9 or set(z.namelist())!=set(expected)|{"MANIFEST_QA.json"}:
                raise ValueError("Unexpected review members")
            m=json.loads(z.read("MANIFEST_QA.json"))
            if m["status"]!="HOLD" or set(m["subjects"])!=set(SUBJECTS):
                raise ValueError("Unexpected manifest status")
            entries={e["name"]:e for e in m["files"]}
            if len(m["files"])!=8 or set(entries)!=set(expected):
                raise ValueError("Unexpected manifest file list")
            for s,(a,b) in SUBJECTS.items():
                q=m["subjects"][s]
                if q["counts"]!={"A":a,"B":b} or q["sp_count"]!=SP_COUNTS[s] or q["pdf_pages"]!=PAGES[s] or q["blank_pages"] or q["source_sp_sequence_identical"]!={"A":True,"B":True}:
                    raise ValueError("Subject manifest mismatch")
                if s=="pendidikan_islam" and q["focus_coverage"]!={"A":80,"B":80}:
                    raise ValueError("Missing focus points")
            plan=ROOT/"audits/kp2027_rpt_four_subject_state_replacement_plan_20261201.json"
            if sha256(plan.read_bytes()).hexdigest()!=m["subjects"]["bahasa_inggeris_sk"]["replacement_plan_sha256"]:
                raise ValueError("English replacement plan changed since rendering")
            result={}
            for name,(s,f) in expected.items():
                entry=entries[name]
                source=ROOT/"audits"/f"kp2027_rpt_t1_{s}_20261130.json"
                if sha256(source.read_bytes()).hexdigest()!=entry["source_sha256"]:
                    raise ValueError("Curriculum changed since rendering")
                b=z.read(name)
                if len(b)!=entry["bytes"] or sha256(b).hexdigest()!=entry["sha256"] or not b.startswith(b"%PDF-" if f=="pdf" else b"PK\x03\x04"):
                    raise ValueError("Document digest mismatch")
                result[(s,f)]=(b,name,entry["sha256"])
            return result
    except (ValueError,KeyError,TypeError,OSError,BadZipFile) as exc:
        raise BundleUnavailable("Arkib semakan KP2027 belum sah") from exc

def ready(subject):
    # HOLD files may not be published even if their technical QA succeeds.
    return False

def document(subject, fmt):
    if not ready(subject):
        raise BundleUnavailable("RPT masih dalam semakan")
    return read_review()[(subject,fmt)]
