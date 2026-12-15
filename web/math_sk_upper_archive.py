"""Year 4–6 exact private archive delivery, separately gated per year."""
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from urllib.request import Request, urlopen
from zipfile import ZipFile
import re

from web.rph_teacher_reflection import clean_reflection

MASTERS = {
    4: (8057184, "5a9c05a535e60e53f2ffdc89136a998ae2d7133e2e45488717ca315aa8fcecb3"),
    5: (8037014, "cc58d48d6ee3521d473b14a36a40841d8bf610892741287f24a948db49d61460"),
    6: (8044283, "6c5fc152db73ff72f48813718e3f7478e03c12fbdd5f7f914da029c0d5443a64"),
}
import os
LABELS = ("Kelas", "Tarikh", "Hari", "Masa", "Bilangan Murid")


@lru_cache(maxsize=3)
def archive_bytes(year):
    from web_v1_telegram_auth_routes import _config
    from web.pi_696_private_bundle import _settings
    size, digest = MASTERS[year]
    base, key = _settings(_config())
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    path = f"/storage/v1/object/authenticated/cikgulaju-materials/rph-premium/matematik-sk/20261202/tahun-{year}.zip"
    with urlopen(Request(base + path, headers=headers), timeout=30) as response:
        raw = response.read(size + 1)
    if len(raw) != size or sha256(raw).hexdigest() != digest:
        raise ValueError("Incorrect Mathematics archive")
    return raw


def render(year, lesson, fmt, teacher):
    match = re.fullmatch(rf"SK27-MATH-Y{year}-L(\d{{3}})", lesson)
    if year not in MASTERS or fmt not in ("word", "pdf") or not match or not 1 <= int(match[1]) <= 117:
        raise ValueError("Invalid Mathematics lesson")
    if year in (4, 5, 6) and fmt == "pdf":
        # Preserve the original paired PDF path if the dedicated converter is
        # temporarily unavailable. Never rebuild from another lesson/source.
        try:
            from web.rpt_word_master_remote import convert
            word = render(year, lesson, "word", teacher)
            pdf = convert(word.getvalue(), 1)
            if not isinstance(pdf, bytes) or not pdf.startswith(b"%PDF-"):
                raise ValueError("Invalid converted Mathematics PDF")
            return BytesIO(pdf)
        except Exception:
            import logging
            logging.getLogger(__name__).warning("Reviewed Mathematics senior primary PDF converter unavailable; retain approved PDF")
    folder, ext = ("PDF", "pdf") if fmt == "pdf" else ("Word", "docx")
    with ZipFile(BytesIO(archive_bytes(year))) as archive:
        raw = archive.read(f"{folder}/{lesson}.{ext}")
    day = ""
    when = str(teacher.get("date") or "")
    if when:
        try:
            day = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")[date.fromisoformat(when).weekday()]
        except ValueError:
            pass
    values = tuple(str(v or "") for v in (teacher["class"], when, day, teacher["time"], teacher["students"]))
    reflection = clean_reflection(teacher.get("reflection") or "")
    if not any(values) and not reflection and not (year in (4, 5, 6) and fmt == "word"):
        return BytesIO(raw)
    if fmt == "word":
        from docx import Document
        doc = Document(BytesIO(raw))
        fields = doc.tables[0].cell(0, 1).paragraphs
        if [p.text.rstrip("\t") for p in fields] != list(LABELS):
            raise ValueError("Unexpected teacher panel")
        for paragraph, value in zip(fields, values):
            paragraph.runs[-1].text = value
        if reflection:
            row = doc.tables[-1].rows[-1]
            if row.cells[0].text.strip() != "Refleksi":
                raise ValueError("Unexpected reflection panel")
            paragraph = row.cells[-1].paragraphs[0]
            paragraph.runs[0].text = reflection
        if year in (4, 5, 6):
            from web.math_sk_house_header import align_reviewed_math_header
            align_reviewed_math_header(doc, year)
        stream = BytesIO()
        doc.save(stream)
        stream.seek(0)
        return stream
    import fitz
    from html import escape
    with fitz.open(stream=raw, filetype="pdf") as doc:
        page = doc[0]
        spans = [s for b in page.get_text("dict")["blocks"] for line in b.get("lines", []) for s in line["spans"]]
        labels = [next(s for s in spans if s["text"] == label and s["bbox"][0] > page.rect.width / 2) for label in LABELS]
        left = max(s["bbox"][2] for s in labels) + 5
        right = max(d["rect"].x1 for d in page.get_drawings()) - 3
        def write(rect, value):
            if value:
                room, scale = page.insert_htmlbox(rect, escape(value).replace("\n", "<br>"), css="* {margin:0;padding:0;font-family:sans-serif;font-size:9pt;line-height:1}", scale_low=0.65)
                if room < 0:
                    raise ValueError("Teacher text exceeds panel")
        if reflection:
            label = next(s for s in spans if s["text"].strip() == "Refleksi")
            body = [s for s in spans if s["bbox"][0] > label["bbox"][2] and s["bbox"][1] >= label["bbox"][1] - 2]
            rect = fitz.Rect(body[0]["bbox"])
            for s in body:
                rect |= fitz.Rect(s["bbox"])
            page.add_redact_annot(rect, fill=False)
            page.apply_redactions(images=0, graphics=0)
            write(fitz.Rect(rect.x0,rect.y0,right,rect.y1+1), reflection)
        for label, value in zip(labels,values):
            box = fitz.Rect(label["bbox"])
            write(fitz.Rect(left,box.y0,right,box.y1+1),value)
        return BytesIO(doc.tobytes(garbage=3, deflate=True))


# Off by default: owner-approved years only, no change to existing native fallback.
active_years = set()

def check_production():
    import logging
    log = logging.getLogger("gunicorn.error")
    requested = set(os.getenv("CIKGULAJU_MATH_SK_ARCHIVE_APPROVED_YEARS", "").split(","))
    for year in MASTERS:
        if str(year) not in requested:
            continue
        try:
            with ZipFile(BytesIO(archive_bytes(year))) as archive:
                expected = {f"{folder}/SK27-MATH-Y{year}-L{i:03d}.{ext}"
                            for folder, ext in (("Word","docx"),("PDF","pdf"))
                            for i in range(1,118)}
                actual = [n for n in archive.namelist() if n.endswith((".docx",".pdf"))]
                if len(actual) != 234 or set(actual) != expected or archive.testzip():
                    raise ValueError("Incomplete or corrupted archive")
            from docx import Document
            import fitz
            teacher = {"class":f"{year} QA","date":"2027-02-01","time":"08:00","students":"29","reflection":"Semakan penerbitan."}
            for i in (1,58,117):
                lesson = f"SK27-MATH-Y{year}-L{i:03d}"
                word = Document(render(year, lesson, "word", teacher))
                if teacher["class"] not in word.tables[0].cell(0,1).text:
                    raise ValueError("Teacher field unavailable")
                with fitz.open(stream=render(year, lesson, "pdf", teacher).getvalue(),filetype="pdf") as pdf:
                    if len(pdf) != 1 or teacher["reflection"] not in pdf[0].get_text():
                        raise ValueError("PDF personalization unavailable")
            active_years.add(year)
            log.info("MATH_SK_ARCHIVE_YEAR%s_ACTIVE 117", year)
        except Exception as exc:
            log.warning("MATH_SK_ARCHIVE_YEAR%s_PENDING %s", year,type(exc).__name__)
