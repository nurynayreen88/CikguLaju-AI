"""Compose the approved layout from the verified Mathematik SJKC Word master."""
from io import BytesIO
import os
from docx import Document
from web.kp2027_bm_sjkc_layout import compose

EXPECTED=("Kandungan Pembelajaran","Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan",
          "Set Induksi","Aktiviti Utama","Penutup","Pemulihan","Pengayaan","BBM",
          "EMK","PAK21","Pentaksiran","Refleksi")

def word_master(raw, lesson, parsed):
    doc=Document(BytesIO(raw))
    if len(doc.tables)!=1 or tuple(r.cells[0].text for r in doc.tables[0].rows[1:])!=EXPECTED:
        raise ValueError("Templat sumber Matematik SJKC tidak sepadan")
    source={r.cells[0].text:[p.text for p in r.cells[-1].paragraphs if p.text.strip()]
            for r in doc.tables[0].rows[1:]}
    if not all(source.values()):
        raise ValueError("Medan Matematik SJKC tidak lengkap")
    header=(("Subjek","Matematik SJKC"),("Tahun","1"),
            ("Unit",f"{lesson['unit']}: {lesson['unit_label']}"),("Tajuk",lesson["title"]))
    fields=[
        ("Kandungan Pembelajaran","Kandungan Pembelajaran"),
        ("Standard Pembelajaran","Standard Pembelajaran"),
        ("Objektif Pembelajaran","Objektif Pembelajaran"),
        ("Kriteria Kejayaan","Kriteria Kejayaan"),
        ("EMK / Nilai","EMK"),
        ("PAK21 / KBAT","PAK21"),
        ("BBM","BBM"),
        ("Pentaksiran / PBD","Pentaksiran")
    ]
    word = compose(header,[(label,source[key]) for label,key in fields],source,parsed)
    from web.rph_subject_palette import recolor_rph
    word = recolor_rph(word, "MATH", ("E7EFF7",))
    if os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_MATH_SJKC") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.15)
    return word
