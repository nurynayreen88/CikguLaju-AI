"""Use the approved BM design with the locked Pendidikan Moral SJKC lesson."""
from io import BytesIO
import os
from docx import Document
from web.kp2027_bm_sjkc_layout import compose

EXPECTED=("Standard Kandungan","Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan","Set Induksi","Aktiviti Utama","Penutup","Pemulihan","Pengayaan","EMK","PAK21","BBM","Pentaksiran","Refleksi")

def word_master(raw, lesson, parsed):
    doc=Document(BytesIO(raw))
    if len(doc.tables)!=1 or tuple(r.cells[0].text for r in doc.tables[0].rows[1:])!=EXPECTED:
        raise ValueError("Templat asal SJKC tidak sepadan")
    source={r.cells[0].text:[p.text for p in r.cells[-1].paragraphs if p.text.strip()]
            for r in doc.tables[0].rows[1:]}
    if not all(source.values()):raise ValueError("Medan RPH SJKC tidak lengkap")
    header=(("Subjek","Pendidikan Moral SJKC"),("Tahun","1"),("Tema",lesson["theme"]),
            ("Subtopik",lesson["topic"]),("Tajuk",lesson["title"]))
    first=("Standard Kandungan",source["Standard Kandungan"])
    bbm=source["BBM"]
    rows=[first, *((k,source[k]) for k in ("Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan")),
          ("EMK / Nilai",source["EMK"]),("PAK21 / KBAT",source["PAK21"]),
          ("BBM",bbm),("Pentaksiran / PBD",source["Pentaksiran"])]
    word = compose(header,rows,source,parsed)
    from web.rph_subject_palette import recolor_rph
    word = recolor_rph(word, "MORAL", ("E7EFF7",))
    if os.getenv("CIKGULAJU_RPH_LINE_SPACING_KP2027_MORAL_SJKC") == "1":
        from web.rph_table_spacing import apply_rph_line_spacing
        word = apply_rph_line_spacing(word, line_spacing=1.2)
    return word
