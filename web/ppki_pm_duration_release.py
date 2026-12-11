"""Private 30/60-minute Moral bank for the SK special education timetable."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from web.ppki_pi_duration_release import read_private_publication
from web.ppki_pi_duration_options import InvalidSelection, duration_from_schedule
from web.ppki_kp2027_teacher_fields import fill_word, needs_fields

SLUG = "pendidikan-moral-sk-bertempoh"
CODE = "PM_PK_SK_SESI"
LABEL = "Pendidikan Moral SK (Rujukan sementara)"
WEEKS = (5, *range(7, 17), 18, *range(20, 26), *range(30, 39), 40)
HELD_WEEKS = (26, 27, 28, 29)
INDEX = Path(__file__).with_name("ppki_pm_duration_manifest.json")
CONTROL = "kp27-pm-sk-sesi-v1/preview-publication.json"
NOTE = ("SK Pendidikan Khas: enam waktu seminggu, dengan pilihan 30 atau 60 minit. "
        "Minggu 26–29 belum dimasukkan kerana kod SP belum disahkan. "
        "Padanan dengan DK akhir BPK belum disahkan.")


@lru_cache(maxsize=1)
def manifest():
    obj = json.loads(INDEX.read_bytes())
    if (obj["code"], obj["label"]) != (CODE, LABEL):
        raise ValueError("Wrong edition")
    items, archives = obj["items"], obj["archives"]
    if len(archives) != len(WEEKS) or [
        (r["id"], r["week"], r["slot"]) for r in items
    ] != [(i + 1, w, s) for i, (w, s) in enumerate((w,s) for w in WEEKS for s in range(1,7))]:
        raise ValueError("Incomplete PM schedule")
    for i, w in enumerate(WEEKS):
        a = archives[i]
        if (a["name"] != f"kp27-pm-sk-sesi-v1/PM-SK-PK-M{w:02d}-30-60.zip" or
            type(a["bytes"]) is not int or not 0 < a["bytes"] < 1_100_000 or
            not re.fullmatch(r"[a-f0-9]{64}", a["sha256"])):
            raise ValueError("Invalid archive")
        expected = {f"M{w:02d}-W{s}" for s in range(1,7)}
        expected |= {f"M{w:02d}-W{s}W{s+1}" for s in range(1,6)}
        if set(a["members"]) != {f"{name}.{fmt}" for name in expected for fmt in ("docx","pdf")}:
            raise ValueError("Wrong archive files")
        for f in a["members"].values():
            if not 8000 <= f["bytes"] <= 2_000_000 or not re.fullmatch(r"[0-9a-f]{64}", f["sha256"]):
                raise ValueError("Wrong file pin")
    for r in items:
        if r["field"] != f"Minggu {r['week']:02d}" or not re.fullmatch(r"[1-3]\.\d\.\d", r["sp"]):
            raise ValueError("Invalid catalog row")
        if r["slot"] == 6 and "pair" in r or r["slot"] < 6 and r.get("pair") != items[r["id"]]["sp"]:
            raise ValueError("Invalid 60-minute partner")
    return obj


@lru_cache(maxsize=1)
def manifest_digest():
    return sha256(INDEX.read_bytes()).hexdigest()


def publication(cfg):
    return read_private_publication(cfg, CONTROL, manifest_digest())


def available_item(row):
    return {k: row[k] for k in ("id","field","title","sp","week","slot")}


def render(read_member, payload, fields, make_pdf):
    minutes = payload["minutes"]
    if type(minutes) is not int or minutes not in (30,60) or payload["school_type"] != "SK":
        raise InvalidSelection("Pilihan ini hanya untuk SK Pendidikan Khas: 30 atau 60 minit.")
    if payload.get("teacher_start") or payload.get("teacher_end"):
        if duration_from_schedule(payload.get("teacher_start"),payload.get("teacher_end")) != minutes:
            raise InvalidSelection("Masa guru tidak sepadan dengan tempoh PdP yang dipilih.")
    r = manifest()["items"][payload["lesson"]-1]
    w, s = r["week"], r["slot"]
    if minutes == 60 and s == 6:
        raise InvalidSelection("Pilih dua waktu berturutan dalam minggu yang sama.")
    name=f"M{w:02d}-W{s}"+(f"W{s+1}" if minutes==60 else "")
    ar=WEEKS.index(w)
    fmt=payload["format"]
    if needs_fields(fields):
        # Existing normal template verifier expects a plain time placeholder.
        # The duration remains explicit in the title when filling that field.
        from docx import Document
        src=read_member(SLUG,(ar,name+".docx"),"docx")[0]
        d=Document(BytesIO(src))
        box=d.tables[0].cell(0,1)
        p=box.paragraphs[4]
        m=re.fullmatch(r"(Masa\s*:\s*_{3,})\s*\((30|60) minit\)", p.text)
        if not m or int(m.group(2))!=minutes or not p.runs:
            raise ValueError("Wrong time placeholder")
        p.runs[0].text=m.group(1)
        for run in p.runs[1:]:
            run.text=""
            run._element.getparent().remove(run._element)
        stream=BytesIO()
        d.save(stream)
        data,expected=fill_word(stream.getvalue(),fields)
        if fmt=="pdf":
            import fitz
            data=make_pdf(data)
            with fitz.open(stream=data,filetype="pdf") as doc:
                rendered=" ".join(doc[0].get_text().split())
                if any(" ".join(v.split()) not in rendered for v in expected if v.isascii()):
                    raise ValueError("Personalized PDF incomplete")
    else:
        data=read_member(SLUG,(ar,name+"."+fmt),fmt)[0]
    return data,f"RPH-PM-PPKI-T1-{name}-{minutes}min.{fmt}"
