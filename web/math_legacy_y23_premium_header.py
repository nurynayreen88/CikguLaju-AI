"""Preserve wider left subject box and the complete right teacher box, including Hari."""
from io import BytesIO

def emphasize_word_header(data):
    """Keep the existing premium four-box template; normalize typography only."""
    from docx import Document
    from docx.shared import Pt
    from docx.oxml.ns import qn
    doc=Document(BytesIO(data))
    assert len(doc.tables)==4
    table=doc.tables[0]
    assert len(table.rows)==1 and len(table.columns)==2
    left,right=table.rows[0].cells
    assert table.columns[0].width>table.columns[1].width
    assert [p.text.split("\t",1)[0] for p in left.paragraphs]==["Mata Pelajaran","Tahun/Tingkatan","Tajuk"]
    assert [p.text.split("\t",1)[0] for p in right.paragraphs]==["Kelas","Tarikh","Hari","Masa","Bilangan Murid"]
    original=tuple(c.text for t in doc.tables for row in t.rows for c in row.cells)
    for t in doc.tables:
        for row in t.rows:
            for c in row.cells:
                for paragraph in c.paragraphs:
                    for run in paragraph.runs:
                        run.font.size=Pt(11 if c._tc is left._tc else 9)
                        # Keep the inherited approved font family and activity title emphasis.
                        for tag in ("w:szCs",):
                            node=run._element.find("w:rPr/"+tag,run._element.nsmap)
                            if node is not None:
                                node.set(qn("w:val"),"22" if c._tc is left._tc else "18")
    # Exact approved sample PdP001 Kemas Spacing, 1 December 2026.
    # The source phase labels and activity text are preserved.
    for ti,t in enumerate(doc.tables):
        for row in t.rows:
            for ci,c in enumerate(row.cells):
                for paragraph in c.paragraphs:
                    fmt=paragraph.paragraph_format
                    fmt.space_before=Pt(0 if ti==0 else 2)
                    fmt.space_after=Pt(1 if ti==0 else 2)
                    fmt.line_spacing=1.0 if ti==0 else (1.2 if ti==2 and ci==1 and paragraph.text.lstrip().startswith("Aktiviti 1") else 1.1)
                    if ti==2 and ci==0 and paragraph.text.strip().casefold() in ("set induksi","aktiviti utama","penutup"):
                        for run in paragraph.runs:
                            run.bold=True
    for c,size in ((left,11),(right,9)):
        for paragraph in c.paragraphs:
            after_tab=False
            for run in paragraph.runs:
                if after_tab:
                    run.bold=False
                elif "\t" in run.text:
                    after_tab=True
                elif run.text:
                    run.bold=True
    reflection=[row for t in doc.tables for row in t.rows
                if row.cells[0].text.strip().casefold()=="refleksi"]
    assert len(reflection)==1 and len(reflection[0].cells)==2
    # The reflection row must expand naturally, matching the original table.
    for child in reflection[0]._tr.xpath("./w:trPr/w:trHeight"):
        child.getparent().remove(child)
    assert original==tuple(c.text for t in doc.tables for row in t.rows for c in row.cells)
    out=BytesIO(); doc.save(out)
    return out.getvalue()

def word_to_pdf(path):
    """Convert the exact approved Word document; never recreate PDF content."""
    import shutil
    import subprocess
    from pathlib import Path
    from tempfile import TemporaryDirectory
    import os
    import fitz
    source=Path(path)
    converter=shutil.which("libreoffice") or shutil.which("soffice")
    if converter is None:
        raise RuntimeError("Word-to-PDF converter unavailable")
    target=source.with_suffix(".pdf")
    with TemporaryDirectory(prefix="cikgulaju-rph-pdf-") as directory:
        root=Path(directory)
        subprocess.run([converter,"-env:UserInstallation="+(root/"profile").as_uri(),
                        "--headless","--convert-to","pdf","--outdir",str(root),
                        str(source.resolve())],check=True,capture_output=True,timeout=90)
        converted=root/target.name
        if not converted.is_file():
            raise RuntimeError("Word-to-PDF conversion did not produce a file")
        with fitz.open(str(converted)) as pdf:
            if not len(pdf) or any(abs(p.rect.width-595)>2 or abs(p.rect.height-842)>2 for p in pdf):
                raise ValueError("Unexpected RPH PDF page geometry")
        tmp=target.with_name(target.name+".tmp")
        try:
            tmp.write_bytes(converted.read_bytes())
            os.replace(tmp,target)
        finally:
            tmp.unlink(missing_ok=True)
    return str(target)

def install_private_header(runtime, *, private_qa=False, prepare_input=None):
    """Explicit staging-only install, with exact target guard and rollback."""
    if private_qa is not True:
        raise ValueError("Private QA only")
    from pathlib import Path
    from functools import wraps
    import os
    originals={name:getattr(runtime,name) for name in ("create_word_file","create_pdf_file")}
    def wrap(original,transform):
        @wraps(original)
        def scoped(state,ai_text,cid):
            if state.get("task")!="rph" or state.get("subject")!="Matematik" or state.get("year")!="Tahun 2":
                return original(state,ai_text,cid)
            key=state.get("pdp_sequence_code")
            if key not in {f"MT2-PDP-{n:03d}" for n in range(1,112)}:
                return original(state,ai_text,cid)
            if prepare_input is not None:
                state,ai_text=prepare_input(runtime,state,ai_text)
            result=original(state,ai_text,cid)
            path=Path(result)
            try:
                updated=transform(path.read_bytes())
                # Atomic replace within the same temporary directory.
                tmp=path.with_name(path.name+".header_qa_tmp")
                try:
                    tmp.write_bytes(updated)
                    os.replace(tmp,path)
                finally:
                    tmp.unlink(missing_ok=True)
            except Exception:
                path.unlink(missing_ok=True)
                raise
            return result
        return scoped
    try:
        runtime.create_word_file=wrap(originals["create_word_file"],emphasize_word_header)
        @wraps(originals["create_pdf_file"])
        def scoped_pdf(state,ai_text,cid):
            if state.get("task")!="rph" or state.get("subject")!="Matematik" or state.get("year")!="Tahun 2":
                return originals["create_pdf_file"](state,ai_text,cid)
            if state.get("pdp_sequence_code") not in {f"MT2-PDP-{n:03d}" for n in range(1,112)}:
                return originals["create_pdf_file"](state,ai_text,cid)
            word=runtime.create_word_file(state,ai_text,cid)
            try:
                return word_to_pdf(word)
            finally:
                Path(word).unlink(missing_ok=True)
        runtime.create_pdf_file=scoped_pdf
    except Exception:
        for name,value in originals.items():
            setattr(runtime,name,value)
        raise
    return originals
