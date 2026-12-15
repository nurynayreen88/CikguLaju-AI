"""Group the approved math SJKC RPH Word master, retaining all rows."""
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt
from web.rph_black_type import apply

LABELS=("Kandungan Pembelajaran","Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan",
        "Set Induksi","Aktiviti Utama","Penutup","Pemulihan","Pengayaan",
        "BBM","EMK","PAK21","Pentaksiran","Refleksi")
GROUPS=((0,1,2,3,4,11,12,10,13),(5,6,7),(8,9,14))

def group_word_master(blob):
    d=Document(BytesIO(blob))
    if len(d.tables)!=1 or tuple(r.cells[0].text for r in d.tables[0].rows[1:])!=LABELS:
        raise ValueError("Templat SJKC asal tidak sepadan")
    src=d.tables[0]._tbl
    for i,group in enumerate(GROUPS):
        if i:
            gap=d.add_paragraph()
            gap.paragraph_format.space_before=gap.paragraph_format.space_after=Pt(0)
            gap.paragraph_format.line_spacing=Pt(3)
            src.addprevious(gap._p)
        table=deepcopy(src)
        for row in list(table.findall(qn('w:tr'))):
            table.remove(row)
        for n in group:
            table.append(deepcopy(src.findall(qn('w:tr'))[n]))
        src.addprevious(table)
    src.getparent().remove(src)
    apply(d)
    dst=BytesIO()
    d.save(dst)
    return dst.getvalue()
