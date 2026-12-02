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
    apply_final_layout(doc)
    out=BytesIO(); doc.save(out)
    return out.getvalue()


def _replace(p, text):
    if not p.runs:
        p.add_run(text)
    else:
        p.runs[0].text=text
        for r in p.runs[1:]:
            r.text=''

def standard_lines(text):
    import re
    result=[]; previous=None
    for item in re.split(r';\s*(?=\d+\.\d+\.\d+\b)',text):
        item=item.strip()
        m=re.fullmatch(r'(\d+\.\d+\.\d+)\(([ivxl]+)\)\s+(.+?):\s*\(\2\)\s*(.+)',item,re.I|re.S)
        if m:
            code,sub,head,body=m.groups(); key=(code,head)
            if previous!=key: result.append(code+' '+head+':')
            result.append('('+sub+') '+body);previous=key
        else: result.append(item);previous=None
    return '\n'.join(result)

def numbered_groups(text):
    import re
    groups=re.split(r'(?m)^(Aktiviti\s+\d+\s*[–—:-][^\n]+)\n',text)
    if groups[0].strip() or len(groups)!=7:
        raise ValueError('Unexpected activity structure; preserve source for review')
    result=[]
    for i in range(1,len(groups),2):
        heading,body=groups[i:i+2]
        steps=[s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])|(?<=;)\s+(?=(?:[Gg]uru|[Mm]urid|[Ss]eorang|[Pp]asangan)\b)',body) if s.strip()]
        if ' '.join(' '.join(steps).split())!=' '.join(body.split()) or not steps:
            raise ValueError('Activity content mismatch')
        result.append((heading,steps))
    return result

def apply_final_layout(doc):
    """Apply approved layout to the guarded Y2 source; retain teacher-entered text."""
    from copy import deepcopy
    from docx.shared import Pt
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    if len(doc.tables)!=4: raise ValueError('Expected four tables')
    head,standards,activities,footer=doc.tables
    left,right=head.rows[0].cells
    shade=left._tc.xpath('./w:tcPr/w:shd')
    if len(shade)!=1: raise ValueError('Missing subject color')
    pr=right._tc.get_or_add_tcPr()
    for el in pr.xpath('./w:shd'):pr.remove(el)
    pr.append(deepcopy(shade[0]))
    gap=standards._tbl.getnext()
    if gap is None or gap.tag!=qn('w:p') or gap.getnext() is not activities._tbl:
        raise ValueError('Unexpected curriculum/activity gap')
    gap2=activities._tbl.getnext()
    if gap2 is footer._tbl: activities._tbl.addnext(deepcopy(gap))
    elif gap2 is not None and gap2.tag==qn('w:p') and gap2.getnext() is footer._tbl:
        gap2.getparent().replace(gap2,deepcopy(gap))
    else: raise ValueError('Unexpected activity/footer gap')
    for row in standards.rows:
        if row.cells[0].text.strip()=='Standard Pembelajaran':
            c=row.cells[1]
            if len(c.paragraphs)!=1:raise ValueError('Unexpected SP paragraphs')
            _replace(c.paragraphs[0],standard_lines(c.text))
    cell=activities.rows[2].cells[1]
    if activities.rows[2].cells[0].text.strip()!='Aktiviti Utama':raise ValueError('Unexpected activity row')
    groups=numbered_groups(cell.text)
    template=deepcopy(cell.paragraphs[0]._p)
    for p in cell.paragraphs:cell._tc.remove(p._p)
    for i,(title,steps) in enumerate(groups):
        for j,txt in enumerate([title]+[f'{n}.\t{s}' for n,s in enumerate(steps,1)]):
            q=deepcopy(template)
            cell._tc.append(q);p=Paragraph(q,cell)
            _replace(p,txt)
            f=p.paragraph_format
            f.space_before=Pt(3 if i and j==0 else 0);f.space_after=Pt(0);f.line_spacing=1.1
            f.left_indent=Pt(12) if j else None;f.first_line_indent=Pt(-12) if j else None
            if j:f.tab_stops.add_tab_stop(Pt(12))
            for r in p.runs:r.bold=(j==0);r.font.size=Pt(9)
    # Reflection mode must be known before altering teacher-entered text.
    # Preserve the original reflection here; automatic reflection source formatting
    # is a separate pending integration.
    return doc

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
    target=source.with_suffix(".pdf")
    if converter is None:
        # Explicit opt-in for this guarded Y2 RPH only. Do not silently use
        # the old independent PDF writer or send data to any other endpoint.
        if os.environ.get("CIKGULAJU_MATH_Y2_REMOTE_CONVERTER")!="1":
            raise RuntimeError("Word-to-PDF converter unavailable")
        from web import rpt_word_master_remote
        if not rpt_word_master_remote.configured():
            raise RuntimeError("Maths Word-to-PDF converter not configured")
        payload=rpt_word_master_remote.convert(source.read_bytes(),1,timeout=90)
        with fitz.open(stream=payload,filetype="pdf") as pdf:
            if len(pdf)!=1 or any(abs(p.rect.width-595)>2 or abs(p.rect.height-842)>2 for p in pdf):
                raise ValueError("Unexpected RPH PDF page geometry")
        tmp=target.with_name(target.name+".tmp")
        try:
            tmp.write_bytes(payload)
            os.replace(tmp,target)
        finally:
            tmp.unlink(missing_ok=True)
        return str(target)
    with TemporaryDirectory(prefix="cikgulaju-rph-pdf-") as directory:
        root=Path(directory)
        subprocess.run([converter,"-env:UserInstallation="+(root/"profile").as_uri(),
                        "--headless","--convert-to","pdf","--outdir",str(root),
                        str(source.resolve())],check=True,capture_output=True,timeout=90)
        converted=root/target.name
        if not converted.is_file():
            raise RuntimeError("Word-to-PDF conversion did not produce a file")
        with fitz.open(str(converted)) as pdf:
            if len(pdf)!=1 or any(abs(p.rect.width-595)>2 or abs(p.rect.height-842)>2 for p in pdf):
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
