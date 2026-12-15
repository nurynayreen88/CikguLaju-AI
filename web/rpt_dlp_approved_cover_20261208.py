"""Approved covers for verified full-standards and paired DLP RPT downloads."""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import logging
import os
import re
from pathlib import Path

_FLAG = "CIKGULAJU_RPT_DLP_APPROVED_COVER"
_ASSET = Path(__file__).resolve().parents[1] / "rpt_2027" / "dlp_covers" / "rbt-2027.pdf"
_ASSET_SHA = "aa7d8f97481428cb464c21cf07d0430233d2a06f62743c93ed62e6d2e671f90c"
_LOG = logging.getLogger(__name__)
PINS = \
{'mathematics_dlp:2': ('cb5abe89179c5499811192abbcd3a814cb524253de432553d40a5d232b3bfc64',),
 'mathematics_dlp:3': ('b2f120b6885ce0a50eac5ecb41868f7977b9840072cc7158d3b48cabd50e1065',
                       '1a9e9cbd783699a9a7d3c3e7ed5894ff57402adba1dfe3c294c9494848f292ab'),
 'mathematics_dlp:4': ('2e872a46ea812bab5ec8fdab01de81d2f9cc0f6102ea11643b96f6df9da7c78c',
                       '5009d97ca75f5b07a102341cfb0f39b2bf727f12715cdd7583499417f22c6df4'),
 'mathematics_dlp:5': ('59056871420492726352fd074a58a83de669d2a76d1b798941146bbd3ab7055d',
                       '6b1f7d4b001402a5c06b2aed777cb307cbe6df01ace99a012d3bd8e922eac5fa'),
 'mathematics_dlp:6': ('7b05bd76a3e1560f4bf6fa15bef19c53ea2d8691cb50f28eae09add367ff473f',
                       '5e0d02f5e845f7a22c899158ffcdff3c27ccf2d868c38a9d81d8fa554222ce80'),
 'science_dlp:2': ('bae5accf305dccde84eca9e7921f58fceee6e77c45ade6ddef6772e81d1e60ea',
                   'dbdf3acf66442161015c80d695bbd3dec313edbdc6140b6d26bd67d3e458f1ff'),
 'science_dlp:3': ('daba772ea747f8929c7b6d1a23588e289b65baddb73d59759cf716b82f6982eb',
                   'c3b63704492873cb12f34eb7c7d43bdcc523f41d3d748a1fd23d78a8ae53f1c4'),
 'science_dlp:4': ('29ee7d72eca2f6d1b4594dc2b36d8b80247a98a79c35d23e33bfcbe13ad5a33d',),
 'science_dlp:5': ('05838cc7317cc892cecf8b7d77316a766eda47e4b4110dcebdbd7c77e352a992',),
 'science_dlp:6': ('de0b82eb36bd0c75dcd54503ecbdfb2f11d8acee0b036db3499abfbc92e2fcc4',
                   '71f11af1559be7fdf2c11f69f7cf1a224b18d83ec78c1e13c4037dca477396f6')}


# These three approved sources have a single display number per teaching
# row. Keep composite and reserve variants unchanged until checked separately.
_SEQUENCE_COUNTS = {"mathematics_dlp:2": 78, "science_dlp:4": 59, "science_dlp:5": 60}
_LESSON_LABEL = re.compile(r"Lesson [0-9]{2,3}")


def _word_without_sequence(doc, key):
    expected = _SEQUENCE_COUNTS[key]
    labels, headings = [], []
    for table in doc.tables:
        if len(table.rows[0].cells) < 2:
            continue
        title = table.rows[0].cells[1]
        if title.text != "Lesson / Unit":
            continue
        runs = [run for p in title.paragraphs for run in p.runs if run.text]
        if len(runs) != 1 or runs[0].text != "Lesson / Unit":
            raise ValueError("Unexpected DLP title column")
        headings.append(runs[0])
        for row in table.rows[1:]:
            p = row.cells[1].paragraphs[0]
            if not re.match(r"Lesson [0-9]{2,3}\b", p.text):
                continue
            runs = [run for run in p.runs if run.text]
            if len(runs) != 2 or not _LESSON_LABEL.fullmatch(runs[0].text) or not runs[1].text.startswith(" "):
                raise ValueError("Unexpected DLP row runs")
            labels.append(tuple(runs))
    if len(labels) != expected:
        raise ValueError("Unexpected DLP row count")
    for prefix, title in labels:
        prefix.text = ""
        title.text = title.text.lstrip(" ")
    for heading in headings:
        heading.text = "Topic / Unit"


