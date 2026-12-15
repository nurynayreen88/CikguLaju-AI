"""Compose the approved BM-layout shell for a reviewed SJKC lesson."""
from io import BytesIO
import re
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from web.kp2027_bm_premium_candidate_20261204 import COLOR, _gap, _p, _table, _xml

_CLASS_LABELS = ("Kelas:", "Tarikh:", "Masa:", "Bil. Murid:")

def _step(p,n):
    s=re.match(r"^(\d+)\.\s+(.+)$",p,flags=re.S)
    return f"{s[1]}.\t{s[2]}" if s else f"{n}.\t{p}"

def compose(header, rows, source, cls, *, compact=False):
    out=Document(); sec=out.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.25)
    sec.top_margin=Cm(1.2);sec.bottom_margin=Cm(1.15)
    normal=out.styles["Normal"]
    normal.font.name="Arial";normal.font.size=Pt(9)
    normal.paragraph_format.space_after=Pt(0)
    p=out.add_paragraph();p.alignment=1
    p.paragraph_format.space_after=Pt(8)
    r=p.add_run("RANCANGAN PENGAJARAN HARIAN");r.bold=True;r.font.size=Pt(14)
    left,right=_table(out,1,(11.6,6.9)).rows[0].cells
    _xml(right._tc.get_or_add_tcPr(),"shd",{"fill":COLOR})
    for i,(label,value) in enumerate(header):
        p=_p(left,label,bold=True,size=11,before=0,after=1,line=1,first=i==0)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(75.1))
        r=p.add_run("\t: "+value);r.bold=False;r.font.size=Pt(11)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    for label in _CLASS_LABELS:
        _p(right,label+(" "+cls[label] if cls[label] else ""),before=0,after=1)
    _gap(out)
    info=_table(out,8,(4.65,13.85))
    for row,(label,key) in zip(info.rows,rows,strict=True):
        _p(row.cells[0],label,bold=True,first=True)
        _p(row.cells[1],"\n".join(key),first=True)
    _gap(out)
    act=_table(out,3,(4.65,13.85))
    for row,label in zip(act.rows,("Set Induksi","Aktiviti Utama","Penutup"),strict=True):
        _p(row.cells[0],label,bold=True,first=True)
    active=0;step=0
    for i,text in enumerate(source["Aktiviti Utama"]):
        m=re.match(r"^Aktiviti\s+(\d+)\s*[:–-]\s*(.+)$",text)
        if m:
            active+=1;step=0
            if int(m[1])!=active:raise ValueError("Turutan aktiviti PJ tidak sepadan")
            _p(act.cell(1,1),f"Aktiviti {active} – {m[2]}",bold=True,before=4 if active>1 else 0,after=1,first=i==0)
        else:
            if active<1:raise ValueError("Tajuk aktiviti PJ tiada")
            step+=1
            _p(act.cell(1,1),_step(text,step),before=0,after=1,indent=True)
    if active!=3:raise ValueError("Bilangan aktiviti PJ tidak sepadan")
    for index,label in ((0,"Set Induksi"),(2,"Penutup")):
        for i,text in enumerate(source[label],1):
            _p(act.cell(index,1),_step(text,i),before=0,after=1,indent=True,first=i==1)
    _gap(out)
    follow=_table(out,2,(4.65,13.85))
    for i,label in enumerate(("Pemulihan / Pengayaan","Refleksi")):
        _p(follow.cell(i,0),label,bold=True,first=True)
    for i,key in enumerate(("Pemulihan","Pengayaan")):
        p=_p(follow.cell(0,1),key+": ",bold=True,before=0,after=1,first=i==0)
        p.add_run("\n".join(source[key]))
    if cls["_reflection_mode"]=="manual":
        reflection=cls["_reflection"]
    else:
        reflection="\n".join(source["Kriteria Kejayaan"]+[
            "Bilangan murid menguasai: ______",
            "Bilangan murid belum menguasai: ______",
            "Tindakan susulan: ________________________",
        ])
    _p(follow.cell(1,1),reflection,first=True,before=2,after=2)
    if compact:
        for table in out.tables[1:]:
            margins=table._tbl.tblPr.find(qn("w:tblCellMar"))
            for edge in ("top","bottom"):
                margins.find(qn("w:"+edge)).set(qn("w:w"), "24")
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        fmt=paragraph.paragraph_format
                        if fmt.space_before is not None and fmt.space_before.pt>1:
                            fmt.space_before=Pt(1)
                        if fmt.space_after is not None and fmt.space_after.pt>1:
                            fmt.space_after=Pt(1)
    out.core_properties.title=header[0][1]+" Tahun 1 - "+header[-1][1]
    out.core_properties.author="CikguLaju"
    result=BytesIO();out.save(result)
    return result.getvalue()

