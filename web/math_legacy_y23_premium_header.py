"""Exact legacy Maths header cell swap, isolated from shared RPH renderers."""
from io import BytesIO

def swap_word_header(data):
    from docx import Document
    doc=Document(BytesIO(data))
    table=doc.tables[0]
    assert len(table.rows)==1 and len(table.columns)==2
    left,right=table.rows[0].cells
    assert left.text.startswith('Mata Pelajaran\tMatematik\nTahun/Tingkatan\tTahun ')
    assert right.text.startswith('Kelas\t') and '\nTarikh\t' in right.text and '\nMasa\t' in right.text and '\nBilangan Murid\t' in right.text
    # Move complete cells, retaining widths, text, shading, typography and tab stops.
    left._tc.addprevious(right._tc)
    a,b=table._tbl.tblGrid.gridCol_lst
    a.addprevious(b)
    out=BytesIO(); doc.save(out)
    return out.getvalue()

def swap_pdf_header(data):
    from pypdf import PdfReader,PdfWriter
    from pypdf.generic import FloatObject
    reader=PdfReader(BytesIO(data)); assert len(reader.pages)==1
    writer=PdfWriter(clone_from=reader)
    page=writer.pages[0]; stream=page.get_contents(); ops=stream.operations
    # Track the graphics-state tree to find the two native header cells.
    stack=[]; ends={}; parents={}; label_paths={}
    for i,(args,op) in enumerate(ops):
        if op==b'q':
            parents[i]=stack[-1] if stack else None; stack.append(i)
        elif op==b'Q':
            assert stack; ends[stack.pop()]=i
        elif op==b'Tj' and len(args)==1 and str(args[0]) in ('Mata Pelajaran','Kelas'):
            label=str(args[0]); assert label not in label_paths; label_paths[label]=tuple(stack)
    assert not stack and set(label_paths)=={'Mata Pelajaran','Kelas'}
    a,b=label_paths['Mata Pelajaran'],label_paths['Kelas']
    common=[x for x,y in zip(a,b) if x==y]; header=common[-1]
    subject,teacher=a[len(common)],b[len(common)]
    assert parents[subject]==parents[teacher]==header and subject<ends[subject]<teacher<ends[teacher]<ends[header]
    assert all(ops[x+1][1]==b'cm' and list(ops[x+1][0][:4])==[1,0,0,1] for x in (subject,teacher))
    rects=[i for i in range(header+1,subject) if ops[i][1]==b're']
    assert len(rects)==2
    full,narrow=(ops[i][0] for i in rects)
    wide,short=float(narrow[0]),float(narrow[2]); h=float(full[1])
    def near(x,y): return abs(float(x)-float(y))<0.01
    assert near(full[0],0) and wide>short>0 and near(full[2],wide+short)
    assert near(narrow[1],h) and near(full[3],-h) and near(narrow[3],-h)
    assert near(ops[teacher+1][0][4]-ops[subject+1][0][4],wide)
    narrow[0]=FloatObject(0)
    divider=[]
    for i in range(ends[teacher]+1,ends[header]-1):
        ma,mo=ops[i]; la,lo=ops[i+1]
        if mo==b'm' and lo==b'l' and near(ma[0],wide) and near(la[0],wide) and near(ma[1],0) and near(la[1],h):
            divider.append(i)
    assert len(divider)==1
    for i in (divider[0],divider[0]+1): ops[i][0][0]=FloatObject(short)
    for i,dx in ((subject,short),(teacher,-wide)):
        args=ops[i+1][0]; args[4]=FloatObject(float(args[4])+dx)
    # Keep semantic reading order as well as physical placement.
    s_end,t_end=ends[subject],ends[teacher]
    stream.operations=ops[:subject]+ops[teacher:t_end+1]+ops[s_end+1:teacher]+ops[subject:s_end+1]+ops[t_end+1:]
    page.replace_contents(stream)
    out=BytesIO(); writer.write(out)
    return out.getvalue()

def install_private_header(runtime, *, private_qa=False):
    """Explicit staging-only install, with exact target guard and rollback."""
    if private_qa is not True:
        raise ValueError("Private QA only")
    from pathlib import Path
    from functools import wraps
    import os
    originals={name:getattr(runtime,name) for name in ("create_word_file","create_pdf_file")}
    def wrap(original,transform):
        @wraps(original)
        def scoped(state,*args,**kwargs):
            result=original(state,*args,**kwargs)
            if state.get("subject")!="Matematik" or state.get("year") not in ("Tahun 2","Tahun 3"):
                return result
            year=int(state["year"][-1])
            key=state.get("pdp_sequence_code")
            if key not in {f"MT{year}-PDP-{n:03d}" for n in range(1,112)}:
                return result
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
        runtime.create_word_file=wrap(originals["create_word_file"],swap_word_header)
        runtime.create_pdf_file=wrap(originals["create_pdf_file"],swap_pdf_header)
    except Exception:
        for name,value in originals.items():
            setattr(runtime,name,value)
        raise
    return originals
