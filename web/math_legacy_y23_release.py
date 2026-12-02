"""Release gate for reviewed mainstream SK Maths Year 2 ordinary RPH.

Default OFF. No user, quota, RPT, or persistent catalogue writes.
The QA_HOLD manifest cannot activate this adapter.
"""
import hashlib
import json
import os
from pathlib import Path

FLAG="CIKGULAJU_MATH_SK_LEGACY_Y2_ENABLED"
PIN="CIKGULAJU_MATH_SK_LEGACY_Y2_MANIFEST_SHA256"
MANIFEST="audits/math_legacy_y2_release_manifest_20261201.json"
CONDITIONS=("combined_qa","academic_review","visual_review_complete",
            "persistent_mapping_or_reviewed_runtime_installation",
            "native_authenticated_review","current_web_native_heads_rechecked")
EXPECTED={"year2":111,"year2_revisions":109,"source_mappings":5}
HOOKS=("_math_sk_y2_rph_rows","_rph_rows","_dedup_standard_lines_v25216",
       "create_word_file","create_pdf_file")

def batch_lesson_ids(manifest):
    """Cumulative ordered release: 10 lessons at a time, final lesson 111."""
    ids=manifest.get("approved_lesson_ids")
    if not isinstance(ids,list) or len(ids) not in (*range(10,111,10),111):
        raise ValueError("Math legacy approved batch size invalid")
    expected=[f"MT2-PDP-{n:03d}" for n in range(1,len(ids)+1)]
    if ids!=expected:
        raise ValueError("Math legacy approved batch IDs invalid")
    return frozenset(ids)

def restrict_installed_hooks(runtime, original, allowed):
    """Route only approved RPH lessons to the candidate, thread-safe.
    Keep original writers and reader rows for the remaining lessons.
    """
    from contextvars import ContextVar
    from functools import wraps
    active=ContextVar("math_y2_approved_batch",default=False)
    installed={name:getattr(runtime,name) for name in HOOKS}
    def selected(state):
        return (state.get("task")=="rph" and state.get("year")=="Tahun 2"
                and state.get("subject")=="Matematik"
                and state.get("pdp_sequence_code") in allowed)
    def dispatch(name):
        def scoped(state,*args,**kwargs):
            if not selected(state):
                token=active.set(False)
                try:
                    return original[name](state,*args,**kwargs)
                finally:
                    active.reset(token)
            token=active.set(True)
            try:
                return installed[name](state,*args,**kwargs)
            finally:
                active.reset(token)
        return scoped
    def reader(year,subject,*args,**kwargs):
        previous=original["_math_sk_y2_rph_rows"] or runtime._sm2542_rows
        before=previous(year,subject,*args,**kwargs)
        if (year,subject)!=("Tahun 2","Matematik"):
            return before
        after=installed["_math_sk_y2_rph_rows"](year,subject,*args,**kwargs)
        if len(before)!=len(after) or any(a.get("pdp_sequence_code")!=b.get("pdp_sequence_code") for a,b in zip(before,after)):
            raise ValueError("Math legacy batch catalogue identity changed")
        return [b if a.get("pdp_sequence_code") in allowed else a for a,b in zip(before,after)]
    def dedup(value):
        return (installed["_dedup_standard_lines_v25216"] if active.get()
                else original["_dedup_standard_lines_v25216"])(value)
    runtime._math_sk_y2_rph_rows=reader
    runtime._dedup_standard_lines_v25216=dedup
    for name in ("_rph_rows","create_word_file","create_pdf_file"):
        setattr(runtime,name,dispatch(name))

def reviewed_manifest(root, env):
    path=root/MANIFEST
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=env.get(PIN):
        raise ValueError("Math legacy release manifest pin mismatch")
    m=json.loads(data)
    if m.get("status")!="APPROVED_FOR_RELEASE" or m.get("ready") is not True:
        raise ValueError("Math legacy release is not approved")
    conditions=m.get("release_conditions",{})
    startup_review=m.get("startup_native_review") is True
    required=tuple(k for k in CONDITIONS if k!="native_authenticated_review" or not startup_review)
    if m.get("expected")!=EXPECTED or any(conditions.get(k) is not True for k in required):
        raise ValueError("Math legacy release conditions incomplete")
    if startup_review and len(batch_lesson_ids(m)) not in (10,30,50,70,90,110,111):
        raise ValueError("Startup review requires an ordered approved batch")
    if m.get("combined_evidence",{}).get("status")!="PASS" or m.get("header_evidence",{}).get("status")!="PASS":
        raise ValueError("Math legacy QA evidence incomplete")
    batch_lesson_ids(m)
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
        "audits/math_legacy_y2_mapping_review_20261201.json",
        "audits/math_legacy_y2_ordinary_batch01_20261130.json",
        "audits/math_legacy_y2_ordinary_batch02_20261130.json",
        "audits/math_legacy_y2_ordinary_batch03_20261130.json",
        "audits/math_legacy_y2_ordinary_batch04_20261201.json",
        "tools/audit_math_legacy_y23_20261130.py",
        "web/math_legacy_y23_candidate_runtime.py",
        "web/math_legacy_y23_premium_header.py",
        "web/rpt_word_master_remote.py",
        "web/telegram_verified_sequence_rph_bridge.py",
    }
    if set(blobs)!=expected_paths:
        raise ValueError("Math legacy candidate files incomplete")
    for name,expected in blobs.items():
        if not (name.startswith("audits/math_legacy_") or name in {
            "web/math_legacy_y23_candidate_runtime.py","web/math_legacy_y23_premium_header.py",
            "web/rpt_word_master_remote.py",
            "tools/audit_math_legacy_y23_20261130.py","web/telegram_verified_sequence_rph_bridge.py"}):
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
    manifest=reviewed_manifest(root,env)
    allowed=batch_lesson_ids(manifest)
    if getattr(runtime,"CIKGULAJU_DB_V2600_ACTIVE",False) is not True:
        raise ValueError("Math legacy master DB unavailable")
    path=Path(runtime.DB_PATH)
    if not path.is_file():
        raise ValueError("Math legacy master DB unavailable")
    from web.math_legacy_y23_candidate_runtime import install_year2_candidate, math_year2_rph_document_input
    from web.math_legacy_y23_premium_header import install_private_header
    original={name:getattr(runtime,name,None) for name in HOOKS}
    try:
        install_year2_candidate(runtime,root,path)
        install_private_header(runtime,private_qa=True,prepare_input=math_year2_rph_document_input,single_table_ids=allowed,native_pdf=True)
        restrict_installed_hooks(runtime,original,allowed)
        if manifest.get("startup_native_review") is True:
            from web.math_y2_batch01_preflight import verify_delivery
            if verify_delivery(runtime,allowed) is not True:
                raise RuntimeError("Native release smoke failed")
    except Exception:
        for name,fn in original.items():
            setattr(runtime,name,fn)
        raise
    print("MATH_SK_LEGACY_Y2_RELEASE_ACTIVE",len(allowed),flush=True)
    return True
