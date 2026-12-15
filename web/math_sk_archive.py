"""Serve the approved Mathematics SK Year 3 masters from private Storage."""
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from urllib.request import Request, urlopen
from zipfile import ZipFile
import re

from web.rph_teacher_reflection import clean_reflection

DIGEST = "e3326ac0566fbc6ef355ea88f559e0790f1eae17f762a2400f67ac7cd2ec6a12"
SIZE = 7608962
LABELS = ("Kelas", "Tarikh", "Hari", "Masa", "Bilangan Murid")


@lru_cache(maxsize=1)
def archive_bytes():
    from web_v1_telegram_auth_routes import _config
    from web.pi_696_private_bundle import _settings
    base, key = _settings(_config())
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    path = "/storage/v1/object/authenticated/cikgulaju-materials/rph-premium/matematik-sk/20261202/tahun-3.zip"
    with urlopen(Request(base + path, headers=headers), timeout=30) as response:
        raw = response.read(SIZE + 1)
    if len(raw) != SIZE or sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Incorrect Mathematics Year 3 archive")
    return raw


def render(lesson, fmt, teacher):
    match = re.fullmatch(r"MT3-PDP-(\d{3})", lesson)
    if not match or not 1 <= int(match[1]) <= 111:
        raise ValueError("Invalid Mathematics Year 3 lesson")
    if fmt == "pdf":
        try:
            from web.rpt_word_master_remote import convert
            pdf = convert(render(lesson, "word", teacher).getvalue(), 1)
            if not isinstance(pdf, bytes) or not pdf.startswith(b"%PDF-"):
                raise ValueError("Invalid converted Mathematics PDF")
            return BytesIO(pdf)
        except Exception:
            import logging
            logging.getLogger(__name__).warning("Reviewed Mathematics Year 3 PDF converter unavailable; retain approved PDF")
    folder, ext = ("PDF", "pdf") if fmt == "pdf" else ("Word", "docx")
    with ZipFile(BytesIO(archive_bytes())) as archive:
        raw = archive.read(f"{folder}/Y3_{match[1]}.{ext}")
    day = ""
    when = str(teacher.get("date") or "")
    if when:
        try:
            day = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")[date.fromisoformat(when).weekday()]
        except ValueError:
            pass
    values = tuple(str(v or "") for v in (teacher["class"], when, day, teacher["time"], teacher["students"]))
    reflection = clean_reflection(teacher.get("reflection") or "")
    if not any(values) and not reflection and fmt != "word":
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
        from web.math_sk_house_header import align_reviewed_math_header
        align_reviewed_math_header(doc, 3)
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


available = False


def check_production():
    """Use one synthetic lesson to verify storage, document dependencies and personalization."""
    import logging
    global available
    try:
        teacher = {"class":"3 QA", "date":"2027-02-01", "time":"08:00", "students":"29", "reflection":"Semakan penerbitan."}
        from docx import Document
        import fitz
        word = Document(render("MT3-PDP-111", "word", teacher))
        assert "3 QA" in word.tables[0].cell(0, 1).text
        with fitz.open(stream=render("MT3-PDP-111","pdf",teacher).getvalue(), filetype="pdf") as pdf:
            assert len(pdf) == 1 and "Semakan penerbitan." in pdf[0].get_text()
        available = True
        logging.getLogger("gunicorn.error").info("MATH_SK_ARCHIVE_YEAR3_ACTIVE 111")
    except Exception as exc:
        logging.getLogger("gunicorn.error").warning("MATH_SK_ARCHIVE_YEAR3_PENDING %s",type(exc).__name__)
