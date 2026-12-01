"""Run from repo root: python -m tools.check_kp2027_four_subject_qa /path/to/QA.zip

Checks real source hashes, personalization and preservation of teaching pages.
This does not publish or mark the source approved.
"""
import sys
from pathlib import Path
from io import BytesIO
import fitz
from docx import Document
from PIL import Image, ImageDraw
from web.kp2027_year1_rpt_four_subject_qa import read_qa_bundle
from web.kp2027_four_cover import personalize_pdf
from web.kp2027_year1_rpt_personalize import personalize_docx


def main(path):
    payloads = read_qa_bundle(Path(path).read_bytes())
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
                assert all(identity[key] in text for key in ("school", "teacher", "state"))
                assert "VERSI SEMAKAN" in text
                for i in range(1, len(a)):
                    assert a[i].get_pixmap().samples == b[i].get_pixmap().samples, (name, i)
                    unchanged += 1
        else:
            a = Document(BytesIO(original))
            b = Document(BytesIO(personalized))
            text = "\n".join(p.text for p in b.paragraphs[:14])
            assert all(identity[key] in text for key in ("school", "teacher", "state"))
            assert "VERSI SEMAKAN" in text
            assert [t._tbl.xml for t in a.tables] == [t._tbl.xml for t in b.tables]
        print("PASS", subject, fmt)
    assert unchanged == 55
    print("All 8 documents passed; 55 non-cover PDF pages identical; status remains HOLD.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Provide the immutable QA ZIP path")
    main(sys.argv[1])
