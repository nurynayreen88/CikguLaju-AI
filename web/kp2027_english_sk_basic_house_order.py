"""Group the existing English SK basic Word master without changing its lesson content."""
from copy import deepcopy
from io import BytesIO

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

LABELS=("Content Standard", "Learning Standard", "Learning Objective", "Success Criteria",
        "Set Induction","Main Activities","Closure","Remedial","Enrichment",
        "Cross-curricular Elements","21st Century Learning","Teaching Aids","Assessment","Reflection")
GROUPS=((0,1,2,3,4,10,11,12,13),(5,6,7),(8,9,14))

def group_word_master(src):
    d=Document(BytesIO(src))
    if len(d.tables)!=1 or tuple(r.cells[0].text for r in d.tables[0].rows[1:])!=LABELS:
        raise ValueError("Unexpected English SK basic RPH")
    tbl=d.tables[0]._tbl
    for i,group in enumerate(GROUPS):
        if i:
            gap=d.add_paragraph()
            gap.paragraph_format.space_before=gap.paragraph_format.space_after=Pt(0)
            gap.paragraph_format.line_spacing=Pt(3)
            tbl.addprevious(gap._p)
        q=deepcopy(tbl)
        for r in list(q.findall(qn('w:tr'))):q.remove(r)
        for n in group:q.append(deepcopy(tbl.findall(qn('w:tr'))[n]))
        tbl.addprevious(q)
    tbl.getparent().remove(tbl)
    for table in d.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.line_spacing=1
                    if p.paragraph_format.space_after is not None:
                        p.paragraph_format.space_after=Pt(min(1,p.paragraph_format.space_after.pt))
    out=BytesIO();d.save(out)
    return out.getvalue()
