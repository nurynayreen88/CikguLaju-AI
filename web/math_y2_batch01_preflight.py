"""Opt-in synthetic smoke on the deployed runtime, never a customer download.

Runs before serving requests, restores all candidate hooks on every exit.
No billing, user state or persistent database modifications.
"""
import hashlib
import json
import os
from pathlib import Path
from io import BytesIO

FLAG="CIKGULAJU_MATH_Y2_PREFLIGHT"
def probe(runtime, root=None):
    if os.environ.get(FLAG)!="1":
        return False
    from web import math_legacy_y23_release as release
    from web.math_legacy_y23_candidate_runtime import install_year2_candidate, math_year2_rph_document_input, full_standard_rows
    from web.math_legacy_y23_premium_header import install_private_header
    from web.telegram_verified_sequence_rph_bridge import create_native_sequence_rph_blueprint, _source, _unit_catalog, _available_groups
    from flask import Flask
    import shutil
    import fitz
    from docx import Document
    root=Path(root or Path(__file__).resolve().parents[1])
    manifest=json.loads((root/release.MANIFEST).read_bytes())
    allowed=frozenset(f"MT2-PDP-{n:03d}" for n in range(1,11))
    if manifest.get("status")!="QA_HOLD" or set(manifest.get("pending_batch_lesson_ids",[]))!=allowed:
        raise ValueError("Preflight scope mismatch")
    for name,expected in manifest["candidate_git_blobs"].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("Preflight file escaped root")
        raw=path.read_bytes()
        if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=expected:
            raise ValueError("Preflight candidate changed")
    if not getattr(runtime,"CIKGULAJU_DB_V2600_ACTIVE",False):
        raise ValueError("Master DB unavailable")
    token=os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN","")
    if os.environ.get("CIKGULAJU_WEB_NATIVE_RPH_ENABLED")!="1" or len(token)<32:
        raise RuntimeError("Native internal authorization unavailable")
    # Do not initiate a remote conversion on startup. This read-only probe
    # verifies local capability or presence of existing server credentials.
    local=bool(shutil.which("libreoffice") or shutil.which("soffice"))
    from web import rpt_word_master_remote as remote
    configured=remote.configured()
    print("MATH_Y2_PREFLIGHT_CONVERTER local="+str(local)+" remote_configured="+str(configured),flush=True)
    originals={name:getattr(runtime,name,None) for name in release.HOOKS}
    try:
        install_year2_candidate(runtime,root,Path(runtime.DB_PATH))
        install_private_header(runtime,private_qa=True,prepare_input=math_year2_rph_document_input,single_table_ids=allowed,native_pdf=True)
        release.restrict_installed_hooks(runtime,originals,allowed)
        return verify_delivery(runtime,allowed)
    finally:
        for name,value in originals.items():
            setattr(runtime,name,value)
        print("MATH_Y2_PREFLIGHT_RESTORED; release remains off",flush=True)


def verify_delivery(runtime,allowed):
    """Exercise already-installed scoped native writers; no customer usage."""
    from flask import Flask
    from docx import Document
    import fitz
    from web.telegram_verified_sequence_rph_bridge import create_native_sequence_rph_blueprint, _source, _unit_catalog, _available_groups
    if len(allowed) not in (10,30,50,70,90,110,111) or set(allowed)!={f"MT2-PDP-{n:03d}" for n in range(1,len(allowed)+1)}:
        raise ValueError("Startup release scope mismatch")
    token=os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN","")
    if os.environ.get("CIKGULAJU_WEB_NATIVE_RPH_ENABLED")!="1" or len(token)<32:
        raise RuntimeError("Native internal authorization unavailable")
    app=Flask("math_y2_production_synthetic_preflight")
    app.register_blueprint(create_native_sequence_rph_blueprint(runtime))
    client=app.test_client()
    route="/internal/rph/v1/sequence/render"
    assert client.post(route,json={}).status_code==401
    rows,units=_source(runtime,2,"MATH")
    samples=[("MT2-PDP-003","1.2.1")]
    if len(allowed)>=30:
        samples.append(("MT2-PDP-012","1.5.1"))
    for key,expected_sp in samples:
        unit=next(u["value"] for u in _unit_catalog(units)
                  if key in _available_groups(rows,u,2,"MATH"))
        req={"selection":{"year":2,"subject":"MATH","unit":unit,"lesson":key},
             "teacher":{"class":"2 QA","date":"2027-02-01","time":"08:00 - 09:00","students":"30","reflection":"Semakan sintetik."},"format":"word"}
        result=client.post(route,json=req,headers={"Authorization":"Bearer "+token})
        if result.status_code!=200:
            raise RuntimeError("Synthetic internal Word failed")
        doc=Document(BytesIO(result.data))
        if len(doc.tables)!=1 or expected_sp not in "\n".join(c.text for row in doc.tables[0].rows for c in row.cells):
            raise ValueError("Synthetic Word layout or mapping mismatch")
        print("MATH_Y2_PREFLIGHT_AUTH_WORD_PASS",key,"; no customer access",flush=True)
        result=client.post(route,json={**req,"format":"pdf"},headers={"Authorization":"Bearer "+token})
        if result.status_code!=200:
            raise RuntimeError("Synthetic native PDF failed")
        with fitz.open(stream=result.data,filetype="pdf") as pdf:
            if len(pdf)!=1 or abs(pdf[0].rect.width-595.28)>2 or abs(pdf[0].rect.height-841.89)>2:
                raise ValueError("Native PDF geometry mismatch")
            text=" ".join(pdf[0].get_text().split())
            if not all(value in text for value in (expected_sp,"2 QA","Semakan sintetik.","Aktiviti 1")):
                raise ValueError("Native PDF source or teacher metadata mismatch")
        print("MATH_Y2_PREFLIGHT_AUTH_NATIVE_PDF_PASS",key,"; no customer access",flush=True)
    return True
