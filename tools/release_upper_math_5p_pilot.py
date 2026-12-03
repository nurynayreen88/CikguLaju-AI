"""Explicit single-batch Year 4 5P publication. Default OFF, no replacements."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.import_materials_universal import PrivateStorage
from web.universal_material_catalog_store import CatalogStore

SPEC={"year":4,"start":1,"end":6,"id":"1NW4ii20-nHhJPk6YvytSf2IwQz2YkdGS","size":398850,"sha256":"1a24d18d7c9b60c3247162a363758d139f80fb04ad7acce2b45d21632bc80733"}
FLAG="CIKGULAJU_UPPER_5P_PILOT_RELEASE_SHA"

def verify_release_and_publish(spec,manifest,storage,store):
    if spec!=SPEC or os.getenv(FLAG)!=SPEC["sha256"]:
        raise ValueError("Exact pilot release approval required")
    from web.math_sk_5p_release import is_released
    from web.math_sk_y23_5p_archive import personalized_word
    from web.rpt_word_master_remote import convert, warmup
    from tools.publish_materials_universal import publish
    import fitz
    data=json.loads(manifest.read_text())
    items=data["items"]
    expected={f"kssr/sk/4/matematik/SK27-MATH-Y4-L{n:03d}/rph_5p/{fmt}" for n in range(1,7) for fmt in ("word","pdf")}
    if len(items)!=12 or {e["key"] for e in items}!=expected:
        raise ValueError("Wrong pilot identities")
    teacher={"teacher_class":"4 QA","teacher_date":"2027-02-01","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"29","reflection_mode":"manual","reflection":"Semakan sintetik RPH 5P."}
    warmup(timeout=90)
    for e in items:
        if not is_released(4,e["key"].split("/")[4]) or e["release_id"]!=SPEC["sha256"]:
            raise ValueError("Legacy academic release gate unavailable")
        if e["key"].endswith("/word"):
            word=personalized_word((manifest.parent/e["file"]).read_bytes(),teacher)
            # Same converter as teacher download. No quota or customer request.
            lesson=e['key'].split('/')[4]
            print(f"UPPER_5P_PILOT_CONVERSION_START {lesson}",flush=True)
            pdf=convert(word,1,timeout=60)
            with fitz.open(stream=pdf,filetype="pdf") as p:
                if len(p)!=1:
                    raise ValueError("Personalized pagination")
                text=" ".join(p[0].get_text().split())
                if not all(v in text for v in ("4 QA","01/02/2027","08:00","09:00","29",teacher["reflection"])):
                    raise ValueError("Personalized field missing")
            print(f"UPPER_5P_PILOT_CONVERSION_OK {lesson}",flush=True)
        e["approved"]=True
        e["expected_active_sha256"]=None
    manifest.write_text(json.dumps(data),encoding="utf-8")
    return publish(manifest,storage,store)

def release_only_when_approved():
    if os.getenv(FLAG)!=SPEC["sha256"]:
        return
    from tools.stage_upper_math_5p_drive import stage_batch
    secret=os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY","")
    with TemporaryDirectory(prefix="upper-5p-pilot-release-") as td:
        held=stage_batch(SPEC,PrivateStorage(secret),Path(td),release_store=CatalogStore(secret))
    print(f"UPPER_5P_PILOT_RELEASE held={held} expected=12",flush=True)
