"""Use the approved BM design with the locked Alam dan Manusia SJKC lesson."""
from io import BytesIO
from docx import Document
from web.kp2027_bm_sjkc_layout import compose

EXPECTED=("Buku Teks","Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan","Set Induksi","Aktiviti Utama","Penutup","Pemulihan","Pengayaan","BBM","EMK","PAK21","Pentaksiran","Refleksi")

def word_master(raw, lesson, parsed):
    doc=Document(BytesIO(raw))
    if len(doc.tables)!=1 or tuple(r.cells[0].text for r in doc.tables[0].rows[1:])!=EXPECTED:
        raise ValueError("Templat asal SJKC tidak sepadan")
    source={r.cells[0].text:[p.text for p in r.cells[-1].paragraphs if p.text.strip()]
            for r in doc.tables[0].rows[1:]}
    if not all(source.values()):raise ValueError("Medan RPH SJKC tidak lengkap")
    header=(("Subjek","Alam dan Manusia SJKC"),("Tahun","1"),("Tema",lesson["theme"]),
            ("Subtopik",lesson["topic"]),("Tajuk",lesson["title"]))
    first=("Kandungan Pembelajaran",[lesson["topic"]])
    bbm=source["BBM"]+["Buku teks: "+x for x in source["Buku Teks"]]
    rows=[first, *((k,source[k]) for k in ("Standard Pembelajaran","Objektif Pembelajaran","Kriteria Kejayaan")),
          ("EMK / Nilai",source["EMK"]),("PAK21 / KBAT",source["PAK21"]),
          ("BBM",bbm),("Pentaksiran / PBD",source["Pentaksiran"])]
    return compose(header,rows,source,parsed)
