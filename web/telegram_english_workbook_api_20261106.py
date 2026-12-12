"""Private, read-only English Workbook material delivery for matched Lessons.

The repository already contains Year 2–6 workbook page maps and split PDF
sources. Never guess a page from a Lesson number or deliver an entire PDF part.
The Web must authenticate the teacher and bind selection to its source catalog;
this internal endpoint additionally requires the service bearer secret.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re

from flask import Blueprint, Response, jsonify, request
from web.telegram_verified_rpt_rph_bridge import _authorization

ROOT = Path(__file__).resolve().parents[1]
MAX_SOURCE_SIZE = 30 * 1024 * 1024
PDF_PARTS = {
    3: ((1, 80, "y3_workbook_001_080.pdf"),
        (81, 96, "y3_workbook_081_096.pdf")),
    4: ((2, 60, "y4_workbook_002_060.pdf"),
        (61, 110, "y4_workbook_061_110.pdf")),
}

def _workbook_pages(year, lesson, root):
    if year == 5:
        from resources.english.y5.workbook_pdf_router import resolve_lesson
    else:
        from resources.english.y6.workbook_pdf_router import resolve_lesson
    try:
        rows = resolve_lesson(lesson)
    except ValueError:
        return None
    if not 1 <= len(rows) <= 4:
        return None
    pages = [(Path(root) / row["path"], row["part_page"]) for row in rows]
    printed = ", ".join(str(row["printed_page"]) for row in rows)
    return pages, printed


def _material(year: int, lesson: int, *, root=ROOT, paired_reference=False):
    if type(year) is not int or year not in range(1, 7):
        return None
    if type(lesson) is not int or not 1 <= lesson <= 160:
        return None

    if year == 1:
        from web.english_y1_kssr_rph import PLANS
        from resources.english.y1.workbook_verified_map import Y1_WB_VERIFIED_LESSON_MAP

        plan = PLANS.get(lesson)
        if not plan or Y1_WB_VERIFIED_LESSON_MAP.get(lesson) != (plan.page, plan.page):
            return None
        pages = [(Path(root) / "books" / "english" / "y12_workbook_001_040.pdf", plan.page)]
        printed = str(plan.page)
    elif year in (5, 6):
        found = _workbook_pages(year, lesson, root)
        if not found:
            return None
        pages, printed = found
    elif year == 2:
        from resources.english.y2.workbook_download_router import resolve_lesson
        matched = resolve_lesson(lesson, root=root)
        if not matched:
            return None
        path = Path(matched["path"])
        first = matched["part_page_start"]
        last = matched["part_page_end"]
        printed = f"{matched['source_page_start']}–{matched['source_page_end']}"
        pages = [(path, number) for number in range(first, last + 1)]
    else:
        if year == 3:
            from resources.english.y3.workbook_verified_map import (
                Y3_WB_PAIRED_REFERENCE_MAP, Y3_WB_VERIFIED_LESSON_MAP, Y3_WB_WELCOME_PART,
            )

            rec = Y3_WB_VERIFIED_LESSON_MAP.get(lesson)
            if rec is None and paired_reference:
                rec = Y3_WB_PAIRED_REFERENCE_MAP.get(lesson)
        else:
            from resources.english.y4.workbook_verified_map import EN4_WB_VERIFIED

            rec = EN4_WB_VERIFIED.get(lesson)
        if not isinstance(rec, dict) or type(rec.get("pdf")) is not int:
            return None
        # Year 4 chunks are named using printed coordinates, as in Telegram's
        # Workbook sender. The legacy source's PDF coordinate is one lower.
        page = rec["printed"] if year == 4 else rec["pdf"]
        if type(page) is not int:
            return None
        if year == 3 and rec.get("part") == Y3_WB_WELCOME_PART:
            start, filename = 1, Y3_WB_WELCOME_PART
        else:
            parts = [v for v in PDF_PARTS[year] if v[0] <= page <= v[1]]
            if len(parts) != 1:
                return None
            start, _, filename = parts[0]
        path = Path(root) / "books" / "english" / filename
        printed = str(rec.get("printed") or "?")
        pages = [(path, page - start + 1)]
    root_books = (Path(root) / "books" / "english").resolve()
    try:
        if not 1 <= len(pages) <= 4 or any(
            path.is_symlink() or not path.is_file()
            or path.resolve().parent != root_books
            or not 1024 <= path.stat().st_size <= MAX_SOURCE_SIZE
            or type(number) is not int or number < 1
            for path, number in pages
        ):
            return None
    except (OSError, ValueError):
        return None
    return {"pages": pages,
            "label": f"English Tahun {year} • Lesson {lesson:03d} • Buku Aktiviti m/s {printed}"}


def _extract(material):
    """Return only the identified PDF pages, never a whole source book part."""
    from pypdf import PdfReader, PdfWriter
    writer = PdfWriter()
    readers = {}
    for path, number in material["pages"]:
        if path not in readers:
            readers[path] = PdfReader(str(path), strict=True)
        reader = readers[path]
        if reader.is_encrypted or number > len(reader.pages):
            raise ValueError("Workbook mapped PDF page absent")
        writer.add_page(reader.pages[number - 1])
    data = BytesIO()
    writer.write(data)
    result = data.getvalue()
    if not 450 <= len(result) <= 8 * 1024 * 1024 or not result.startswith(b"%PDF-"):
        raise ValueError("Workbook PDF output invalid")
    return result



def _verified_y4_student_main_pages(printed):
    """Parse every explicit main-page token, not only a legacy first-page match.

    A verified range/list must expand to 1–4 consecutive pages. Never extend
    supplementary source ranges or guess missing pages.
    """
    if printed is None:
        return []
    raw = str(printed).strip()
    if not raw or len(raw) > 70:
        return []
    parts = raw.split(",")
    pages = []
    for part in parts:
        match = re.fullmatch(r"\s*([1-9]\d{0,2})(?:\s*[–-]\s*([1-9]\d{0,2}))?\s*", part)
        if not match:
            return []
        first = int(match.group(1))
        last = int(match.group(2) or first)
        if first > 177 or last > 177 or last < first or last - first >= 4:
            return []
        pages.extend(range(first, last + 1))
        if len(pages) > 4:
            return []
    if not pages or pages != list(range(pages[0], pages[-1] + 1)):
        return []
    return pages


def _student_book_material(runtime, year: int, lesson: int, *, root=ROOT):
    """Resolve only Telegram's VERIFIED Y4 main Student Book pages.

    Keep the Telegram main/supplementary page distinction, page-offset
    overrides, and local source-chunk manifest; do not infer pages from Lesson.
    """
    if (year != 4 or type(lesson) is not int or not 1 <= lesson <= 160
            or runtime is None):
        return None
    loader = getattr(runtime, "_en97_units", None)
    resolver = getattr(runtime, "_en34_verified_sb_pages_v25230", None)
    physical_page = getattr(runtime, "_book_physical_page_v25237", None)
    catalog = getattr(runtime, "_EN_LOCAL_BOOK_CHUNKS_V25234", None)
    if (not all(callable(fn) for fn in (loader, resolver, physical_page))
            or not isinstance(catalog, dict)):
        return None
    try:
        source_rows, _ = loader("Tahun 4")
        if not isinstance(source_rows, list):
            return None
        matched = [row for row in source_rows
                   if isinstance(row, dict)
                   and str(row.get("lesson_no", "")).strip() == str(lesson)]
        if len(matched) != 1:
            return None
        source_row = matched[0]
        printed = resolver(source_row, 4)
        # Primary Year 4 SK Scheme of Work, Lesson 43 / Phonics 3,
        # specifies Student Book p.121 (source p.133), not the legacy
        # five-page Unit 3 sweep p.27-31. Correct only this exact,
        # demonstrably mismapped legacy value; other lessons fail closed.
        # https://online.anyflip.com/aecw/prtt/files/basic-html/page133.html
        # L103, L157: Primary Year 4 SK SOW (KPM), Lessons 103/157.
        # https://www.scribd.com/document/774411596/Primary-Year-4-SK-SoW
        original = str(printed).strip()
        if lesson == 43 and re.fullmatch(
            r"27\s*,\s*28\s*,\s*29\s*,\s*30\s*,\s*31", original
        ):
            pages = [121]
        elif lesson == 103 and re.fullmatch(
            r"73\s*,\s*74\s*[–-]\s*75", original
        ):
            # Year 4 SK SOW L103 Activity 5 p.73; p.74-75 belong to L104.
            pages = [73]
        elif lesson == 157 and original == "110":
            # Year 4 SK SOW L157 main option is p.110-111;
            # CLIL p.133 is an alternative, not a third consecutive page.
            pages = [110, 111]
        else:
            pages = _verified_y4_student_main_pages(printed)
        # A main SB activity should never result in the entire book or a
        # supplementary cut-out being exposed as a Lesson download.
        if (not isinstance(pages, list) or not 1 <= len(pages) <= 4
                or any(type(p) is not int or p < 1 for p in pages)
                or pages != list(range(pages[0], pages[-1] + 1))):
            return None
        chunks = catalog.get((4, "textbook"))
        if not isinstance(chunks, (list, tuple)):
            return None
        books = (Path(root) / "books" / "english").resolve()
        state = {"year": "Tahun 4", "subject": "English",
                 "lesson_no": lesson, "_en98_selected_staging_row": source_row}
        selected = []
        for page in pages:
            physical = physical_page(state, "textbook", page)
            if type(physical) is not int or physical < 1:
                return None
            matches = [row for row in chunks
                       if isinstance(row, (tuple, list)) and len(row) == 3
                       and type(row[0]) is int and type(row[1]) is int
                       and row[0] <= physical <= row[1]]
            if len(matches) != 1:
                return None
            start, end, rel = matches[0]
            if (not isinstance(rel, str)
                    or not re.fullmatch(
                        r"books/english/y4_student_(?:001_020|021_100|101_177)\.pdf",
                        rel)):
                return None
            path = Path(root) / rel
            if (path.is_symlink() or not path.is_file()
                    or path.resolve().parent != books
                    or not 1024 <= path.stat().st_size <= 70 * 1024 * 1024):
                return None
            selected.append((path, physical - start))
        span = str(pages[0]) if len(pages) == 1 else f"{pages[0]}–{pages[-1]}"
        return {"parts": selected,
                "label": f"English Tahun 4 • Lesson {lesson:03d} • Student Book m/s {span}"}
    except (OSError, TypeError, ValueError, OverflowError, KeyError, IndexError):
        return None


def _extract_student_book(material):
    from pypdf import PdfReader, PdfWriter
    readers, writer = {}, PdfWriter()
    for path, index in material["parts"]:
        if path not in readers:
            reader = PdfReader(str(path), strict=True)
            if reader.is_encrypted:
                raise ValueError("Encrypted Student Book source")
            readers[path] = reader
        reader = readers[path]
        if not 0 <= index < len(reader.pages):
            raise ValueError("Student Book source page unavailable")
        writer.add_page(reader.pages[index])
    output = BytesIO()
    writer.write(output)
    raw = output.getvalue()
    if not 450 <= len(raw) <= 8 * 1024 * 1024 or not raw.startswith(b"%PDF-"):
        raise ValueError("Student Book excerpt invalid")
    return raw


def create_english_workbook_blueprint(runtime=None):
    bp = Blueprint("telegram_english_workbook_extras_v1", __name__)

    @bp.before_request
    def authorized():
        if not _authorization():
            return jsonify({"error": "Unauthorized"}), 401

    @bp.after_request
    def private_headers(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Authorization"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def _selected_identifiers():
        """Validate source identifiers independently of Workbook availability."""
        if (set(request.args) != {"year", "lesson"}
                or any(len(request.args.getlist(k)) != 1 for k in request.args)):
            return None, None
        raw_year, raw_lesson = request.args["year"], request.args["lesson"]
        if (not re.fullmatch(r"[1-6]", raw_year)
                or not re.fullmatch(r"[1-9][0-9]{0,2}", raw_lesson)):
            return None, None
        return int(raw_year), int(raw_lesson)

    def selected():
        year, lesson = _selected_identifiers()
        if year is None:
            return None, None, None
        return year, lesson, _material(year, lesson)

    @bp.get("/internal/rph/v1/english-extras/workbook")
    def metadata():
        year, lesson, material = selected()
        if not material:
            return jsonify({"available": False}), 404
        try:
            _extract(material)
        except Exception:
            return jsonify({"available": False}), 503
        return jsonify({"source": "telegram-verified-english-workbook-v1",
                        "available": True, "year": year, "lesson": lesson,
                        "title": material["label"], "type": "workbook",
                        "format": "pdf", "status": "VERIFIED_SOURCE"})

    @bp.get("/internal/rph/v1/english-extras/workbook.pdf")
    def download():
        year, lesson, material = selected()
        if not material:
            return jsonify({"error": "Workbook source not mapped"}), 404
        try:
            content = _extract(material)
        except Exception:
            return jsonify({"error": "Workbook PDF source unavailable"}), 503
        response = Response(content, mimetype="application/pdf")
        response.headers["Content-Disposition"] = (
            f'attachment; filename="CikguLaju_English_Y{year}_Lesson_{lesson:03d}_Workbook.pdf"'
        )
        return response


    @bp.get("/internal/rph/v1/english-extras/student-book")
    def student_book_metadata():
        year, lesson = _selected_identifiers()
        material = _student_book_material(runtime, year, lesson)
        if not material:
            return jsonify({"available": False}), 404
        try:
            _extract_student_book(material)
        except Exception:
            return jsonify({"available": False}), 503
        return jsonify({"source": "telegram-verified-english-studentbook-y4-v1",
                        "available": True, "year": year, "lesson": lesson,
                        "title": material["label"], "type": "student_book",
                        "format": "pdf", "status": "VERIFIED_SOURCE"})

    @bp.get("/internal/rph/v1/english-extras/student-book.pdf")
    def student_book_download():
        year, lesson = _selected_identifiers()
        material = _student_book_material(runtime, year, lesson)
        if not material:
            return jsonify({"error": "Student Book source not mapped"}), 404
        try:
            content = _extract_student_book(material)
        except Exception:
            return jsonify({"error": "Student Book excerpt unavailable"}), 503
        response = Response(content, mimetype="application/pdf")
        response.headers["Content-Disposition"] = (
            f'attachment; filename="CikguLaju_English_Y4_Lesson_{lesson:03d}_Student_Book.pdf"'
        )
        return response

    return bp
