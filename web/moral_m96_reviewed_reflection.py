"""Web-only reflection overlay for already-verified KSSR SK Moral m96 Word."""
from io import BytesIO

from web.moral_rpt_rph_source import VARIANT, load_plan


def applicable(selection):
    year, lesson = selection.get("year"), selection.get("lesson")
    return (
        selection.get("subject") == "MORAL"
        and selection.get("source") == "existing-standalone-rph"
        and selection.get("source_variant") == VARIANT
        and type(year) is int and 2 <= year <= 6
        and type(lesson) is int and 1 <= lesson <= 96
        and selection.get("selection") == f"m96-{year}-{lesson:03d}"
    )


def clean(value):
    return " ".join(value.split())


def parts(plan):
    criterion = clean(plan["fields"]["KRITERIA KEJAYAAN"])
    if not 12 <= len(criterion) <= 380:
        raise ValueError("Incomplete Moral criterion")
    return (
        f"[  ] murid mencapai kriteria: {criterion.rstrip('.')}.",
        "[  ] murid belum mencapai kriteria.",
        "Susulan: Bimbing semula bahagian yang belum dikuasai dan semak dengan satu situasi sepadan.",
    )


def _align_header(cells):
    from docx.shared import Twips

    fields = (
        ("Mata Pelajaran", "Tahun/Tingkatan", "Tajuk"),
        ("Kelas", "Tarikh", "Hari", "Masa", "Bilangan Murid"),
    )
    for cell, labels, value_position in zip(cells, fields, (2050, 1430)):
        if len(cell.paragraphs) != len(labels):
            raise ValueError("Incomplete Moral header")
        for paragraph, expected in zip(cell.paragraphs, labels):
            runs = paragraph.runs
            if (paragraph.text.partition("\t")[0] != expected or len(runs) != 3
                    or runs[0].text != expected or runs[1].text != "\t"
                    or paragraph.text.count("\t") != 1):
                raise ValueError("Unexpected Moral header style")
            tabs = paragraph.paragraph_format.tab_stops
            tabs.clear_all()
            tabs.add_tab_stop(Twips(value_position))
            runs[1].text = "\t:" + (" " if runs[2].text else "")


def reformat(word, selection):
    """Format verified Moral Word with a separately gated activity pilot."""
    if not applicable(selection):
        return word
    from docx import Document

    teacher = selection.get("teacher") or {}
    plan = load_plan(selection["year"], selection["lesson"])
    if plan is None or selection.get("unit") != plan["unit"]:
        raise ValueError("Wrong Moral session")
    doc = Document(BytesIO(word.getvalue()))
    if len(doc.tables) != 4 or len(doc.tables[0].rows) != 1:
        raise ValueError("Unexpected Moral Word layout")
    header = doc.tables[0].rows[0].cells
    if len(header) != 2 or "Pendidikan Moral" not in header[0].text or f"Tahun {selection['year']}" not in header[0].text:
        raise ValueError("Wrong Moral Word identity")
    hits = {}
    for table in (doc.tables[1], doc.tables[3]):
        for row in table.rows:
            if len(row.cells) != 2:
                raise ValueError("Unexpected Moral Word row")
            label, value = row.cells
            hits.setdefault(clean(label.text).casefold().rstrip(":"), []).append(value)
    criteria = hits.get("kriteria kejayaan", [])
    reflections = hits.get("refleksi", [])
    if len(criteria) != 1 or len(reflections) != 1 or clean(criteria[0].text) != clean(plan["fields"]["KRITERIA KEJAYAAN"]):
        raise ValueError("Moral criterion or reflection not verified")
    for name, field in (("standard kandungan", "STANDARD KANDUNGAN"), ("standard pembelajaran", "STANDARD PEMBELAJARAN")):
        values = hits.get(name, [])
        norm = lambda text: clean(text.replace(";", " ").replace("|", " "))
        if len(values) != 1 or norm(values[0].text) != norm(plan["fields"][field]):
            raise ValueError("Moral Word standards differ")
    _align_header(header)
    from web.moral_m96_t2_activity_pilot import apply
    from web.moral_m96_t2_paired_word import apply_paired_word
    paired_plan = apply_paired_word(doc, plan, selection, hits)
    if paired_plan is plan:
        apply(doc, plan, selection)
    plan = paired_plan
    if teacher.get("reflection") or teacher.get("reflection_mode") == "manual":
        out = BytesIO()
        doc.save(out)
        out.seek(0)
        return out
    paras = reflections[0].paragraphs
    if len(paras) != 1 or not paras[0].runs or paras[0]._p.xpath(".//w:drawing|.//w:object|.//w:pict|.//w:fldSimple|.//w:hyperlink"):
        raise ValueError("Unsupported Moral reflection cell")
    runs = paras[0].runs
    runs[0].text = "\n".join(parts(plan))
    for run in runs[1:]:
        run.text = ""
    out = BytesIO()
    doc.save(out)
    out.seek(0)
    return out