def _pdf_without_sequence(out, key):
    """Retain page breaks and redraw only the first line of each marked cell."""
    import fitz
    expected = _SEQUENCE_COUNTS[key]
    plans, seen = [], 0
    for page in list(out)[1:]:
        lines = [line for block in page.get_text("dict")["blocks"] for line in block.get("lines", ())]
        heading = [sp for line in lines for sp in line["spans"]
                   if sp["text"] == "Lesson / Unit" and 150 < sp["bbox"][0] < 175 and sp["bbox"][1] < 90]
        if not heading:
            continue
        if len(heading) != 1:
            raise ValueError("Unexpected PDF DLP title column")
        title = heading[0]
        edits = [(fitz.Rect(title["bbox"]), title, "Topic / Unit", title["origin"][0] + 1, "hebo")]
        for line in lines:
            if not 124.6 < line["bbox"][0] < 124.9:
                continue
            head, *tail = line["spans"]
            if not _LESSON_LABEL.fullmatch(head["text"]):
                continue
            if len(tail) != 1 or tail[0]["font"] != "LiberationSans" or not tail[0]["text"].strip():
                raise ValueError("Unexpected PDF DLP row")
            first = tail[0]
            edits.append((fitz.Rect(head["bbox"]) | fitz.Rect(first["bbox"]), first,
                          first["text"].strip(), head["origin"][0], "helv"))
            seen += 1
        plans.append((page.number, edits))
    if seen != expected or not plans:
        raise ValueError("Unexpected DLP PDF lesson count")
    for number, edits in plans:
        page = out[number]
        for box, *_ in edits:
            page.add_redact_annot(box, fill=False, cross_out=False)
        page.apply_redactions(images=0, graphics=0, text=0)
        for _, span, replacement, left, font in edits:
            c = span["color"]
            rgb = tuple(((c >> shift) & 255) / 255 for shift in (16, 8, 0))
            page.insert_text((left, span["origin"][1]), replacement,
                             fontsize=span["size"], fontname=font, color=rgb)


_PAIRED_COUNTS = dict.fromkeys((f"mathematics_dlp:{y}" for y in (3, 4, 5, 6)), 101)
_PAIRED_COUNTS.update(dict.fromkeys((f"science_dlp:{y}" for y in (2, 3, 6)), 70))
_PAIRED_TAG = re.compile(r'(?<!\w)(?:Session [0-9]+ )?([LR])([0-9]{2,3})(?: \(part ([0-9]+)\))?:\s*(?:(Lesson|Review) ([0-9]{2,3})\s+)?')
_PAIRED_RESERVE = re.compile(r'^Session [0-9]+ (Reserve / PBD\b.*)$')
_REMAINING_NUMBER = re.compile(r'\b(?:Lesson|Review) [0-9]{2,3}\b')
def _paired_text(s):
    return re.sub(r"(?<=\w)- (?=\w)", "-", " ".join(s.split()))
def _paired_title(s):
    if not s.startswith("Session "):
        return s
    reserve=_PAIRED_RESERVE.fullmatch(s)
    if reserve:
        return reserve[1]
    def fix(m):
        typ,id,part,tag,duplicate=m.groups()
        if typ=='L' and tag != 'Lesson':
            raise ValueError(f'Missing paired Lesson: {s}')
        if duplicate and duplicate!=id:
            raise ValueError(f'Mismatched display IDs: {s}')
        return (f"Part {part}: " if part else "") + ("Review " if tag == "Review" else "")
    clean=_PAIRED_TAG.sub(fix,s).strip()
    if clean.startswith("Session ") or _REMAINING_NUMBER.search(clean):
        raise ValueError(f'Unrecognized display marker: {s}')
    return clean

