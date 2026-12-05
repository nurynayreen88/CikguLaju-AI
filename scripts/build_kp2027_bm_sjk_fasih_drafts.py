"""Private academic-review Word masters; optional real PDF conversion and verification."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Mm, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

PREFIX = "kp2027_bm_sjk_y1_fasih_"
STAMP = "DRAF SEMAKAN AKADEMIK — BUKAN UNTUK EDARAN"
SP = {
    "1.1.1": "Mendengar untuk mengecam nama pelbagai bunyi persekitaran melalui lagu dan permainan bahasa.",
    "1.1.2": "Mendengar untuk mengecam nama abjad dan bunyi suku kata melalui lagu yang berirama lagu kanak-kanak dan permainan bahasa.",
    "1.1.3": "Mendengar untuk mengecam sebutan perkataan, frasa dan ujaran dengan intonasi yang sesuai.",
    "1.2.1": "Mendengar untuk memberikan respons terhadap ujaran yang disampaikan secara sopan.",
    "1.2.2": "Mendengar untuk memberikan respons terhadap ucapan yang sopan mengikut situasi; i. ucapan selamat ii. ucapan penghargaan iii. permohonan maaf.",
    "1.2.3": "Mendengar untuk memberikan respons terhadap arahan dan pertanyaan secara sopan mengikut situasi di sekolah.",
    "1.2.4": "Mendengar untuk memberikan respons terhadap arahan dan pertanyaan secara sopan mengikut situasi di rumah.",
    "2.1.1": "Mengajuk bunyi persekitaran melalui lagu dan permainan bahasa.",
    "2.1.2": "Menyebut abjad dan bunyi suku kata dengan sebutan yang betul melalui lagu dan permainan bahasa.",
    "2.1.3": "Menyebut perkataan, frasa, dan ujaran yang didengar dengan sebutan yang betul dan intonasi yang sesuai.",
    "2.2.1": "Menyebut dan menggunakan ujaran secara sopan mengikut situasi di sekolah.",
    "2.2.2": "Menyebut dan menggunakan ujaran secara sopan mengikut situasi di rumah.",
    "2.3.1": "Bertutur tentang perihal diri dengan menggunakan perkataan, frasa dan ayat secara spontan dan sopan berdasarkan konteks.",
    "2.3.2": "Bercerita tentang cerita yang mengandungi nilai-nilai murni berdasarkan bahan.",
    "2.3.3": "Berlakon tentang cerita yang mengandungi nilai-nilai murni berdasarkan konteks.",
    "3.1.1": "Membaca untuk mengenal, mengecam simbol dan abjad melalui lagu dan permainan bahasa.",
    "3.1.2": "Membaca suku kata dan perkataan melalui lagu dan permainan bahasa.",
    "3.1.3": "Membaca perkataan, frasa dan ayat dengan sebutan yang betul.",
    "3.2.1": "Membaca ayat dengan sebutan yang betul dan intonasi yang sesuai untuk memahami konteks.",
    "3.2.2": "Membaca untuk memahami maklumat daripada bahan berdasarkan konteks.",
    "3.2.3": "Membaca untuk memberikan respons berdasarkan konteks secara sopan.",
    "4.1.1": "Melakar pelbagai bentuk atau corak yang sesuai.",
    "4.1.2": "Membentuk dan menekap abjad dengan betulnya.",
    "4.1.3": "Menyalin abjad, suku kata, perkataan, frasa dan ayat.",
    "4.2.1": "Menggabungkan dan membentuk suku kata, perkataan dan frasa.",
    "4.2.2": "Membina dan menulis ayat dengan binaan ayat yang betul.",
}

def load_records(root):
    files = [root / "data" / (PREFIX + "rph_candidates_" + part + "_20261205.json")
             for part in ("bermain", "tema1_3", "tema4_6")]
    rows = [r for path in files for r in json.loads(path.read_text(encoding="utf-8"))["records"]]
    assert len(rows) == len({r["record_id"] for r in rows}) == 66
    assert {r["standard_code"] for r in rows} == SP.keys()
    assert all(r["status"] == "DRAF_SEMAKAN_AKADEMIK" for r in rows)
    assert all(r["success_criteria"] in r["reflection"] for r in rows)
    assert not ({28,29,66,67} & {p for r in rows for p in r["textbook_pages"]})
    return rows

def shade(cell, fill):
    node = OxmlElement("w:shd")
    node.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(node)

def text_cell(cell, content, bold=False):
    p = cell.paragraphs[0]
    p.add_run(content).bold = bold
    return p

def add_row(table, label, values):
    row = table.add_row()
    left, right = row.cells
    shade(left, "E8F0F6")
    text_cell(left, label, True)
    for i, (lead, body) in enumerate(values):
        p = right.paragraphs[0] if i == 0 else right.add_paragraph()
        if lead:
            p.add_run(lead).bold = True
        p.add_run(body)
    pr = row._tr.get_or_add_trPr()
    pr.append(OxmlElement("w:cantSplit"))
    return row

def build_word(record, target):
    d = Document()
    s = d.sections[0]
    s.page_width, s.page_height = Mm(210), Mm(297)
    s.top_margin = s.bottom_margin = Mm(12)
    s.left_margin = s.right_margin = Mm(13)
    s.footer_distance = Mm(5)
    normal = d.styles["Normal"]
    normal.font.name, normal.font.size = "Liberation Sans", Pt(11)
    normal.paragraph_format.space_after = Pt(2)
    normal.paragraph_format.line_spacing = 1.0
    h = d.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title = h.add_run("Rancangan Pengajaran Harian")
    title.bold = True
    title.font.size = Pt(15)
    title.font.color.rgb = RGBColor.from_string("254C6C")
    h.paragraph_format.space_after = Pt(4)
    table = d.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.autofit = False
    table.columns[0].width, table.columns[1].width = Mm(43), Mm(141)
    header = table.rows[0]
    a, b = header.cells
    text_cell(a, "Kelas: __________\nTarikh/Hari: __________\nMasa: __________\nBil. Murid: __________")
    p = text_cell(b, "Bahasa Melayu SJK — Tahun 1")
    p.add_run("\nTema: " + record["theme"])
    p.add_run("\nSubtopik: " + record["subtopic"])
    p.add_run("\nTajuk: " + record["title"]).bold = True
    shade(b, "F2F6FB")
    shade(a, "E8F0F6")
    def simple(label, value):
        add_row(table, label, [("", value)])
    simple("Kandungan Pembelajaran", record["focus"])
    simple("Standard Pembelajaran", record["standard_code"] + " " + SP[record["standard_code"]])
    simple("Objektif Pembelajaran", record["objective"])
    simple("Kriteria Kejayaan", record["success_criteria"])
    simple("Set Induksi", "1. " + record["induction"])
    activity_lines = []
    for i, a in enumerate(record["activities"], 1):
        activity_lines.extend([(f"Aktiviti {i}: " + a["title"], ""), ("", "1. " + a["step"])])
    add_row(table, "Aktiviti Utama", activity_lines)
    simple("Penutup", "1. " + record["closure"])
    simple("Pemulihan", record["remedial"])
    simple("Pengayaan", record["enrichment"])
    for k in ("bbm", "emk", "pak21"):
        simple(k.upper(), record[k])
    simple("Pentaksiran", record["assessment"])
    simple("Refleksi", record["reflection"])
    for row in table.rows:
        row.cells[0].width, row.cells[1].width = Mm(43), Mm(141)
    f = s.footer.paragraphs[0]
    f.alignment = WD_ALIGN_PARAGRAPH.CENTER
    f.add_run(STAMP + " | " + record["record_id"]).font.size = Pt(7)
    d.core_properties.title = "Draf RPH — " + record["title"]
    d.core_properties.subject = "KP2027 BM SJK Tahun 1; semakan akademik sahaja"
    d.save(target)
    # Reopen the actual master, ensuring exact academic and reflection text survives.
    actual = Document(target)
    content = "\n".join(c.text for row in actual.tables[0].rows for c in row.cells)
    assert SP[record["standard_code"]] in content
    assert record["reflection"] in content
    assert len(actual.tables) == 1
    assert STAMP in actual.sections[0].footer.paragraphs[0].text

def verify_pdf(pdf, record):
    import fitz
    with fitz.open(pdf) as doc:
        assert len(doc) == 1, (pdf.name, "page count", len(doc))
        page = doc[0]
        assert abs(page.rect.width - 595.28) < 3 and abs(page.rect.height - 841.89) < 3
        txt = " ".join(page.get_text().split())
        assert "DRAF SEMAKAN AKADEMIK" in txt and record["record_id"] in txt
        assert record["success_criteria"] in txt, (pdf.name, "missing criterion")
        assert "Refleksi" in txt and "Tindakan susulan:" in txt
        assert all(0 <= b[0] < b[2] <= page.rect.width and 0 <= b[1] < b[3] <= page.rect.height
                   for b in page.get_text("blocks") if b[4].strip()), pdf.name

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pdf", action="store_true")
    args = parser.parse_args()
    rows = load_records(args.root)
    out = args.output.resolve()
    word = out / "word"
    word.mkdir(parents=True, exist_ok=True)
    for r in rows:
        build_word(r, word / (r["record_id"] + ".docx"))
    print(f"WORD_MASTER_OK count={len(rows)}", flush=True)
    if args.pdf:
        pdf = out / "pdf"
        pdf.mkdir(exist_ok=True)
        converter = shutil.which("libreoffice") or shutil.which("soffice")
        if not converter:
            raise RuntimeError("Real LibreOffice converter is required; PDF not generated")
        # Single converter process with isolated profile; batches prevent giant argument lists.
        profile = (out / "lo-profile").as_uri()
        for start in range(0, len(rows), 12):
            batch = [str(word / (r["record_id"] + ".docx")) for r in rows[start:start+12]]
            subprocess.run([converter, "-env:UserInstallation=" + profile, "--headless",
                            "--convert-to", "pdf", "--outdir", str(pdf), *batch],
                           check=True, timeout=180)
        for r in rows:
            verify_pdf(pdf / (r["record_id"] + ".pdf"), r)
        print(f"PDF_REAL_QA_OK count={len(rows)} single_a4={len(rows)}", flush=True)

if __name__ == "__main__":
    main()
