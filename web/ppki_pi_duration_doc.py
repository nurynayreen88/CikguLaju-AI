"""Render two checked lessons into one 60-minute Jawi DOCX."""
from copy import deepcopy
from pathlib import Path
from collections import OrderedDict
from io import BytesIO
from zipfile import ZipFile
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
import re


def vals(d,t,row,col=1):
 return [p.text for p in d.tables[t].cell(row,col).paragraphs]

def replace(cell,lines,base=None,spacing=1.0):
 old=list(cell.paragraphs)
 first=deepcopy((base or old[0])._p)
 for p in old: p._p.getparent().remove(p._p)
 for tx,bold in ((i if isinstance(i,tuple) else (i,False)) for i in lines):
    copy=deepcopy(first);cell._tc.append(copy)
    p=cell.paragraphs[-1]
    for el in list(p._p):
        if el.tag!=qn('w:pPr'): p._p.remove(el)
    p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0)
    p.paragraph_format.line_spacing=Pt(13.7) if spacing==1.0 else spacing
    r=p.add_run(tx)
    r.font.name='Amiri';r.font.size=Pt(10);r.bold=bold
    from docx.oxml import OxmlElement
    pr=r._r.get_or_add_rPr()
    for k,v in [('rtl','1'),('szCs','20'),('bCs','1' if bold else '0')]:
        e=OxmlElement('w:'+k);e.set(qn('w:val'),v);pr.append(e)
    runs=pr.find(qn('w:rFonts'))
    for k in ('ascii','hAnsi','cs','eastAsia'):runs.set(qn('w:'+k),'Amiri')

def unique_truth(lines,kind):
    found=OrderedDict()
    for line in lines:
        key=line.split(' ',1)[0].rstrip('.') if kind=='code' else line.rstrip('.')
        if kind=='code' and key in found and found[key]!=line:
            raise ValueError('Penerangan bagi kod standard yang sama tidak seragam.')
        found[key]=line
    return list(found.values())

def combine(pair, documents):
    if len(pair)!=2 or pair[0].week!=pair[1].week or pair[1].slot-pair[0].slot!=1:
        raise ValueError('Dua waktu berturutan diperlukan.')
    a,b=[Document(BytesIO(source)) for source in documents];h,s,t,f=a.tables
    for sec in a.sections: sec.top_margin=Pt(24); sec.bottom_margin=Pt(24)
    for sep in [p for p in a.paragraphs if not p.text.strip()]:
        sep.paragraph_format.space_before=Pt(0);sep.paragraph_format.space_after=Pt(0)
        sep.paragraph_format.line_spacing=Pt(3)
    cur=vals(a,0,0,0)
    replace(h.cell(0,0),cur[:-1]+[('تاجوق ١: '+pair[0].title,True),('تاجوق ٢: '+pair[1].title,True)])
    meta=vals(a,0,0)
    replace(h.cell(0,1),[(meta[0],True),meta[1],meta[2]+'     '+meta[3],'ماس: ٦٠ مينيت',meta[5]])
    criteria=unique_truth(vals(a,1,3)+vals(b,1,3),'text')
    for row,kind in [(0,'code'),(1,'code'),(2,'text'),(3,'text'),(4,'text'),(5,'text'),(6,'text'),(7,'text')]:
        merged=unique_truth(vals(a,1,row)+vals(b,1,row),kind)
        if row==2: merged=criteria
        replace(s.cell(row,1),merged)
    replace(s.cell(2,0),[('اوبجيکتيف / کريتيريا کجاياءن',True)])
    s._tbl.remove(s.rows[3]._tr)
    # Keep the full 60-minute timing and progression: first phase then second.
    # The 4-minute launch of block 2 is a transition, not a reset of the class.
    acts1=vals(a,2,1);acts2=vals(b,2,1)
    end1=vals(a,2,2)[0];go2=vals(b,2,0)[0]
    def compact(lines):
        assert len(lines)==9
        return [line for i in (0,3,6) for line in (lines[i]+' — '+lines[i+1],lines[i+2])]
    mix=[('بهاݢين ڤرتام',True)]+compact(acts1)
    mix += ['روموسن ڤرتام (٣ مينيت): '+end1.removeprefix('١. '),
            'ڤراليهن کڤد بهاݢين کدوا (٤ مينيت): '+go2.removeprefix('١. ')]
    mix += [('بهاݢين کدوا',True)]+compact(acts2)
    replace(t.cell(1,1),mix)
    replace(t.cell(2,1),vals(b,2,2))
    replace(f.cell(0,1),unique_truth(vals(a,3,0)+vals(b,3,0),'text'))
    reflection=['کريتيريا '+str(i).translate(str.maketrans('12','١٢'))+': ____ / ____ موريد داڤت '+c
                 for i,c in enumerate(criteria,1)]
    replace(f.cell(1,1),reflection+['موريد بلوم مڠواساءي: ____. تيندقن سوسولن: ____.'])
    a.core_properties.title=f'Pendidikan Islam Pendidikan Khas Tahun 1 • {pair[0].week} • 60 minit'
    buf=BytesIO();a.save(buf);return buf.getvalue()


def decorate(source, values, minutes):
    from datetime import datetime
    d=Document(BytesIO(source));header=d.tables[0].cell(0,1)
    date=values["Tarikh:"]; day=('اثنين','ثلاثاء','رابو','خميس','جمعة','سبتو','احد')[datetime.strptime(date,'%d/%m/%Y').weekday()] if date else ''
    klass=values["Kelas:"]; students=values["Bil. Murid:"]; clock=values["Masa:"]
    if not clock and not (klass or date or students or values["_reflection"]):
        return source
    duration="٦٠" if minutes==60 else "٣٠"
    date_line="تاريخ: "+date+"   هاري: "+day
    replace(header,[("معلومت کلس",True),"کلس: "+klass,date_line,
                    "ماس: "+(clock or duration+" مينيت"),"بيلڠن موريد: "+students])
    if values['_reflection_mode']=='manual':
        replace(d.tables[-1].cell(1,1),[values['_reflection']])
    out=BytesIO();d.save(out);return out.getvalue()
