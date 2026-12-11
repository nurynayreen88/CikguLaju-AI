"""Fill only the reserved fields in a hash-verified Matematik PPKI T4 master."""
from datetime import datetime
from io import BytesIO
from docx import Document

LABELS=("Kelas", "Tarikh", "Hari", "Masa", "Bil. Murid")
DAYS=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")


def fill_word(source, values):
    document=Document(BytesIO(source))
    if len(document.tables)!=4 or len(document.tables[0].rows)!=1 or len(document.tables[0].columns)!=2:
        raise ValueError("Susunan RPH Matematik Tahun 4 berubah.")
    header=document.tables[0].cell(0,1).paragraphs
    if tuple(p.text for p in header)!=("Maklumat Kelas",*(label+"\t:" for label in LABELS)):
        raise ValueError("Kotak Maklumat Kelas tidak sepadan.")
    values=dict(values)
    values["Hari:"]=DAYS[datetime.strptime(values["Tarikh:"],"%d/%m/%Y").weekday()] if values["Tarikh:"] else ""
    for label,paragraph in zip(LABELS,header[1:],strict=True):
        if len(paragraph.runs)!=1:
            raise ValueError("Teks ruang Maklumat Kelas berubah.")
        if values[label+":"]:
            paragraph.runs[0].text += " "+values[label+":"]
    if values.get("_reflection_mode")=="manual":
        rows=[r for t in document.tables for r in t.rows if len(r.cells)==2 and r.cells[0].text.strip()=="Refleksi"]
        if len(rows)!=1 or len(rows[0].cells[1].paragraphs[0].runs)!=1:
            raise ValueError("Kotak Refleksi tidak sepadan.")
        cell=rows[0].cells[1]
        cell.paragraphs[0].runs[0].text=values["_reflection"]
        for paragraph in cell.paragraphs[1:]:
            paragraph._element.getparent().remove(paragraph._element)
    output=BytesIO()
    document.save(output)
    return output.getvalue()


def checked_pdf(word, values, converter=None):
    import fitz
    from web.rpt_word_master_remote import convert

    pdf=(converter or convert)(word,1,timeout=16)
    with fitz.open(stream=pdf,filetype="pdf") as result:
        if len(result)!=1 or abs(result[0].rect.width-595.28)>2 or abs(result[0].rect.height-841.89)>2:
            raise ValueError("Cetakan mesti satu halaman A4.")
        text=" ".join(result[0].get_text().split())
        for key in ("Kelas:","Tarikh:","Masa:","Bil. Murid:","_reflection"):
            value=values.get(key,"")
            if value and " ".join(value.split()) not in text:
                raise ValueError("Butiran yang diisi tidak sepadan dalam PDF.")
    return pdf
