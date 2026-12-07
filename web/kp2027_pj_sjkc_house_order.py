"""Three-box layout for the existing ordinary PJ SJKC textbook Word master."""
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from web.rph_black_type import apply
LABELS=("Bidang / Subbidang","Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan",
        "Set Induksi","Aktiviti Utama","Penutup","Pemulihan","Pengayaan","BBM","Keselamatan",
        "EMK","PAK21","Pentaksiran","Refleksi")
GROUPS=((0,1,2,3,4,12,13,10,11,14),(5,6,7),(8,9,15))
def group_word_master(blob):
    d=Document(BytesIO(blob))
    if len(d.tables)!=1 or tuple(r.cells[0].text for r in d.tables[0].rows[1:])!=LABELS:
        raise ValueError("Medan PJ SJKC tidak sepadan")
    t=d.tables[0]._tbl
    for i,seq in enumerate(GROUPS):
        if i:
            p=d.add_paragraph();p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.line_spacing=Pt(3);t.addprevious(p._p)
        q=deepcopy(t)
        for r in list(q.findall(qn('w:tr'))):q.remove(r)
        for n in seq:q.append(deepcopy(t.findall(qn('w:tr'))[n]))
        t.addprevious(q)
    t.getparent().remove(t)
    apply(d);f=BytesIO();d.save(f)
    return f.getvalue()