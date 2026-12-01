"""Release gate for reviewed mainstream SK Maths Y2/Y3 ordinary RPH.

Default OFF. No user, quota, RPT, or persistent catalogue writes.
The QA_HOLD manifest cannot activate this adapter.
"""
import hashlib
import json
import os
from pathlib import Path

FLAG="CIKGULAJU_MATH_SK_LEGACY_Y23_ENABLED"
PIN="CIKGULAJU_MATH_SK_LEGACY_Y23_MANIFEST_SHA256"
MANIFEST="audits/math_legacy_y23_release_manifest_20261201.json"
CONDITIONS=("combined_qa","academic_review","visual_review_complete",
            "persistent_mapping_or_reviewed_runtime_installation",
            "native_authenticated_review","current_web_native_heads_rechecked")
EXPECTED={"year2":111,"year3":111,"content_revisions":220,
          "year2_revisions":109,"year3_revisions":111,"source_mappings":10}
HOOKS=("_sm2542_rows","_rph_rows","_dedup_standard_lines_v25216",
       "create_word_file","create_pdf_file")

def reviewed_manifest(root, env):
    path=root/MANIFEST
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=env.get(PIN):
        raise ValueError("Math legacy release manifest pin mismatch")
    m=json.loads(data)
    if m.get("status")!="APPROVED_FOR_RELEASE" or m.get("ready") is not True:
        raise ValueError("Math legacy release is not approved")
    if m.get("expected")!=EXPECTED or any(m.get("release_conditions",{}).get(k) is not True for k in CONDITIONS):
        raise ValueError("Math legacy release conditions incomplete")
    if m.get("combined_evidence",{}).get("status")!="PASS" or m.get("header_evidence",{}).get("status")!="PASS":
        raise ValueError("Math legacy QA evidence incomplete")
    blobs=m.get("candidate_git_blobs",{})
    expected_paths={
        "audits/math_legacy_y23_dskp_descriptions_20261201.json",
        "audits/math_legacy_y23_number_mapping_followup_20261201.json",
        "audits/math_legacy_y23_pdf_subclause_content_followup_20261201.json",
        "audits/math_legacy_y2_content_followup_batch05_20261201.json",
        "audits/math_legacy_y2_content_followup_batch06_20261201.json",
        "audits/math_legacy_y2_content_followup_batch07_20261201.json",
        "audits/math_legacy_y2_content_followup_batch08_20261201.json",
        "audits/math_legacy_y2_jisim_source_mapping_20261201.json",
        "audits/math_legacy_y2_ordinary_batch01_20261130.json",
        "audits/math_legacy_y2_ordinary_batch02_20261130.json",
        "audits/math_legacy_y2_ordinary_batch03_20261130.json",
        "audits/math_legacy_y2_ordinary_batch04_20261201.json",
        "audits/math_legacy_y3_content_followup_batch03_20261201.json",
        "audits/math_legacy_y3_content_followup_batch04_20261201.json",
        "audits/math_legacy_y3_content_followup_batch05_20261201.json",
        "audits/math_legacy_y3_content_followup_batch06_20261201.json",
        "audits/math_legacy_y3_content_followup_batch07_20261201.json",
        "audits/math_legacy_y3_content_followup_batch08_20261201.json",
        "audits/math_legacy_y3_ordinary_batch01_20261201.json",
        "audits/math_legacy_y3_ordinary_batch02_20261201.json",
        "tools/audit_math_legacy_y23_20261130.py",
        "web/math_legacy_y23_candidate_runtime.py",
        "web/math_legacy_y23_premium_header.py",
    }
    if set(blobs)!=expected_paths:
        raise ValueError("Math legacy candidate files incomplete")
    for name,expected in blobs.items():
        if not (name.startswith("audits/math_legacy_") or name in {
            "web/math_legacy_y23_candidate_runtime.py","web/math_legacy_y23_premium_header.py",
            "tools/audit_math_legacy_y23_20261130.py"}):
            raise ValueError("Unexpected Math legacy release path")
        candidate=(root/name).resolve()
        if not candidate.is_relative_to(root.resolve()):
            raise ValueError("Math legacy release path escaped root")
        payload=candidate.read_bytes()
        sha=hashlib.sha1(b"blob "+str(len(payload)).encode()+b"\0"+payload).hexdigest()
        if sha!=expected:
            raise ValueError("Math legacy candidate hash mismatch: "+name)
    return m

def install(runtime, *, root=None, environ=None):
    env=os.environ if environ is None else environ
    if env.get(FLAG)!="1":
        return False
    if not __debug__:
        raise RuntimeError("Math legacy identity assertions must be active")
    root=Path(root or Path(__file__).resolve().parents[1])
    reviewed_manifest(root,env)
    if getattr(runtime,"CIKGULAJU_DB_V2600_ACTIVE",False) is not True:
        raise ValueError("Math legacy master DB unavailable")
    path=Path(runtime.DB_PATH)
    if not path.is_file():
        raise ValueError("Math legacy master DB unavailable")
    from web.math_legacy_y23_candidate_runtime import install_private_both
    from web.math_legacy_y23_premium_header import install_private_header
    original={name:getattr(runtime,name) for name in HOOKS}
    try:
        install_private_both(runtime,root,path,private_qa=True)
        install_private_header(runtime,private_qa=True)
    except Exception:
        for name,fn in original.items():
            setattr(runtime,name,fn)
        raise
    return True
