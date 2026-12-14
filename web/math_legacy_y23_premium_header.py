"""Preserve wider left subject box and the complete right teacher box, including Hari."""
from io import BytesIO

def emphasize_word_header(data):
    from docx import Document
    from docx.shared import Pt
    doc=Document(BytesIO(data))
    table=doc.tables[0]
    assert len(table.rows)==1 and len(table.columns)==2
    left,right=table.rows[0].cells
    assert table.columns[0].width>table.columns[1].width
    assert left.text.startswith('Mata Pelajaran\tMatematik\nTahun/Tingkatan\tTahun ')
    assert [p.text.split('\t',1)[0] for p in right.paragraphs]==['Kelas','Tarikh','Hari','Masa','Bilangan Murid']
    for p,size in zip(left.paragraphs[:2],(12,11)):
        assert len(p.runs)==3
        assert p.runs[0].text in ('Mata Pelajaran','Tahun/Tingkatan')
        p.runs[2].bold=True
        p.runs[2].font.size=Pt(size)
    out=BytesIO(); doc.save(out)
    return out.getvalue()

def emphasize_pdf_header(data):
    from pypdf import PdfReader,PdfWriter
    from pypdf.generic import FloatObject,NameObject
    reader=PdfReader(BytesIO(data)); assert len(reader.pages)==1
    writer=PdfWriter(clone_from=reader)
    page=writer.pages[0]; stream=page.get_contents(); ops=stream.operations
    # The native header already provides the correct wide left subject
    # cell and five right-side teacher fields. Leave every box, position,
    # title, date, day, body and user value unchanged.
    def find_label(label):
        return next(i for i,(args,op) in enumerate(ops) if op==b'Tj' and len(args)==1 and str(args[0])==label)
    sub,yr,topic,cls,dt,day,tm,n=(find_label(x) for x in ('Mata Pelajaran','Tahun/Tingkatan','Tajuk','Kelas','Tarikh','Hari','Masa','Bilangan Murid'))
    assert sub<yr<topic<cls<dt<day<tm<n
    for start,end,prefix,size in ((sub,yr,'Matematik',10.5),(yr,topic,'Tahun ',10)):
        matches=[i for i in range(start+1,end) if ops[i][1]==b'Tj' and str(ops[i][0][0]).startswith(prefix)]
        assert len(matches)==1
        j=matches[0]
        font=max(i for i in range(start+1,j) if ops[i][1]==b'Tf')
        assert str(ops[font][0][0])=='/F1'
        assert float(ops[font][0][1])<size
        # F2 is the native Helvetica-Bold font already used in labels.
        assert str(page['/Resources']['/Font']['/F2'].get_object()['/BaseFont'])=='/Helvetica-Bold'
        ops[font][0][0]=NameObject('/F2')
        ops[font][0][1]=FloatObject(size)
    stream.operations=ops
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
        runtime.create_word_file=wrap(originals["create_word_file"],emphasize_word_header)
        runtime.create_pdf_file=wrap(originals["create_pdf_file"],emphasize_pdf_header)
    except Exception:
        for name,value in originals.items():
            setattr(runtime,name,value)
        raise
    return originals
