"""Optional private header-only edition of the timed SK special-education PM bank."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re

from web.ppki_pi_duration_release import read_private_publication

BASE = "pm-sk-house-v1-base-internal"
FAMILY = "pm-sk-house-v1-family-internal"
SLUGS = (BASE, FAMILY)
CONTROL = "kp27-pm-sk-house-v1/publication.json"
FLAG = "CIKGULAJU_PM_SK_HOUSE_V1"
FILES = {k: Path(__file__).with_name(f"ppki_pm_house_{name}.json")
         for k, name in zip(SLUGS, ("base", "family"))}

@lru_cache(maxsize=2)
def index(slug):
    from web import ppki_pm_duration_release as pm
    original = pm.family_manifest() if slug == FAMILY else pm.manifest()
    data = json.loads(FILES[slug].read_bytes())
    if set(data) != {"archives"}:
        raise ValueError("PM house edition can only replace asset pins")
    if len(data["archives"]) != len(original["archives"]):
        raise ValueError("PM house archives are incomplete")
    for arc, prev in zip(data["archives"], original["archives"]):
        leaf = Path(prev["name"]).name.removesuffix(".zip")
        if (arc["name"] != f"kp27-pm-sk-house-v1/{leaf}-house-v1.zip"
                or arc["members"].keys() != prev["members"].keys()
                or not valid_pin(arc, 1, 1_099_999)
                or any(not valid_pin(m, 8000, 2_000_000) for m in arc["members"].values())):
            raise ValueError("Invalid PM house archive pins")
    return {**original, "archives": data["archives"]}

def valid_pin(pin, minimum, cap):
    return (type(pin["bytes"]) is int and minimum <= pin["bytes"] <= cap
            and bool(re.fullmatch(r"[0-9a-f]{64}", pin["sha256"])))

@lru_cache(maxsize=1)
def digest():
    for slug in SLUGS:
        index(slug)
    return sha256(b"pm-sk-house-v1\0" + b"\0".join(FILES[k].read_bytes() for k in SLUGS)).hexdigest()

def enabled(cfg, account, paid):
    # Keep the optional kill switch but require no additional server variable.
    # The checksum-pinned private marker still controls the entire release.
    if os.getenv(FLAG, "1") != "1":
        return False
    try:
        phase = read_private_publication(cfg, CONTROL, digest())
    except (KeyError, TypeError, ValueError, OSError):
        return False
    return bool(phase and (phase[0] == "live" or (phase[0] == "preview" and paid and phase[1] == account["telegram_user_id"])))

def align_filled_word(raw):
    """Run only after the existing PM personalizer; preserve its output outside the header."""
    from docx import Document
    from docx.shared import Pt
    from docx.text.paragraph import Paragraph

    doc = Document(BytesIO(raw))
    row = doc.tables[0].rows[0]
    if len(row.cells) != 2:
        raise ValueError("Unexpected PM header layout")
    left, right = row.cells
    if len(left.paragraphs) != 3 or len(right.paragraphs) != 6:
        raise ValueError("Unexpected PM header paragraphs")
    subject = left.paragraphs[0]
    if len(subject.runs) != 1 or subject.text != "Pendidikan Moral (Pendidikan Khas) | Tahun 1":
        raise ValueError("Unexpected PM subject")
    if right.paragraphs[0].text != "Maklumat Kelas":
        raise ValueError("Unexpected PM class heading")
    labels = ("Kelas", "Tarikh", "Hari", "Masa", "Bil. Murid")
    values = []
    for p, label in zip(right.paragraphs[1:], labels):
        if not p.runs:
            raise ValueError("Missing PM class field")
        m = re.fullmatch(re.escape(label) + r"\s*:\s*(.*?)\s*", p.runs[0].text)
        if not m or any(r.text and not re.fullmatch(r"\s*\((30|60) minit\)", r.text)
                        for r in p.runs[1:]):
            raise ValueError("Unexpected PM class field")
        value = m[1]
        values.append("" if re.fullmatch(r"_{3,}", value) else value)

    def layout(p, text, stop):
        tabs = p.paragraph_format.tab_stops
        tabs.clear_all()
        tabs.add_tab_stop(Pt(stop))
        p.runs[0].text = text

    clone = deepcopy(subject._p)
    subject._p.addnext(clone)
    layout(subject, "Subjek\t: Pendidikan Moral (Pendidikan Khas)", 38)
    layout(Paragraph(clone, left), "Tahun\t: 1", 38)
    for p, label, value in zip(right.paragraphs[1:], labels, values):
        for run in p.runs[1:]:
            run.text = ""
        layout(p, label + "\t:" + (" " + value if value else ""), 62)
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()
