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
                    fmt.line_spacing=1.0 if ti==0 else 1.1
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
    # Reflow ONLY the existing reflection text block inside its existing row.
    # Preserve the words and table geometry.
    from pypdf.generic import ArrayObject, ByteStringObject
    from reportlab.pdfbase.pdfmetrics import getFont, stringWidth, unicode2T1
    from reportlab.pdfbase.rl_codecs import RL_Codecs
    label=find_label("Refleksi")
    label_font=max(i for i in range(label) if ops[i][1]==b'Tf')
    assert str(ops[label_font][0][0])=='/F2'
    ops[label_font][0][1]=FloatObject(9)
    label_end=next(i for i in range(label+1,len(ops)) if ops[i][1]==b'ET')
    body_start=next(i for i in range(label_end+1,len(ops)) if ops[i][1]==b'BT')
    body_end=next(i for i in range(body_start+1,len(ops)) if ops[i][1]==b'ET')
    body_ops=ops[body_start:body_end]
    assert all(op in (b'BT',b'Tm',b'Tf',b'TL',b'Tw',b'Tj',b'T*') for _,op in body_ops)
    # ReportLab can switch fonts within one word, such as 8−3. Decode
    # the glyph bytes using their PDF font encoding and retain the run.
    RL_Codecs.register()
    encodings={"Helvetica":"winansi","Symbol":"symbol","ZapfDingbats":"zapfdingbats"}
    font_refs={}
    text_lines=[]
    line_parts=[]
    for args,op in body_ops:
        if op==b'Tf':
            font_ref=args[0]
            base=str(page["/Resources"]["/Font"][font_ref].get_object()["/BaseFont"])[1:]
            font_refs[base]=font_ref
        elif op==b'Tj':
            line_parts.append(args[0].original_bytes.decode(encodings[base]))
        elif op==b'T*':
            text_lines.append("".join(line_parts))
            line_parts.clear()
    if line_parts:
        text_lines.append("".join(line_parts))
    assert text_lines and "Helvetica" in font_refs
    transform=max(i for i in range(label_end+1,body_start) if ops[i][1]==b'cm')
    offset=ops[transform][0]
    assert abs(float(offset[4])-141.063)<0.01 and abs(float(offset[5])-3)<0.01
    border=next(i for i in range(body_end+1,len(ops)-1)
                if ops[i][1]==b'm' and ops[i+1][1]==b'l')
    height=float(ops[border][0][1]); width=float(ops[border+1][0][0])
    assert width>400 and height>10 and float(ops[border][0][0])==0
    available=width-float(offset[4])-5
    lines=[]
    # Native text_lines are automatic line wraps, not separate paragraphs.
    # Reflow the same complete text at 9 pt rather than wrapping each
    # already-wrapped line independently (which can create extra lines).
    for original_line in [" ".join(text_lines)]:
        line=""
        for word in original_line.split():
            proposal=(line+" "+word).strip()
            if stringWidth(proposal,"Helvetica",9)>available:
                assert line and stringWidth(word,"Helvetica",9)<=available
                lines.append(line)
                line=word
            else:
                line=proposal
        lines.append(line)
    assert " ".join(" ".join(lines).split())==" ".join(" ".join(text_lines).split())
    leading=10.5
    baseline=2.3+leading*(len(lines)-1)
    assert 3+baseline+7.2<=height-2, "REFLECTION_9PT_ROW_OVERFLOW"
    tm=next(args for args,op in body_ops if op==b'Tm')
    font=next(args for args,op in body_ops if op==b'Tf')
    assert str(font[0])=='/F1'
    tm[5]=FloatObject(baseline)
    font[1]=FloatObject(9)
    lead=next(args for args,op in body_ops if op==b'TL')
    lead[0]=FloatObject(leading)
    text_start=next(i+1 for i in range(body_start,body_end) if ops[i][1]==b'TL')
    assert all(op in (b'Tf',b'TL',b'Tw',b'Tj',b'T*') for _,op in ops[text_start:body_end])
    # Clear source justification and reproduce the text with the same
    # available fonts at 9 pt. Append each glyph run without extra spacing.
    fonts=[getFont(name) for name in encodings if name in font_refs]
    new_ops=[(ArrayObject([FloatObject(0)]),b'Tw')]
    active="Helvetica"
    for line in lines:
        segments=unicode2T1(line,fonts)
        assert "".join(chunk.decode(encodings[face.fontName]) for face,chunk in segments)==line
        for face,chunk in segments:
            if face.fontName!=active:
                active=face.fontName
                new_ops.append((ArrayObject([font_refs[active],FloatObject(9)]),b'Tf'))
            new_ops.append((ArrayObject([ByteStringObject(chunk)]),b'Tj'))
        new_ops.append(([],b'T*'))
    ops[text_start:body_end]=new_ops
    stream.operations=ops
    page.replace_contents(stream)
    out=BytesIO(); writer.write(out)
    return out.getvalue()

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
        runtime.create_pdf_file=wrap(originals["create_pdf_file"],emphasize_pdf_header)
    except Exception:
        for name,value in originals.items():
            setattr(runtime,name,value)
        raise
    return originals