def _paired_groups(p):
    if not any(heading in p.get_text() for heading in ("Lesson / Unit", "Topic / Unit")):
        return []
    coll=[l for bl in p.get_text('dict')['blocks'] for l in bl.get('lines',[]) if 124.6 < l['bbox'][0] < 124.9]
    result=[]
    for l in sorted(coll,key=lambda l:l['bbox'][1]):
        if not result or not (9.6<=l['bbox'][1]-result[-1][-1]['bbox'][1]<=10):
            result.append([])
        result[-1].append(l)
    return result


def _is_paired_source(key, digest):
    return key in _PAIRED_COUNTS and digest == PINS[key][-1]


def _paired_word_without_sequence(doc, key):
    titles, headings = [], []
    for table in doc.tables:
        if len(table.rows[0].cells) < 2:
            continue
        heading = table.rows[0].cells[1]
        if heading.text != "Lesson / Unit":
            continue
        runs = [r for p in heading.paragraphs for r in p.runs if r.text]
        if len(runs) != 1:
            raise ValueError("Unexpected paired DLP heading")
        headings.append(runs[0])
        for row in table.rows[1:]:
            cell = row.cells[1]
            t = cell.text
            found = [r for p in cell.paragraphs for r in p.runs if r.text]
            if not t.startswith("Session ") or len(found) != 1 or found[0].text != t:
                raise ValueError("Unexpected paired DLP title cell")
            titles.append((found[0], _paired_title(t)))
    if len(titles) != _PAIRED_COUNTS[key]:
        raise ValueError("Unexpected paired DLP timetable size")
    for run, t in titles:
        run.text = t
    for heading in headings:
        heading.text = "Topic / Unit"


def _merge_week_cells(doc, key):
    """Make existing week/date groupings actual vertical Word cells."""
    expected = 101 if key.startswith("mathematics_dlp:") else 70
    week_rows, spans, dates = 0, [], []
    for table in doc.tables:
        if not table.rows or " ".join(table.rows[0].cells[0].text.split()) != "Week / Date (A / B)":
            continue
        start = None
        for i, row in enumerate(table.rows[1:], 1):
            physical = row._tr.tc_lst[0]
            if physical.xpath("./w:tcPr/w:vMerge"):
                raise ValueError("Paired DLP week cells already use an unexpected merge")
            cell = row.cells[0]
            value = cell.text.strip()
            week_rows += 1
            if not value:
                if start is None:
                    raise ValueError("Unanchored paired DLP week")
                continue
            lines = value.splitlines()
            if (len(lines) != 3 or not re.fullmatch(r"Week [0-9]{2}", lines[0])
                    or not lines[1].startswith("A ") or not lines[2].startswith("B ")):
                raise ValueError("Unexpected paired DLP week/date text")
            if start is not None:
                spans.append((table, start, i - 1))
            start = i
            dates.append(lines[0])
        if start is not None:
            spans.append((table, start, len(table.rows) - 1))
    if week_rows != expected or len(dates) != 35 or len(set(dates)) != 35:
        raise ValueError("Unexpected paired DLP week or lesson count")
    for table, start, end in spans:
        if start == end:
            continue
        first = table.rows[start].cells[0]
        original = first.text
        if first.merge(table.rows[end].cells[0]).text != original:
            raise ValueError("Paired DLP merge affected week text")


def _wrap_title(text, font, size, width):
    buffer, result = "", []
    for word in text.split():
        test = (buffer + " " + word).strip()
        if buffer and font.text_length(test, fontsize=size) > width:
            result.append(buffer)
            buffer = word
        else:
            buffer = test
        if font.text_length(buffer, fontsize=size) > width:
            raise ValueError("Paired DLP title word exceeds column")
    return result + [buffer]


