"""Private ordinary SK Mathematics adapter for the universal catalog.

Called only by the existing authenticated/quota-checked native route.
Explicit year gates default OFF. A migrated year fails closed if a pair is
missing, disabled, corrupt or cannot be personalized; no silent legacy fallback.
"""
from datetime import date
from io import BytesIO
import os
import re
from web.universal_material_catalog import is_visible
from web.universal_material_delivery import download, MaterialUnavailable
from web.universal_material_catalog_store import CatalogStore
from tools.import_materials_universal import PrivateStorage
from web.rph_teacher_reflection import clean_reflection, valid_teacher_fields

FLAG = "CIKGULAJU_UNIVERSAL_MATH_DELIVERY_YEARS"
TYPE_FLAG = "CIKGULAJU_RPH_BLACK_TYPE_MATH_UNIVERSAL"
ORDER_FLAG = "CIKGULAJU_RPH_ORDER_MATH_UNIVERSAL"
LABELS = ("Kelas", "Tarikh", "Hari", "Masa", "Bilangan Murid")

def eligible(year, subject, lesson, route):
    if subject != "MATH" or type(year) is not int or year not in range(2, 7):
        return False
    if year <= 3:
        pattern = rf"MT{year}-PDP-(\d{{3}})"
        expected = "/internal/rph/v1/sequence"
    else:
        pattern = rf"SK27-MATH-Y{year}-L(\d{{3}})"
        expected = "/internal/rph/v1/matematik-sk-2027"
    match = re.fullmatch(pattern, lesson) if isinstance(lesson, str) else None
    return (route == expected and match is not None
            and 1 <= int(match[1]) <= (111 if year <= 3 else 117))

def enabled(year):
    return str(year) in os.getenv(FLAG, "").split(",")

def _compact_reviewed_math_tables(doc):
    """Keep the 9.5 pt house font without splitting the known one-A4 master."""
    from docx.oxml.ns import qn
    if [len(t.rows) for t in doc.tables] != [1, 9, 4, 2]:
        return
    # Only the verified original 1.10 line spacing is tightened to 1.00.
    # Table widths, padding, styles, text and reflections remain unchanged.
    for s in doc.element.xpath(".//w:tbl//w:pPr/w:spacing"):
        if s.get(qn("w:lineRule")) == "auto" and s.get(qn("w:line")) == "264":
            s.set(qn("w:line"), "240")

def _order_reviewed_math_fields(doc):
    """Reorder only exact approved masters; unknown structures stay unchanged."""
    shape = [len(t.rows) for t in doc.tables]
    if shape not in ([1, 8, 4, 2], [1, 9, 4, 2]):
        return
    body = doc.tables[1]
    labels = tuple(r.cells[0].text.strip() for r in body.rows)
    common = ("Standard Kandungan", "Standard Pembelajaran", "Objektif Pembelajaran", "Kriteria Kejayaan")
    if shape[1] == 9:
        common += ("Pengetahuan Sedia Ada",)
    if labels != common + ("Bahan Bantu Mengajar", "EMK / NILAI", "KBAT / PAK21", "Pentaksiran"):
        return
    rows = {r.cells[0].text.strip(): r for r in body.rows}
    rows["Pentaksiran"]._tr.addprevious(rows["Bahan Bantu Mengajar"]._tr)


def personalize(raw, teacher, *, year=None):
    from docx import Document
    if not valid_teacher_fields(teacher):
        raise ValueError("Invalid teacher fields")
    when = str(teacher.get("date") or "")
    day = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")[date.fromisoformat(when).weekday()] if when else ""
    values = tuple(str(x or "") for x in (teacher["class"], when, day, teacher["time"], teacher["students"]))
    reflection = clean_reflection(teacher.get("reflection") or "")
    style = os.getenv(TYPE_FLAG, "1") == "1"
    reorder = os.getenv(ORDER_FLAG, "0") == "1"
    house_header = year in (2, 3, 4, 5, 6)
    if not any(values) and not reflection and not style and not reorder and not house_header:
        return raw
    doc = Document(BytesIO(raw))
    fields = doc.tables[0].cell(0, 1).paragraphs
    if tuple(p.text.rstrip("\t") for p in fields) != LABELS or any(len(p.runs) != 3 for p in fields):
        raise ValueError("Unexpected teacher panel")
    for p, value in zip(fields, values):
        p.runs[-1].text = value
    if reflection:
        row = doc.tables[-1].rows[-1]
        paragraphs = row.cells[1].paragraphs
        if row.cells[0].text.strip() != "Refleksi" or len(paragraphs) != 1 or len(paragraphs[0].runs) != 1:
            raise ValueError("Unexpected reflection panel")
        paragraphs[0].runs[0].text = reflection
    if reorder:
        _order_reviewed_math_fields(doc)
    if style:
        from web.rph_black_type import apply as apply_house_type
        apply_house_type(doc)
        _compact_reviewed_math_tables(doc)
    if house_header:
        from web.math_sk_house_header import align_reviewed_math_header
        align_reviewed_math_header(doc, year)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()

def render(year, lesson, fmt, teacher, *, authorize, storage=None, store=None, converter=None):
    if fmt not in ("word", "pdf") or not enabled(year) or not valid_teacher_fields(teacher):
        raise MaterialUnavailable("Unavailable format or year")
    route = "/internal/rph/v1/sequence" if year <= 3 else "/internal/rph/v1/matematik-sk-2027"
    if not eligible(year, "MATH", lesson, route):
        raise MaterialUnavailable("Invalid Mathematics identity")
    prefix = f"kssr/sk/{year}/matematik/{lesson}/rph/"
    secret = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    catalog = (store or CatalogStore(secret)).load()
    if not all(is_visible(catalog, prefix + f) for f in ("word", "pdf")):
        raise MaterialUnavailable("Pair unavailable")
    storage = storage or PrivateStorage(secret)
    word = download(catalog, storage, prefix + "word", authorize,
                    lambda key, raw: personalize(raw, teacher, year=year))
    if fmt == "word":
        return BytesIO(word)
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter = convert
    # PDF always comes from the same personalized Word, never PDF overlays.
    if authorize(prefix + "pdf") is not True:
        raise PermissionError("PDF denied")
    pdf = converter(word, 1)
    if not isinstance(pdf, bytes) or not pdf.startswith(b"%PDF-"):
        raise MaterialUnavailable("Conversion failed")
    return BytesIO(pdf)

