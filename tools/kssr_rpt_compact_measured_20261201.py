"""Compact already-rendered physical page tables using measured PDF heights.
Keep source row text, merged date labels, links and section page boundaries.
Verify actual second render before accepting any candidate.
"""
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph
import fitz

def snapshot(doc):
    return [tuple(c.text for c in row.cells) for t in doc.tables for row in t.rows[1:]]

def compact(blob,pdf_bytes,limit=455):
    doc=Document(BytesIO(blob)); before=snapshot(doc); tables=doc.tables
    with fitz.open(stream=pdf_bytes,filetype="pdf") as pdf:
        assert len(pdf)==len(tables)+1
        heights=[]
        for p in list(pdf)[1:]:
            rects=[d["rect"] for d in p.get_drawings() if d["rect"].width>1 or d["rect"].height>1]
            assert rects
            heights.append(max(r.y1 for r in rects)-min(r.y0 for r in rects))
    groups=[]; group=[]; used=0
    for i,h in enumerate(heights):
        if group and used+h>limit:
            groups.append(group); group=[]; used=0
        group.append(i); used+=h
    if group:groups.append(group)
    for group in groups:
        t=tables[group[0]]
        for i in group[1:]:
            src=tables[i]
            between=src._tbl.getprevious()
            assert between.tag==qn("w:p") and len(between.xpath("./w:pPr/w:sectPr"))==1
            previous=t.rows[-1].cells[0].text
            same=previous==src.rows[1].cells[0].text
            rows=[deepcopy(r) for r in src._tbl.tr_lst[1:]]
            if same:
                tc=rows[0].tc_lst[0]
                prop=tc.get_or_add_tcPr(); m=prop.find(qn("w:vMerge"))
                if m is None:m=OxmlElement("w:vMerge"); prop.append(m)
                m.set(qn("w:val"),"continue")
                prev=t.rows[-1].cells[0]._tc
                pp=prev.get_or_add_tcPr(); pm=pp.find(qn("w:vMerge"))
                if pm is None:pm=OxmlElement("w:vMerge"); pp.append(pm); pm.set(qn("w:val"),"restart")
                for p in list(tc.p_lst):tc.remove(p)
                tc.append(OxmlElement("w:p"))
            for row in rows:t._tbl.append(row)
            between.getparent().remove(between); src._tbl.getparent().remove(src._tbl)
        for i,tr in enumerate(t._tbl.tr_lst):
            for node in tr.xpath(".//w:p"):
                Paragraph(node,doc).paragraph_format.keep_with_next=i<len(t._tbl.tr_lst)-1
    out=BytesIO();doc.save(out);result=out.getvalue();check=Document(BytesIO(result))
    assert snapshot(check)==before,"Table content changed"
    return result,len(tables)+1,len(check.tables)+1
