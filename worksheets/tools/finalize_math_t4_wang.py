#!/usr/bin/env python3
"""Non-destructive finalization of the reviewed Batch 04A Wang PDFs.

No live-rate requests. Requires PyMuPDF and the original local PDFs.
Only exact draft text is edited. A batch fails closed if text, font,
layout, or pixels outside the allowed rectangles differ.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile

import fitz

SLUGS = (
    "TAMBAH_WANG", "TOLAK_WANG", "DARAB_WANG", "BAHAGI_WANG",
    "TAMBAH_DAN_TOLAK_WANG", "DARAB_DAN_BAHAGI_WANG",
    "PENGURUSAN_KEWANGAN", "TANGGUNGJAWAB_KEWANGAN",
    "MATA_WANG_ASING", "INSTRUMEN_PEMBAYARAN", "SELESAIKAN_MASALAH_WANG",
)
PREFIX = "CIKGULAJU_LATIHAN_MATH_T4_"
EDITOR = ("Nota editor: jadual kadar bertarikh dalam draf perlu disahkan dengan sumber BNM",
          "sebelum READY.")
FX_FIRST = ("Sumber dalam draf: BNM, kadar pertengahan 27 November 2026, 9 pagi. "
            "Nilai dibundarkan kepada 4 tempat")
FX_SECOND = "perpuluhan."


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def norm(s):
    return " ".join(s.split())


def font_name(s):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"^[A-Z]{6}\+", "", s).lower())


def words(doc):
    return Counter(norm(" ".join(p.get_text() for p in doc)).split())


def exact_span(page, old):
    hits = [s for b in page.get_text("dict")["blocks"] if "lines" in b
            for l in b["lines"] for s in l["spans"] if norm(s["text"]) == norm(old)]
    if len(hits) != 1:
        raise ValueError(f"Expected one exact text span, got {len(hits)}: {old!r}")
    return hits[0]


def source_font(doc, page, span):
    matches = {}
    for row in page.get_fonts(full=True):
        xref, _, _, name, _, *_ = row
        if font_name(name) != font_name(span["font"]):
            continue
        _, _, _, buf = doc.extract_font(xref)
        if buf:
            matches[hashlib.sha256(buf).hexdigest()] = buf
    if len(matches) != 1:
        raise ValueError(f"Exact embedded font unavailable or ambiguous: {span['font']}")
    buf = next(iter(matches.values()))
    return fitz.Font(fontbuffer=buf), buf


def assert_outside_equal(before, after, rects, scale):
    if (before.width, before.height, before.n) != (after.width, after.height, after.n):
        raise ValueError("Page raster dimensions changed")
    width, height, n = before.width, before.height, before.n
    a, b = before.samples, after.samples
    bounds = [(max(0, int(r.x0*scale)-3), max(0, int(r.y0*scale)-3),
               min(width, int(r.x1*scale)+4), min(height, int(r.y1*scale)+4))
              for r in rects]
    for y in range(height):
        intervals = sorted((x0, x1) for x0, y0, x1, y1 in bounds if y0 <= y < y1)
        offset, end = y*width*n, 0
        for x0, x1 in intervals:
            if x0 > end and a[offset+end*n:offset+x0*n] != b[offset+end*n:offset+x0*n]:
                raise ValueError("Unexpected pixel change outside text edit")
            end = max(end, x1)
        if a[offset+end*n:offset+width*n] != b[offset+end*n:offset+width*n]:
            raise ValueError("Unexpected pixel change outside text edit")


def edit(src, dst, edits):
    """edits: list of (zero-based page, exact old span, replacement or empty)."""
    with fitz.open(src) as doc:
        expected = words(doc)
        page_count = len(doc)
        sizes = [(p.rect.width, p.rect.height) for p in doc]
        matrix = fitz.Matrix(2, 2)
        before = [p.get_pixmap(matrix=matrix, alpha=False) for p in doc]
        areas = {}
        operations = {}
        for idx, old, new in edits:
            page = doc[idx]
            if page.rotation:
                raise ValueError("Rotated page not supported")
            span = exact_span(page, old)
            r = fitz.Rect(span["bbox"])
            color = span["color"]
            rgb = ((color >> 16 & 255)/255, (color >> 8 & 255)/255, (color & 255)/255)
            font, buf = source_font(doc, page, span) if new else (None, None)
            if new:
                if any(not font.has_glyph(ord(c)) for c in new if not c.isspace()):
                    raise ValueError("Original font lacks replacement glyph")
                if font.text_length(new, fontsize=span["size"]) > r.width+.5:
                    raise ValueError("Replacement exceeds original text area")
            old_words = Counter(norm(old).split())
            if old_words - expected:
                raise ValueError("Expected original text missing")
            expected.subtract(old_words)
            expected.update(norm(new).split())
            areas.setdefault(idx, []).append(r)
            operations.setdefault(idx, []).append((span, new, rgb, buf))
            # Remove only text; never remove images or vector rules.
            page.add_redact_annot(r, fill=False, cross_out=False)
        for idx, ops in operations.items():
            page = doc[idx]
            page.apply_redactions(images=0, graphics=0, text=0)
            for i, (span, new, color, buf) in enumerate(ops):
                if not new:
                    continue
                name = f"CLFinal{i}"
                page.insert_font(fontname=name, fontbuffer=buf)
                page.insert_text(span["origin"], new, fontname=name,
                                 fontsize=span["size"], color=color)
        doc.save(dst, garbage=4, deflate=True)
    with fitz.open(dst) as out:
        if len(out) != page_count or [(p.rect.width,p.rect.height) for p in out] != sizes:
            raise ValueError("Page count or geometry changed")
        if words(out) != +expected:
            raise ValueError("Extracted words differ from exact expected edit")
        for i, p in enumerate(out):
            assert_outside_equal(before[i], p.get_pixmap(matrix=matrix, alpha=False),
                                 areas.get(i, []), 2)
        all_text = norm(" ".join(p.get_text() for p in out)).casefold()
        if any(x in all_text for x in ("rujukan draf", "sumber dalam draf", "nota editor:", "sebelum ready")):
            raise ValueError("Draft wording remains")
    return {"source":src.name, "source_sha256":digest(src), "sha256":digest(dst),
            "size_bytes":dst.stat().st_size, "pages":page_count,
            "text_verified":True,"pixels_outside_edit_verified":True,
            "manual_visual_review_required":True}


def finalize(source, output):
    if output.exists():
        raise FileExistsError("Output directory exists; no overwrite")
    if not source.is_dir() or not output.parent.is_dir():
        raise ValueError("Source and output parent must exist")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp)/"release"
        stage.mkdir()
        manifest = {}
        for slug in SLUGS:
            name = PREFIX+slug+"_SKEMA.pdf"
            src = source/name
            with fitz.open(src) as doc:
                if len(doc) != 1:
                    raise ValueError(f"Unexpected key page count: {name}")
                rows = [s["text"] for b in doc[0].get_text("dict")["blocks"] if "lines" in b
                        for l in b["lines"] for s in l["spans"]
                        if norm(s["text"]).startswith("Rujukan draf: Buku Teks hlm.")]
            if len(rows) != 1:
                raise ValueError(f"Exact reference line missing: {name}")
            edits = [(0,rows[0],rows[0].replace("Rujukan draf:", "Rujukan:", 1))]
            if slug == "MATA_WANG_ASING":
                edits.extend((0,x,"") for x in EDITOR)
            manifest[name] = edit(src,stage/name,edits)
        name = PREFIX+"MATA_WANG_ASING_MURID.pdf"
        manifest[name] = edit(source/name,stage/name,[
            (1, FX_FIRST, "Sumber: BNM, kadar pertengahan 27 November 2026, 9 pagi. Nilai dibundarkan kepada 4 tempat")])
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        stage.rename(output)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    finalize(a.source,a.output)
