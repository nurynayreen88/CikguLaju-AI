"""Offline smoke tests for the unexposed Matematik SJKC runtime."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import fitz
from web import kp2027_math_sjkc_y1 as bank

def convert(word, pages, timeout=45):
    with TemporaryDirectory(prefix="math-sjkc-test-") as root:
        root=Path(root)
        src=root/"input.docx"
        src.write_bytes(word)
        subprocess.run(["libreoffice","-env:UserInstallation="+(root/"profile").as_uri(),
            "--headless","--convert-to","pdf","--outdir",str(root),str(src)],
            check=True,timeout=timeout,capture_output=True)
        pdf=(root/"input.pdf").read_bytes()
    with fitz.open(stream=pdf,filetype="pdf") as doc:
        assert len(doc)==pages
    return pdf

def main(output):
    assert bank.FLAG=="CIKGULAJU_KP2027_MATH_SJKC_Y1_ENABLED"
    assert bank.RPT_FLAG=="CIKGULAJU_KP2027_MATH_SJKC_Y1_RPT_ENABLED"
    assert bank.CODE=="math_sjkc"
    rows=bank.inventory()
    assert list(rows)==list(range(1,126))
    assert len(bank.public_items(rows))==125
    for bad in (0,126,"1",True):
        try:
            bank.render_pair(bad,{},converter=convert)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid lesson accepted")
    output.mkdir(parents=True,exist_ok=True)
    base={"teacher_class":"1 QA","teacher_date":"2027-01-04",
          "teacher_start":"08:00","teacher_end":"08:30","teacher_students":"25"}
    for n in (1,24,48,85,125):
        for manual in (False, True):
            fields=dict(base)
            if manual:
                fields.update(reflection_mode="manual",reflection="Refleksi ujian guru.")
            word,pdf=bank.render_pair(n,fields,converter=convert)
            stem=output/f"PDP{n:03d}-{'manual' if manual else 'auto'}"
            stem.with_suffix(".docx").write_bytes(word)
            stem.with_suffix(".pdf").write_bytes(pdf)
    word,pdf=bank.render_rpt({"school":"SJKC Ujian","teacher":"Guru Ujian"},converter=convert)
    with fitz.open(stream=pdf,filetype="pdf") as doc:
        text=doc[0].get_text()
        assert "SJKC Ujian" in text and "Guru Ujian" in text
    (output/"RPT.docx").write_bytes(word)
    (output/"RPT.pdf").write_bytes(pdf)
    print("MATH_SJKC_RUNTIME_QA_PASS samples=10 rpt=1 invalid_ids=4")

if __name__=="__main__":
    import sys
    main(Path(sys.argv[1]))
