"""Fill only the reserved class/reflection cells in signed Pendidikan Khas downloads."""
from datetime import datetime
from io import BytesIO
import re

from web.kp2027_pilot_teacher_fields import EXTRA_FIELDS, TeacherFieldError, parse_teacher_fields

DAYS=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")
JAWI_DAYS=("اثنين","ثلاثاء","رابو","خميس","جمعة","سبتو","احد")
HEADERS={
    False:("Maklumat Kelas",("Kelas","Tarikh","Hari","Masa","Bil. Murid"),"Refleksi"),
    True:("معلومت کلس",("کلس","تاريخ","هاري","ماس","بيل. موريد"),"ريفليکسي"),
}
FIELD_KEYS=("Kelas:","Tarikh:","Hari:","Masa:","Bil. Murid:")


def validated_fields(payload):
    values=parse_teacher_fields({k:v for k,v in payload.items() if k in EXTRA_FIELDS})
    return values


def needs_fields(values):
    return any(values[k] for k in ("Kelas:","Tarikh:","Masa:","Bil. Murid:","_reflection"))


def fill_word(source, values, *, jawi=False):
    from docx import Document

    doc=Document(BytesIO(source))
    heading,labels,refl_label=HEADERS[jawi]
    if not doc.tables or len(doc.tables[0].rows)!=1 or len(doc.tables[0].columns)!=2:
        raise ValueError("Maklumat Kelas template invalid")
    box=doc.tables[0].cell(0,1)
    if len(box.paragraphs)!=6 or box.paragraphs[0].text.strip()!=heading:
        raise ValueError("Maklumat Kelas unrecognized")
    values=dict(values)
    values["Hari:"]=(JAWI_DAYS if jawi else DAYS)[datetime.strptime(values["Tarikh:"],"%d/%m/%Y").weekday()] if values["Tarikh:"] else ""
    expected=[]
    for key,label,paragraph in zip(FIELD_KEYS,labels,box.paragraphs[1:]):
        match=re.fullmatch(re.escape(label)+r"(\s*:\s*)_{3,}",paragraph.text)
        if len(paragraph.runs)!=1 or not match:
            raise ValueError("Class placeholder changed")
        if values[key]:
            paragraph.runs[0].text=label+match.group(1)+values[key]
            expected.append(values[key])
    if values["_reflection_mode"]=="manual":
        cells=[row.cells[1] for table in doc.tables for row in table.rows
               if len(row.cells)==2 and row.cells[0].text.strip()==refl_label]
        if len(cells)!=1:
            raise ValueError("Reflection template invalid")
        first=cells[0].paragraphs[0]
        if len(first.runs)!=1:
            raise ValueError("Reflection markup changed")
        first.runs[0].text=values["_reflection"]
        for other in cells[0].paragraphs[1:]:
            other._element.getparent().remove(other._element)
        expected.append(values["_reflection"])
    out=BytesIO()
    doc.save(out)
    return out.getvalue(),expected


def personalized_pair(source, values, *, jawi=False, converter=None):
    import fitz
    from web import rpt_word_master_remote

    word,expected=fill_word(source,values,jawi=jawi)
    pdf=(converter or rpt_word_master_remote.convert)(word,1,timeout=18)
    with fitz.open(stream=pdf,filetype="pdf") as d:
        if len(d)!=1 or abs(d[0].rect.width-595.28)>2 or abs(d[0].rect.height-841.89)>2:
            raise TeacherFieldError("Maklumat PdP terlalu panjang untuk satu halaman A4.")
        page=d[0]
        if any(b[0]<5 or b[1]<5 or b[2]>page.rect.width-5 or b[3]>page.rect.height-5 for b in page.get_text("blocks")):
            raise TeacherFieldError("Maklumat PdP melebihi ruang cetakan.")
        # Order of Jawi/RTL spans is renderer-dependent. ASCII Rumi lets us
        # independently check the printed header did not drop a filled value.
        normalized=" ".join(page.get_text().split())
        if not jawi and any(" ".join(v.split()) not in normalized for v in expected if v.isascii()):
            raise ValueError("Filled PDF differs from Word")
    return word,pdf
