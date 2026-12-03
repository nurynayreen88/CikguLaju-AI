"""Private batch staging for upper-primary Mathematics 5P. No release or quota changes."""
import hashlib
import json
import os
import re
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from urllib.request import Request, build_opener
from urllib.parse import urlencode
from tools.stage_universal_math_once import GoogleOnly
from tools.import_materials_universal import PrivateStorage, run
from docx import Document
import fitz

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def stage_batch(spec, storage, root, *, release_store=None):
    if set(spec) != {"year","start","end","id","size","sha256"}:
        raise ValueError("Invalid batch fields")
    y,a,b=spec["year"],spec["start"],spec["end"]
    if any(type(v) is not int for v in (y,a,b,spec["size"])) or y not in (4,5,6) or not 1<=a<=b<=117 or b-a>=24:
        raise ValueError("Invalid batch scope")
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,100}",spec["id"]) or not re.fullmatch(r"[a-f0-9]{64}",spec["sha256"]) or not 0<spec["size"]<=20*1024*1024:
        raise ValueError("Invalid source pin")
    url="https://drive.usercontent.google.com/download?"+urlencode({"id":spec["id"],"export":"download","confirm":"t"})
    with build_opener(GoogleOnly()).open(Request(url),timeout=60) as response:
        raw=response.read(spec["size"]+1)
    if len(raw)!=spec["size"] or digest(raw)!=spec["sha256"]:
        raise ValueError("Source archive mismatch")
    entries=[]
    with ZipFile(BytesIO(raw)) as z:
        expected={"register.json"}
        for n in range(a,b+1):
            expected.update((f"Word/Matematik_SK_T{y}_5P_{n:03d}.docx",f"PDF/Matematik_SK_T{y}_5P_{n:03d}.pdf"))
        if len(z.namelist())!=len(expected) or set(z.namelist())!=expected or any(not 0<i.file_size<=5*1024*1024 for i in z.infolist()):
            raise ValueError("Unexpected archive members")
        rows=json.loads(z.read("register.json"))
        if not isinstance(rows,list) or len(rows)!=b-a+1:
            raise ValueError("Register count mismatch")
        for n,row in zip(range(a,b+1),rows):
            lesson=f"SK27-MATH-Y{y}-L{n:03d}"
            if row["lesson_id"]!=lesson or row["ready"] is not False or row["status"]!="QA_HOLD" or row["single_a4"] is not True:
                raise ValueError("Register identity mismatch")
            srcsha=row["source_word_sha256"]
            if not re.fullmatch(r"[a-f0-9]{64}",srcsha):
                raise ValueError("Invalid original SHA")
            key=f"kssr/sk/{y}/matematik/{lesson}"
            if release_store is not None:
                from web.universal_material_catalog import is_visible
                catalog=release_store.load()
                ordinary=key+"/rph/word"
                if not is_visible(catalog,ordinary) or catalog["items"][ordinary]["active"]["sha256"]!=srcsha:
                    raise ValueError("Ordinary active source mismatch")
            original=storage.request(f"/storage/v1/object/authenticated/cikgulaju-materials/materials-universal/v1/{key}/rph/word/{srcsha}",limit=5*1024*1024)
            if digest(original)!=srcsha:
                raise ValueError("Original source mismatch")
            source=Document(BytesIO(original))
            source_rows={r.cells[0].text:r.cells[1].text for t in source.tables[1:] for r in t.rows}
            for fmt,sub,ext in (("word","Word","docx"),("pdf","PDF","pdf")):
                path=f"{sub}/Matematik_SK_T{y}_5P_{n:03d}.{ext}"
                item=z.read(path)
                if row[fmt+"_path"]!=path or digest(item)!=row[fmt+"_sha256"]:
                    raise ValueError("Document mismatch")
                if fmt=="word":
                    doc=Document(BytesIO(item))
                    if len(doc.tables)!=1:
                        raise ValueError("Wrong table layout")
                    cells={r.cells[0].text:r.cells[1].text for r in doc.tables[0].rows[1:]}
                    for label,field in (("Standard Kandungan","standard_kandungan"),("Standard Pembelajaran","standard_pembelajaran")):
                        if cells[label]!=source_rows[label] or cells[label]!=row[field]:
                            raise ValueError("SK/SP mismatch")
                    if not all(x in doc.tables[0].cell(12,1).text for x in ("Penerokaan","Penerangan","Pengembangan","Penilaian")):
                        raise ValueError("5P phases missing")
                else:
                    with fitz.open(stream=item,filetype="pdf") as pdf:
                        if len(pdf)!=1 or abs(pdf[0].rect.width-595.28)>2 or abs(pdf[0].rect.height-841.89)>2:
                            raise ValueError("PDF pagination")
                name=f"asset-{n:03d}-{fmt}"
                (root/name).write_bytes(item)
                entries.append({"key":f"{key}/rph_5p/{fmt}","file":name,"sha256":digest(item),"size":len(item),"approved":False,"release_id":spec["sha256"]})
    manifest=root/"manifest.json"
    manifest.write_text(json.dumps({"items":entries}),encoding="utf-8")
    if release_store is None:
        return len(entries)-run(manifest,storage)
    # A distinct explicit release entry point pins the exact reviewed archive;
    # never convert a generic staging request into publication.
    from tools.release_upper_math_5p_pilot import verify_release_and_publish
    return verify_release_and_publish(spec,manifest,storage,release_store)

def stage_only_when_approved():
    if os.getenv("CIKGULAJU_UPPER_5P_STAGE_APPROVED")!="YES":
        return 0
    plan=json.loads(os.getenv("CIKGULAJU_UPPER_5P_STAGE_PLAN","[]"))
    if not isinstance(plan,list) or not 1<=len(plan)<=24:
        raise ValueError("Invalid bounded plan")
    storage=PrivateStorage(os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY",""))
    total=0
    for spec in plan:
        try:
            with TemporaryDirectory(prefix="upper-5p-stage-") as td:
                count=stage_batch(spec,storage,Path(td))
                total+=count
                print(f"UPPER_5P_STAGE year={spec['year']} start={spec['start']} end={spec['end']} verified={count}",flush=True)
        except Exception as exc:
            print("UPPER_5P_STAGE_HELD",type(exc).__name__,flush=True)
    print(f"UPPER_5P_STAGE_TOTAL verified={total}",flush=True)
    return total
