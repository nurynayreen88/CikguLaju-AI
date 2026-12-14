"""Header alignment for exact reviewed ordinary Mathematics SK Year 5 masters."""
import re

LABELS = ("Kelas", "Tarikh", "Hari", "Masa", "Bilangan Murid")

def align_math5_header(doc):
    from docx.shared import Pt
    if not doc.tables or len(doc.tables[0].rows) != 1 or len(doc.tables[0].rows[0].cells) != 2:
        return False
    left, right = doc.tables[0].rows[0].cells
    left_labels = ("Mata Pelajaran", "Tahun/Tingkatan", "Unit", "Tajuk")
    if not all(p.runs for p in left.paragraphs) or tuple(p.runs[0].text for p in left.paragraphs) != left_labels:
        return False
    if not all(p.runs for p in right.paragraphs) or tuple(p.runs[0].text for p in right.paragraphs) != LABELS:
        return False
    for side, stop in ((left, 102.5), (right, 71.5)):
        for p in side.paragraphs:
            tabs = list(p.paragraph_format.tab_stops)
            if len(p.runs) != 3 or p.runs[1].text != "\t" or len(tabs) != 1 or tabs[0].position.pt != stop:
                return False
    if left.paragraphs[0].runs[2].text != "Matematik SK" or left.paragraphs[1].runs[2].text != "Tahun 5":
        return False
    for side, hanging in ((left, 110), (right, 79)):
        for p in side.paragraphs:
            tab, value = p.runs[1:]
            tab.text = "\t:"
            p.paragraph_format.left_indent = Pt(hanging)
            p.paragraph_format.first_line_indent = Pt(-hanging)
            v = value.text.strip()
            value.text = " " + v if v and not re.fullmatch(r"_+", v) else ""
    return True
