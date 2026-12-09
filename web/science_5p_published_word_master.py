"""Guarded same-Word PDF conversion for released Science 5P only."""
import os
from web.rph_subject_palette import recolor_rph
from web import rpt_word_master_remote

FLAG = "CIKGULAJU_SCIENCE_5P_WORD_MASTER"
SOURCE_TINTS = ("EAF5F4", "EDF5F4")

def enabled():
    # Opt-in until the actual deployed converter passes the approved release checks.
    return os.getenv(FLAG) == "1"

def document(renderer, year, row, support, fmt, teacher, *, converter=None):
    if year not in (5, 6) or fmt not in ("word", "pdf"):
        raise ValueError("Unsupported Science 5P document")
    # The source renderer retains the exact per-lesson publication gate.
    word = renderer(year, row, support, "word", teacher, published=True)
    word = recolor_rph(word, "SCIENCE", SOURCE_TINTS)
    if fmt == "word":
        return word
    pdf = (converter or rpt_word_master_remote.convert)(word, 1, timeout=25)
    import fitz
    if not isinstance(pdf, bytes) or not pdf.startswith(b"%PDF-"):
        raise ValueError("Invalid Science 5P PDF")
    with fitz.open(stream=pdf, filetype="pdf") as pages:
        if len(pages) != 1:
            raise ValueError("Science 5P pagination mismatch")
        page = pages[0]
        if abs(page.rect.width - 595.28) > 1 or abs(page.rect.height - 841.89) > 1 or not page.get_text().strip():
            raise ValueError("Science 5P A4 mismatch")
    return pdf
