"""Explicit checksum-pinned Year 4 5P publication, one verified batch at a time. Default OFF."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.import_materials_universal import PrivateStorage
from web.universal_material_catalog_store import CatalogStore

SPECS = (
    {"year":4,"start":1,"end":6,"id":"1NW4ii20-nHhJPk6YvytSf2IwQz2YkdGS","size":398850,"sha256":"1a24d18d7c9b60c3247162a363758d139f80fb04ad7acce2b45d21632bc80733"},
    {"year":4,"start":7,"end":12,"id":"1ztvlrzyV5yOu0ERuBKOjG3H48lMzOR7_","size":399695,"sha256":"d9580b808ff1feddc56bdbd3a900115bc700174f449e9042657b2cc860e80e81"},
    {"year":4,"start":13,"end":18,"id":"1EpLPqeUOrsDu47RxIN46Yx3cVb2dHL7V","size":398974,"sha256":"722849a5ca3e35730d7b507240f59aacc01eddb3ea17b1abe7afc62bbaac7d5d"},
    {"year":4,"start":19,"end":24,"id":"1exhUyDSSIf03QJhDs8h5iSrTznjV-6zh","size":399076,"sha256":"8de0b046b9321335e985160763d60879aa797796a1ce8ba33781313801dfd268"},
    {"year":4,"start":25,"end":30,"id":"1e9YAnK5gqMqIreTWj0wzN63x2H6vuty6","size":397547,"sha256":"e82081c529b04085fbaabb6fef397ad6d938501bfe8fe5eeeab37ebb2ed5887d"},
    {"year":4,"start":31,"end":36,"id":"1bGTmdsv_O4Rm0lmwCOuGGhpZmV2-SjAn","size":398880,"sha256":"c692863a03567c0a3f9bdfe2a0695f1d194794b6eda589303646de692d025346"},
    {"year":4,"start":37,"end":42,"id":"1JsrFOG2ZQBHAs33sBgNdcKR-qDy3rKjg","size":399244,"sha256":"75c7e2855f6d0b2d2fb708fbf52a9ace938596f89fe7c32e274fe50cea296c00"},
    {"year":4,"start":43,"end":48,"id":"1FrZ79e7ClBM7KeX3DpOjulZJSM5EWd9q","size":402070,"sha256":"4c58bbd7ff914b93ed2e7986fb4a89cdf1ca19fddced478106993524ff3fa910"},
    {"year":4,"start":49,"end":54,"id":"1XMoVj1-TBXU4PAB9V_C0uinAnr_PExz8","size":401058,"sha256":"c6b58569f340f039dff9642ca8b84cf962907429ffe9ca77d3d4c00d4e19b3d9"},
    {"year":4,"start":55,"end":60,"id":"1axPyl4hmjqQn82y2uKFrJHgAYSpksYFl","size":400257,"sha256":"01b8ecfe60d612f53a2188748800bec26629b9807854217502f2a4ff0cd49fd0"},
    {"year":4,"start":61,"end":66,"id":"10Rgkz8gcSqf9ksKOdpn_H9xpXO4oERjI","size":397891,"sha256":"03ed8c42a1138978d698e0442dbe2b1bc20edee7505f324adc98005412488d74"},
    {"year":4,"start":67,"end":72,"id":"19N3NJbXjLnDPiw84g-6YXVU4fVpSDg4v","size":398641,"sha256":"baa069b655f3997c9a1c230b81936147adea3b74640b797224293e4b1b0a613b"},
    {"year":4,"start":73,"end":78,"id":"1Y-OjRldUrS6jAieFfsI6VcswCx-E_Dt5","size":395460,"sha256":"4b1d70b4491cdcf8addf48d89908e962824818b80b0405cf53a05e464cf5c0c1"},
    {"year":4,"start":79,"end":99,"id":"1IK0ESpHRCpttHeiP9k425nDmDTJCkdyy","size":1396666,"sha256":"2a1db9a296f173c537bdd2bdbc6056745fc6fd2be93c49c638746471c6e89826"},
    {"year":4,"start":100,"end":117,"id":"1I5aIRFY1Xo-djJV5jM6Uidhp4kq3hgvK","size":1198246,"sha256":"048b39e26cf999c0afed8aead06ab20bd64afdf463da5e46573ab1fcdc830c67"},
)
SPEC=SPECS[0]
BY_SHA={s["sha256"]:s for s in SPECS}
FLAG="CIKGULAJU_UPPER_5P_PILOT_RELEASE_SHA"

def approved_specs():
    raw=os.getenv(FLAG,"")
    if not raw:
        return []
    requested=raw.split(",")
    if len(requested)>len(SPECS) or len(set(requested))!=len(requested) or any(x not in BY_SHA for x in requested):
        return []
    return [BY_SHA[x] for x in requested]

def verify_release_and_publish(spec,manifest,storage,store):
    if spec not in approved_specs():
        raise ValueError("Exact pilot release approval required")
    from web.math_sk_5p_release import is_released
    from web.math_sk_y23_5p_archive import personalized_word
    from web.rpt_word_master_remote import convert, warmup
    from tools.publish_materials_universal import publish
    import fitz
    data=json.loads(manifest.read_text())
    items=data["items"]
    expected={f"kssr/sk/4/matematik/SK27-MATH-Y4-L{n:03d}/rph_5p/{fmt}" for n in range(spec["start"],spec["end"]+1) for fmt in ("word","pdf")}
    if len(items)!=2*(spec["end"]-spec["start"]+1) or {e["key"] for e in items}!=expected:
        raise ValueError("Wrong pilot identities")
    teacher={"teacher_class":"4 QA","teacher_date":"2027-02-01","teacher_start":"08:00","teacher_end":"09:00","teacher_students":"29","reflection_mode":"manual","reflection":"Semakan sintetik RPH 5P."}
    warmup(timeout=90)
    for e in items:
        if not is_released(4,e["key"].split("/")[4]) or e["release_id"]!=spec["sha256"]:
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
    plan=approved_specs()
    if not plan:
        return
    from tools.stage_upper_math_5p_drive import stage_batch
    secret=os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY","")
    storage,store=PrivateStorage(secret),CatalogStore(secret)
    for spec in plan:
        try:
            with TemporaryDirectory(prefix="upper-5p-batch-release-") as td:
                held=stage_batch(spec,storage,Path(td),release_store=store)
            print(f"UPPER_5P_BATCH_RELEASE start={spec['start']} end={spec['end']} held={held} expected={2*(spec['end']-spec['start']+1)}",flush=True)
        except Exception as exc:
            print(f"UPPER_5P_BATCH_RELEASE_HELD start={spec['start']} end={spec['end']} type={type(exc).__name__}",flush=True)
