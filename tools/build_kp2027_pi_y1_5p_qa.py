"""Private first four PI KP2027 5P Word-master candidates; never a public route."""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
import fitz
from web.rph_5p_v5_layout import Palette, PHASE_KEYS, render_word

ROOT = Path(__file__).resolve().parents[1]
AUDITS = ROOT / "audits"
COMPANION = "rph_5p_pi_kp2027_y1_batch01_20261203.json"
COMPANION_BLOB = "baf0d3953f55629c49589762bd9e7c196f6d290d"
DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
LABELS = (
    "رانچڠن ڤڠاجرن هارين", "کلس", "تاريخ", "ماس", "بيلڠن موريد",
    "بيدڠ / تاجوق", "ستندرد کندوڠن", "ستندرد ڤمبلاجرن", "اوبجيکتيف",
    "کريتيريا کجاياءن", "اکتيۏيتي ڤدڤ (٥ڤ)", "ڤڠليبتن", "ڤنروکاءن",
    "ڤنرڠن", "ڤڠمبڠن", "ڤنيلاين", "ڤنوتوڤ", "باهن بنتو مڠاجر / ڤاک٢١ / ايمک",
    "ڤموليهن / ڤڠاياءن", "ريفليکسي",
)
PALETTE = Palette("E7F1D9", "F4F8ED", "E7F1D9", "A6B899")


def read_locked(name, expected):
    raw = (AUDITS / name).read_bytes()
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != expected:
        raise ValueError("Locked source changed")
    return json.loads(raw)


def build():
    doc = read_locked(COMPANION, COMPANION_BLOB)
    src = read_locked(doc["source_file"], doc["source_blob"])
    if doc["ready"] is not False or len(doc["records"]) != 4 or len(src["records"]) != 4:
        raise ValueError("Wrong candidate scope")
    for n, (r, c) in enumerate(zip(src["records"], doc["records"]), 1):
        if (c["lesson"] != n or c["source_id"] != r["id"] or c["sp_code"] != r["learning_standard"]["code"]
                or c["ready"] is not False or c["status"] != "QA_HOLD"
                or set(c["phases"]) != set(PHASE_KEYS)):
            raise ValueError("Candidate identity mismatch")
        data = {
            "subject": "PI", "year": 1, "lesson_id": str(n), "curriculum": "KP2027",
            "topic": r["learning_field"] + " / " + r["title"],
            "sk": r["content_standard"]["code"] + " " + r["content_standard"]["text"],
            "sp": r["learning_standard"]["code"] + " " + r["learning_standard"]["text"],
            "objective": c["objective"], "criteria": c["criteria"], "closure": r["closure"],
            "aids_pak21_emk": r["materials"] + "\n" + r["pak21"] + "\n" + r["cross_curricular_element"],
            "remedial_enrichment": "ڤموليهن: " + r["remedial"] + "\nڤڠاياءن: " + r["enrichment"],
            "reflection": "____ موريد منچاڤاي کريتيريا کجاياءن. ____ موريد ممرلوکن بيمبيڠن.",
        }
        for key in ("topic","sk","sp","objective","criteria","closure","aids_pak21_emk","remedial_enrichment","reflection"):
            data[key] = data[key].translate(DIGITS)
        raw = json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
        companion = {k: data[k] for k in ("subject","year","lesson_id","curriculum")}
        companion.update(source_sha256=hashlib.sha256(raw).hexdigest(), phases={k:v.translate(DIGITS) for k,v in c["phases"].items()})
        yield n, data, companion, raw


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve()
    word, pdf, previews = (out / x for x in ("Word", "PDF", "Previews"))
    for folder in (word, pdf, previews):
        folder.mkdir(parents=True, exist_ok=True)
    manifests = []
    for n, data, companion, raw in build():
        for variant, profile in (("blank", {}), ("filled", {"class":"١ امانه","date":"٢٠٢٧-٠١-٠٤","time":"٠٨:٠٠–٠٩:٠٠","students":"٢٥"})):
            name = f"PI-KP2027-5P-{n:03d}-{variant}"
            w = word / (name + ".docx")
            w.write_bytes(render_word(data, companion, source_bytes=raw, palette=PALETTE,
                subject_heading="ڤنديديقن اسلام\nتاهون ١", labels=LABELS, rtl=True, font="Amiri", profile=profile))
            manifests.append({"name":name,"lesson":n,"variant":variant,"ready":False,"status":"QA_HOLD",
                              "source_sha256":companion["source_sha256"],"word_sha256":hashlib.sha256(w.read_bytes()).hexdigest()})
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["libreoffice", "-env:UserInstallation="+Path(tmp).as_uri(), "--headless", "--convert-to", "pdf",
                        "--outdir", str(pdf), *map(str, sorted(word.glob("*.docx")))], check=True, timeout=180)
    for row in manifests:
        f=pdf/(row["name"]+".pdf")
        with fitz.open(f) as doc:
            if len(doc)!=1 or abs(doc[0].rect.width-595.28)>2 or abs(doc[0].rect.height-841.89)>2:
                raise ValueError(row["name"]+": not single A4")
            page=doc[0]
            text=page.get_text()
            if "\ufffd" in text or sum("\u0600"<=ch<="\u06ff" for ch in text)<200:
                raise ValueError(row["name"]+": RTL extraction")
            for x0,y0,x1,y1,*_ in page.get_text("blocks"):
                if x0<5 or y0<5 or x1>page.rect.width-5 or y1>page.rect.height-5:
                    raise ValueError(row["name"]+": outside page")
            page.get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(previews/(row["name"]+".png"))
        row.update(pdf_sha256=hashlib.sha256(f.read_bytes()).hexdigest(), single_a4=True,
                   pdf_from_word=True, visual_review_pending=True)
    (out/"manifest.json").write_text(json.dumps({"ready":False,"records":manifests},indent=2)+"\n")


if __name__ == "__main__":
    main()
