"""Personalize a downloaded Transisi RPH without modifying the shared masters."""
import re
import unicodedata
from datetime import date
from io import BytesIO

KEYS = frozenset(("class_name", "date", "start", "end", "students"))
CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
LABELS = ("Kelas:", "Tarikh:", "Masa:", "Bil. murid:")


def validate(payload):
    if not isinstance(payload, dict) or set(payload) != KEYS:
        raise ValueError("Maklumat kelas tidak lengkap.")
    if any(not isinstance(payload[key], str) for key in KEYS):
        raise ValueError("Maklumat kelas tidak sah.")
    cls, dt, a, b, count = (payload[k].strip() for k in
                            ("class_name", "date", "start", "end", "students"))
    if len(cls) > 40 or any(
        not (c.isalnum() or c in " _.-/()" or unicodedata.category(c).startswith("M"))
        for c in cls
    ):
        raise ValueError("Nama kelas tidak sah.")
    if dt:
        if not re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", dt):
            raise ValueError("Tarikh tidak sah.")
        dt = date.fromisoformat(dt)
        if not 2025 <= dt.year <= 2031:
            raise ValueError("Tarikh di luar julat.")
        dt = dt.strftime("%d/%m/%Y")
    if (a or b) and (not (CLOCK.fullmatch(a) and CLOCK.fullmatch(b)) or a >= b):
        raise ValueError("Isi waktu mula dan tamat yang sah.")
    if count and (not re.fullmatch(r"[1-9][0-9]{0,2}", count) or int(count) > 200):
        raise ValueError("Bilangan murid tidak sah.")
    return dict(zip(LABELS, (cls, dt, f"{a} - {b}" if a else "", count)))


def word(raw, fields):
    """Update the exact labelled blanks without replacing styled paragraphs."""
    from docx import Document
    from docx.shared import Pt

    document = Document(BytesIO(raw))
    tables = document.tables[:2]
    seen, paired_runs, standalone = set(), [], []
    label_pattern = r"Kelas:|Tarikh:|Masa:|Bil(?:\.|angan)\s*murid:"
    alternatives = re.compile(
        rf"(?P<label>{label_pattern})\s*(?P<blank>_{{2,}})", re.IGNORECASE)
    single = re.compile(label_pattern, re.IGNORECASE)

    def canonical(label):
        folded = " ".join(label.casefold().split())
        return LABELS[-1] if folded.startswith("bil") else folded.capitalize()

    def register(label):
        key = canonical(label)
        if key in seen:
            raise ValueError("Ruang maklumat kelas berganda.")
        seen.add(key)
        return key

    cells = {}
    for table in tables:
        for row in table.rows[:4]:
            cells.update({x._tc: x for x in row.cells})
    for cell in cells.values():
        is_metadata_cell = any(p.text.strip().casefold() in
                               ("maklumat kelas", "maklumat pdp")
                               for p in cell.paragraphs)
        for paragraph in cell.paragraphs:
            label = paragraph.text.strip()
            # Support conventional house cells where each label has its own
            # editable line rather than a literal underline placeholder.
            if is_metadata_cell and single.fullmatch(label):
                standalone.append((paragraph, register(label)))
                continue
            for run in paragraph.runs:
                found = list(alternatives.finditer(run.text))
                for match in found:
                    register(match.group("label"))
                if found:
                    paired_runs.append(run)

    if seen != set(LABELS):
        raise ValueError("Ruang maklumat kelas tidak sepadan dengan templat.")

    # Keep a long class on its own line rather than leave a lone date
    # beneath its label. Preserve the source font unless the class alone is wide.
    for run in paired_runs:
        after = alternatives.sub(lambda match:
            match.group("label") + " " + (
                fields[canonical(match.group("label"))] or match.group("blank")), run.text)
        if after != run.text:
            if fields["Kelas:"] and len(after) > 48 and "Tarikh:" in after:
                after = re.sub(r" +(?=Tarikh:)", "\n", after, count=1)
                if len(fields["Kelas:"]) > 34:
                    run.font.size = Pt(8.5)
            run.text = after
    for paragraph, key in standalone:
        if fields[key]:
            last = paragraph.runs[-1]
            last.text += " " + fields[key]
    out = BytesIO()
    document.save(out)
    return out.getvalue()


def pdf(custom_word, fields, converter=None):
    if converter is None:
        from web.rpt_word_master_remote import convert
        converter = convert
    import fitz

    result = converter(custom_word, 1, timeout=22)
    with fitz.open(stream=result, filetype="pdf") as doc:
        if len(doc) != 1:
            raise ValueError("RPH Transisi bukan satu muka.")
        page = doc[0]
        if abs(page.rect.width - 595.28) > 2 or abs(page.rect.height - 841.89) > 2:
            raise ValueError("RPH Transisi bukan A4.")
        content = " ".join(page.get_text().split())
        if not all(" ".join(v.split()) in content for v in fields.values() if v):
            raise ValueError("Maklumat kelas tidak dapat disahkan dalam PDF.")
    return result
