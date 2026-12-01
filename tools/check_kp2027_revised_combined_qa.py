"""Run from repo root: python -m tools.check_kp2027_revised_combined_qa

Checks real source hashes, personalization and preservation of teaching pages.
This does not publish or mark the source approved.
"""
import sys
from pathlib import Path
from io import BytesIO
import fitz
from docx import Document
from PIL import Image, ImageDraw
from unittest.mock import patch
from web.kp2027_year1_rpt_revised_combined import read_review, read_release, ready, document, SUBJECTS, BundleUnavailable
from web.kp2027_four_cover import personalize_pdf
from web.kp2027_year1_rpt_personalize import personalize_docx


def main():
    held = read_review()
    payloads = read_release()
    assert len(held)==len(payloads)==8
    for subject in SUBJECTS:
        assert ready(subject)
        for fmt in ("docx", "pdf"):
            assert document(subject, fmt)==payloads[(subject,fmt)]
            assert held[(subject,fmt)][2]!=payloads[(subject,fmt)][2]
    with patch("web.kp2027_year1_rpt_revised_combined.read_release",side_effect=BundleUnavailable("missing release")):
        for subject in SUBJECTS:
            assert not ready(subject)
            for fmt in ("docx","pdf"):
                try:
                    document(subject,fmt)
                except BundleUnavailable:
                    pass
                else:
                    raise AssertionError("HOLD fallback leaked")
    image = Image.new("RGB", (100, 100), "white")
    ImageDraw.Draw(image).ellipse((5, 5, 95, 95), outline="navy", width=7)
    buf = BytesIO()
    image.save(buf, format="PNG")
    identity = {"school": "SEKOLAH KEBANGSAAN CONTOH", "teacher": "GURU UJIAN CIKGULAJU",
                "state": "SELANGOR", "logo": buf.getvalue()}
    unchanged = 0
    assert len(payloads) == 8
    for (subject, fmt), (original, name, digest) in payloads.items():
        fn = personalize_pdf if fmt == "pdf" else personalize_docx
        assert fn(original, {}) == original
        personalized = fn(original, identity)
        assert personalized != original
        if fmt == "pdf":
            with fitz.open(stream=original, filetype="pdf") as a, fitz.open(stream=personalized, filetype="pdf") as b:
                assert len(a) == len(b)
                text = b[0].get_text()
                assert not any("cikgulaju" in p.get_text().casefold() for p in a)
                assert all(label in text for label in ("Disediakan oleh:", "Disemak oleh:", "Disahkan oleh:"))
                assert all(identity[key] in text for key in ("school", "teacher", "state"))
                assert "VERSI SEMAKAN PELAKSANAAN" in text
                for i in range(1, len(a)):
                    assert a[i].get_pixmap().samples == b[i].get_pixmap().samples, (name, i)
                    unchanged += 1
        else:
            a = Document(BytesIO(original))
            b = Document(BytesIO(personalized))
            text = "\n".join(p.text for p in b.paragraphs[:14])
            assert all(identity[key] in text for key in ("school", "teacher", "state"))
            assert "VERSI SEMAKAN PELAKSANAAN" in text
            assert [t._tbl.xml for t in a.tables] == [t._tbl.xml for t in b.tables]
            assert b.paragraphs[10].text.splitlines()[1:] == ["Disemak oleh:", "Disahkan oleh:"]
            assert "cikgulaju" not in " ".join(p.text for p in a.paragraphs).casefold()
            assert "w:vMerge" in a.tables[0]._tbl.xml
        print("PASS", subject, fmt)
    assert unchanged == 56
    print("All 8 documents passed; 56 non-cover PDF pages identical; HOLD fallback blocked, review package validated.")


if __name__ == "__main__":
    main()
