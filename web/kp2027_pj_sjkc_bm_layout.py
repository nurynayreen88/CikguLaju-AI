"""Adapt the verified PJ SJKC Word, keeping the book and safety material intact."""
from io import BytesIO
import os
from docx import Document

from web.kp2027_bm_sjkc_layout import compose

EXPECTED=("Bidang / Subbidang","Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan",
          "Set Induksi","Aktiviti Utama","Penutup","Pemulihan","Pengayaan","BBM","Keselamatan",
          "EMK","PAK21","Pentaksiran","Refleksi")

def word_master(raw, lesson, parsed):
    doc=Document(BytesIO(raw))
    if len(doc.tables)!=1 or tuple(r.cells[0].text for r in doc.tables[0].rows[1:])!=EXPECTED:
        raise ValueError("Templat sumber PJ SJKC tidak sepadan")
    source={r.cells[0].text:[p.text for p in r.cells[-1].paragraphs if p.text.strip()]
            for r in doc.tables[0].rows[1:]}
    if not all(source.values()):
        raise ValueError("Medan PJ SJKC tidak lengkap")
    header=(("Subjek","Pendidikan Jasmani SJKC"),("Tahun","1"),("Bidang",lesson["field"]),("Tajuk",lesson["title"]))
    labels=[
        ("Bidang / Subbidang",source["Bidang / Subbidang"]),
        ("Standard Pembelajaran",source["Standard Pembelajaran"]),
        ("Objektif Pembelajaran",source["Objektif Pembelajaran"]),
        ("Kriteria Kejayaan",source["Kriteria Kejayaan"]),
        ("EMK / Nilai",source["EMK"]),
        ("PAK21 / KBAT",source["PAK21"]),
        ("BBM",source["BBM"]+["Keselamatan: "+x for x in source["Keselamatan"]]),
        ("Pentaksiran / PBD",source["Pentaksiran"])
    ]
    word = compose(header,labels,source,parsed,compact=True)
    from web.rph_subject_palette import recolor_rph
    word = recolor_rph(word, "PJ", ("E7EFF7",))
    if os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_PJ_SJKC") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.12, page_vertical_margins_pt=(21, 20))
    return word
