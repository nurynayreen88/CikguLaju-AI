"""Preserve wider left subject box and the complete right teacher box, including Hari."""
from io import BytesIO

def emphasize_word_header(data, *, single_table=False):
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
    if single_table:
        apply_single_table(doc)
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


def apply_single_table(doc):
    """Strict single-table layout; preserve all body content and teacher values."""
    from copy import deepcopy
    from docx.shared import Cm, Pt
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    if len(doc.tables)!=4:
        raise ValueError('Expected reviewed four-table source')
    header, standards, activities, footer = doc.tables
    if len(header.rows)!=1 or len(activities.rows)!=4:
        raise ValueError('Unexpected source rows')
    left,right=header.rows[0].cells
    if [p.text.split('\t',1)[0] for p in left.paragraphs]!=['Mata Pelajaran','Tahun/Tingkatan','Tajuk']:
        raise ValueError('Unexpected source identity')
    if [p.text.split('\t',1)[0] for p in right.paragraphs]!=['Kelas','Tarikh','Hari','Masa','Bilangan Murid']:
        raise ValueError('Unexpected teacher fields')
    if [r.cells[0].text for r in activities.rows]!=['Fasa','Set Induksi','Aktiviti Utama','Penutup']:
        raise ValueError('Unexpected phases')
    if any(r.cells[2].text.strip() for r in activities.rows[1:]):
        raise ValueError('Nonempty remarks must not be dropped')
    if [r.cells[0].text for r in footer.rows]!=['Pemulihan / Pengayaan','Refleksi']:
        raise ValueError('Unexpected footer')
    identity=[p.text.split('\t',1)[1] for p in left.paragraphs]
    profile=[p.text for p in right.paragraphs]
    data=[(r.cells[0],r.cells[1]) for r in standards.rows]+[(r.cells[0],r.cells[1]) for r in activities.rows[1:]]+[(r.cells[0],r.cells[1]) for r in footer.rows]
    expected=[(a.text,b.text) for a,b in data]
    table=doc.add_table(rows=2+len(data),cols=3)
    table.style=standards.style; table.autofit=False; table.alignment=WD_TABLE_ALIGNMENT.CENTER
    for i,w in enumerate([5.30,4.075,9.375]):
        table.columns[i].width=Cm(w)
        for row in table.rows:row.cells[i].width=Cm(w)
    oldpr=standards._tbl.tblPr
    for tag in ('tblBorders','tblCellMar'):
        el=oldpr.find(qn('w:'+tag))
        if el is not None:table._tbl.tblPr.append(deepcopy(el))
    pr=table._tbl.tblPr
    for el in pr.xpath('./w:tblBorders'):pr.remove(el)
    borders=OxmlElement('w:tblBorders')
    for edge in ('top','left','bottom','right','insideH','insideV'):
        el=OxmlElement('w:'+edge);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'A5A1B5');borders.append(el)
    pr.append(borders)
    def copy_paras(dest,src):
        for p in dest.paragraphs:dest._tc.remove(p._p)
        for p in src.paragraphs:dest._tc.append(deepcopy(p._p))
        shade=src._tc.xpath('./w:tcPr/w:shd')
        if shade:dest._tc.get_or_add_tcPr().append(deepcopy(shade[0]))
    def text(cell,value,bold=False,size=9):
        cell.text='';p=cell.paragraphs[0];p.paragraph_format.space_before=Pt(2);p.paragraph_format.space_after=Pt(2);r=p.add_run(value);r.bold=bold;r.font.name='Arial';r.font.size=Pt(size)
    a=table.cell(0,0).merge(table.cell(0,1));b=table.cell(0,2)
    copy_paras(a,right);copy_paras(b,left)
    for p in b.paragraphs[2:]:b._tc.remove(p._p)
    for p in b.paragraphs:
        for run in p.runs:run.font.size=Pt(11)
    for p in a.paragraphs:
        for run in p.runs:run.font.size=Pt(9)
    text(table.cell(1,0),'Tajuk',True)
    topic=table.cell(1,1).merge(table.cell(1,2));text(topic,identity[2])
    shade=standards.rows[0].cells[0]._tc.xpath('./w:tcPr/w:shd')
    if shade:table.cell(1,0)._tc.get_or_add_tcPr().append(deepcopy(shade[0]))
    for i,(src_a,src_b) in enumerate(data,2):
        a=table.cell(i,0);b=table.cell(i,1).merge(table.cell(i,2));copy_paras(a,src_a);copy_paras(b,src_b)
        if (a.text,b.text)!=expected[i-2]:raise ValueError('Body text changed')
        if a.text=='Pemulihan / Pengayaan':
            for c in (a,b):c.paragraphs[0].paragraph_format.space_before=Pt(6)
    if table.cell(0,0).text.split('\n')!=profile or [p.text.split('\t',1)[1] for p in table.cell(0,2).paragraphs]!=identity[:2] or topic.text!=identity[2]:
        raise ValueError('Teacher or topic text changed')
    header._tbl.addprevious(table._tbl)
    for t in (header,standards,activities,footer):t._tbl.getparent().remove(t._tbl)
    for p in list(doc.paragraphs):
        if not p.text.strip():p._p.getparent().remove(p._p)
        elif p.text.casefold()=='rancangan pengajaran harian':p.alignment=WD_ALIGN_PARAGRAPH.CENTER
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

def install_private_header(runtime, *, private_qa=False, prepare_input=None, single_table_ids=(), native_pdf=False):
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
                updated=(transform(path.read_bytes(), single_table=True) if key in single_table_ids else transform(path.read_bytes()))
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
            if native_pdf:
                if prepare_input is not None:
                    state,ai_text=prepare_input(runtime,state,ai_text)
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