def _paired_pdf_without_sequence(out, key):
    import fitz
    font = fitz.Font("helv")
    plans, total = [], 0
    for page in list(out)[1:]:
        groups = _paired_groups(page)
        if not groups:
            continue
        heads = [sp for block in page.get_text("dict")["blocks"] for line in block.get("lines", ())
                 for sp in line["spans"] if sp["text"] == "Lesson / Unit"
                 and 150 < sp["bbox"][0] < 175 and sp["bbox"][1] < 90]
        if len(heads) != 1:
            raise ValueError("Unexpected paired DLP PDF heading")
        title = heads[0]
        remove = [fitz.Rect(title["bbox"])]
        edits = [(title, "Topic / Unit", "hebo", title["origin"][0] + 1)]
        for lines in groups:
            current = _paired_text(" ".join("".join(sp["text"] for sp in line["spans"]) for line in lines))
            if not current.startswith("Session "):
                continue
            normalized = _paired_title(current)
            spans = [line["spans"] for line in lines]
            if any(len(row) != 1 or row[0]["font"] != "LiberationSans" or row[0]["size"] != 8.5 for row in spans):
                raise ValueError("Unexpected paired DLP PDF title text")
            wrapped = _wrap_title(normalized, font, 8.5, 121)
            if len(wrapped) > len(lines):
                raise ValueError("Paired DLP title exceeds row height")
            for row in spans:
                remove.append(fitz.Rect(row[0]["bbox"]))
            edits.extend((row[0], line, "helv", row[0]["origin"][0]) for row,line in zip(spans,wrapped))
            total += 1
        plans.append((page.number, remove, edits))
    if total != _PAIRED_COUNTS[key]:
        raise ValueError("Unexpected size of paired DLP PDF")
    for n, remove, edits in plans:
        page = out[n]
        for rect in remove:
            page.add_redact_annot(rect, fill=False, cross_out=False)
        page.apply_redactions(images=0, graphics=0, text=0)
        page.insert_font(fontname="DlpTitleText", fontbuffer=font.buffer)
        for span, text, fontname, left in edits:
            c = span["color"]
            rgb = tuple(((c >> shift) & 255) / 255 for shift in (16, 8, 0))
            page.insert_text((left, span["origin"][1]), text, fontsize=span["size"], fontname="DlpTitleText" if fontname == "helv" else fontname, color=rgb)


def enabled(key):
    return key in PINS and os.environ.get(_FLAG) == "1"


@lru_cache(maxsize=1)
def _covers():
    raw = _ASSET.read_bytes()
    if sha256(raw).hexdigest() != _ASSET_SHA:
        raise ValueError("DLP cover asset mismatch")
    return raw


def _old_cover(page, key):
    subject, year = key.split(":")
    title = "MATHEMATICS" if subject == "mathematics_dlp" else "SCIENCE"
    line = " ".join(page.get_text().split())
    expected = ("LOGO SEKOLAH RANCANGAN PENGAJARAN TAHUNAN 2027 NAMA SEKOLAH "
                "__________________________________________ NAMA GURU "
                f"__________________________________________ {title} (DLP) | YEAR {year}")
    # Legacy covers have additional schedule notes; do not discard them.
    return line == expected and not page.rotation and not page.first_link and not page.first_annot and not page.first_widget


def _insert_cover(out, key, identity):
    import fitz
    from web.kp2027_year1_rpt_personalize import _identity_fields
    from web.rpt_approved_cover_20261201 import _fill

    subject, year = key.split(":")
    n = int(year)-2+(5 if subject == "science_dlp" else 0)
    label = "SAINS" if subject == "science_dlp" else "MATEMATIK"
    school, teacher, _, logo = _identity_fields(identity or {})
    with fitz.open(stream=_covers(), filetype="pdf") as covers:
        if len(covers) != 10:
            raise ValueError("DLP cover bundle incomplete")
        out.insert_pdf(covers, from_page=n, to_page=n)
    p = out[0]
    if len(out) != 1 or f"{label} (DLP) TAHUN {year}" not in " ".join(p.get_text().split()):
        raise ValueError("DLP cover selection mismatch")
    if logo:
        p.insert_image(fitz.Rect(p.rect.width/2-32,75,p.rect.width/2+32,143),stream=logo,keep_proportion=True)
    _fill(p,(65,149,p.rect.width-65,181),school,20,"center")
    _fill(p,(348,406,607,433),teacher,12,"left")
    return bool(school),bool(teacher),bool(logo)


def pdf_cover(raw, key, digest, account, paid, *, flexible=False):
    if not enabled(key) or digest not in PINS[key]:
        return None
    if not flexible and sha256(raw).hexdigest() != digest:
        return None
    try:
        import fitz
        with fitz.open(stream=raw,filetype="pdf") as src, fitz.open() as out:
            if len(src)<2 or src.get_toc() or src.embfile_count() or not _old_cover(src[0],key):
                return None
            identity = None
            if paid:
                from web_v1_telegram_auth_routes import _config
                from web.rpt_school_cover import school_identity
                cfg = _config()
                if not cfg or cfg.get("account_backend") != "supabase":
                    return None
                identity = school_identity(cfg,account["telegram_user_id"],allow_teacher_only=True)
            tags = _insert_cover(out,key,identity)
            out.insert_pdf(src,from_page=1)
            out.set_metadata(src.metadata)
            if key in _SEQUENCE_COUNTS or _is_paired_source(key, digest):
                # Work on a copy so an unknown layout keeps the approved cover
                # and original content instead of losing formatting or access.
                try:
                    with fitz.open(stream=out.tobytes(), filetype="pdf") as formatted:
                        if key in _SEQUENCE_COUNTS:
                            _pdf_without_sequence(formatted, key)
                        else:
                            _paired_pdf_without_sequence(formatted, key)
                        return formatted.tobytes(garbage=4,deflate=True),tags
                except Exception:
                    _LOG.warning("DLP numbering layout unknown; retaining approved original tables")
            if len(src)!=len(out):
                raise ValueError("DLP body length changed")
            return out.tobytes(garbage=4,deflate=True),tags
    except Exception:
        _LOG.warning("Approved DLP PDF cover unavailable; retaining existing download")
        return None


def word_cover(original, pdf, lock, key, identity):
    if not enabled(key) or sha256(pdf).hexdigest() not in PINS[key]:
        return None
    try:
        import fitz
        from docx import Document
        from docx.oxml.ns import qn
        from zipfile import ZipFile
        from web.rpt_native_word_cover import cover_png

        doc=Document(BytesIO(original))
        anchors=doc.paragraphs[0]._p.xpath(".//wp:anchor")
        pics=doc._element.xpath(".//a:blip")
        if len(anchors)!=1 or len(pics)!=1:
            return None
        blips=anchors[0].xpath(".//a:blip")
        if len(blips)!=1:
            return None
        part=doc.part.related_parts[blips[0].get(qn("r:embed"))]
        if part.content_type!="image/png" or part.blob!=cover_png(pdf,lock,key):
            return None
        with fitz.open(stream=pdf,filetype="pdf") as src, fitz.open() as result:
            if not _old_cover(src[0],key):
                return None
            _insert_cover(result,key,identity)
            png=result[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png")
        body = None
        if key in _SEQUENCE_COUNTS or _is_paired_source(key, sha256(pdf).hexdigest()):
            try:
                from lxml import etree
                if key in _SEQUENCE_COUNTS:
                    _word_without_sequence(doc, key)
                else:
                    _paired_word_without_sequence(doc, key)
                body = etree.tostring(doc._element, encoding="UTF-8",
                                      xml_declaration=True, standalone=True)
            except Exception:
                _LOG.warning("DLP Word numbering layout unknown; retaining approved original tables")
        if body is not None:
            try:
                _merge_week_cells(doc, key)
                body = etree.tostring(doc._element, encoding="UTF-8",
                                      xml_declaration=True, standalone=True)
            except Exception:
                _LOG.warning("DLP week layout unknown; retaining existing week groups")
        # Preserve all other package members, including fonts, styles, and relations.
        member=str(part.partname).lstrip("/")
        out=BytesIO()
        with ZipFile(BytesIO(original)) as a,ZipFile(out,"w") as b:
            for entry in a.infolist():
                data = png if entry.filename == member else body if body is not None and entry.filename == "word/document.xml" else a.read(entry)
                b.writestr(entry,data)
        return out.getvalue()
    except Exception:
        _LOG.warning("Approved DLP Word cover unavailable; retaining existing download")
        return None
