"""Private candidate builder: Moral SJKC KP2027 V2; same RPT/RPH inventory.

No deployment, no changes to V1, no textbook illustrations or reproduced scans.
Build Word masters first, then convert those files to PDF.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from tools.build_kp2027_moral_y1_rph_candidates import load_records, render_word, shade, normalized

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "audits/kp2027_moral_sjkc_y1_v2_textbook_20261204.json"
DK = ROOT / "audits/kp2027_rpt_t1_pendidikan_moral_20261130.json"
PREFIX = "CIKGULAJU_KP2027_MORAL_SJKC_T1"
ACCENT = "573D70"
LIGHT = "EDE5F5"

def git_blob(path):
    b = path.read_bytes()
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()

def page_numbers(text):
    pages = []
    for part in text.split(","):
        part = part.strip()
        m = re.fullmatch(r"([0-9]+)(?:[–-]([0-9]+))?", part)
        if not m:
            raise ValueError("Unrecognized printed page")
        first = int(m[1])
        last = int(m[2] or first)
        if not 1 <= first <= last <= 83:
            raise ValueError("Printed page outside source")
        pages.extend(range(first, last+1))
    return pages

def inventory():
    mapping = json.loads(MAP.read_text(encoding="utf-8"))
    if mapping["ready"] is not False or mapping["status"] != "QA_HOLD":
        raise ValueError("Release marker changed")
    if git_blob(DK) != mapping["source"]["curriculum_git_blob"]:
        raise ValueError("DK source changed")
    dk = json.loads(DK.read_text(encoding="utf-8"))
    original = load_records()
    refs = mapping["lessons"]
    if len(refs) != 113 or len(original) != 113 or len(mapping["topics"]) != 19:
        raise ValueError("Incorrect inventory size")
    if len({r["task"] for r in refs}) != 113:
        raise ValueError("Repeated textbook task")
    expected = [r["sp"] for r in refs]
    for group in ("A", "B"):
        if expected != [sp for row in dk["calendar"][group] for sp in row["standards"]]:
            raise ValueError("RPT/RPH sequence mismatch")
    if set(expected) != set(dk["standards"]):
        raise ValueError("Incomplete curriculum coverage")
    out = []
    for n, (ref, old) in enumerate(zip(refs, original), 1):
        sp = old["learning_standard"]["code"]
        if ref["number"] != n or sp != ref["sp"] or old["ready"] is not False:
            raise ValueError("Lesson mismatch")
        page_numbers(ref["pages"])
        row = copy.deepcopy(old)
        row.update({
            "id": f"{PREFIX}_PDP{n:03d}",
            "number": n,
            "theme": ref["theme"],
            "topic": ref["topic"],
            "textbook_pages": ref["pages"],
            "textbook_task": ref["task"],
            "textbook_context": ref["context"],
            "version": mapping["version"],
            "school": "SJKC",
            "status": "QA_HOLD",
            "ready": False,
        })
        row["set_induction"] = f"Guru memaparkan buku teks hlm. {ref['pages']} dan meminta murid memerhatikan situasi."
        row["main_activities"][0] = {
            "title": "Teroka Buku Teks",
            "steps": [
                "Guru membimbing pemerhatian: " + ref["context"].rstrip(".") + ".",
                "Murid melaksanakan tugasan: " + ref["task"],
            ],
        }
        row["materials"] = f"Buku teks hlm. {ref['pages']}; " + old["materials"]
        if len(row["main_activities"]) != 3:
            raise ValueError("Incomplete lesson")
        out.append(row)
    return out

def default_reflection(row):
    return ("___ / ___ murid mencapai kriteria (" + row["success_criteria"].rstrip(".") +
            "). ___ murid memerlukan bimbingan. Tindakan susulan: ____________________.")

def rph_word(row, target, teacher=None):
    # Use a copy so SJKC formatting never changes the shared V1 SK source.
    teacher = teacher or {}
    row = copy.deepcopy(row)
    row["reflection"] = default_reflection(row)
    tmp = io.BytesIO()
    render_word(row, tmp, teacher)
    tmp.seek(0)
    doc = Document(tmp)
    doc.core_properties.subject = "Pendidikan Moral SJKC Tahun 1 KP2027 – Semakan"
    table = doc.tables[0]
    old = table.rows[0]._tr
    header = table.add_row()
    for cell, width in zip(header.cells, (42,84,56)):
        cell.width = Mm(width)
    left = header.cells[0]
    right = header.cells[1].merge(header.cells[2])
    shade(left, LIGHT)
    shade(right, LIGHT)
    fill(left, [(label + ": " + (teacher.get(label) or "________"), False)
                for label in ("Kelas", "Tarikh", "Masa", "Bil. Murid")], size=10)
    fill(right, [("Pendidikan Moral SJKC · Tahun 1", False),
                 (row["theme"] + " · " + row["topic"], False),
                 (row["title"], True)], size=10)
    old.addprevious(header._tr)
    table._tbl.remove(old)
    header._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    doc.save(target)

def text_paragraph(parent, value, size=10, bold=False, align=None, after=3):
    p = parent.add_paragraph() if hasattr(parent, "add_paragraph") else parent
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = 1.03
    if align is not None:
        p.alignment = align
    r = p.add_run(value)
    r.font.name = "Calibri"
    r.font.size = Pt(size)
    r.bold = bold
    return p

def fill(cell, lines, size=9, header=False):
    for i, item in enumerate(lines):
        value, bold = item
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.line_spacing = 1.03
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if header else WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(value)
        r.font.name = "Calibri"
        r.font.size = Pt(size)
        r.bold = bold
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

def rpt_word(rows, target, identity=None):
    doc = Document()
    doc.core_properties.title = "RPT Pendidikan Moral SJKC Tahun 1 KP2027"
    doc.core_properties.author = "CikguLaju"
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(297), Mm(210)
    sec.left_margin = sec.right_margin = Mm(12)
    sec.top_margin, sec.bottom_margin = Mm(14), Mm(12)
    sec.header_distance, sec.footer_distance = Mm(6), Mm(6)
    sec.different_first_page_header_footer = True
    style = doc.styles["Normal"]
    style.font.name, style.font.size = "Calibri", Pt(10)
    style.paragraph_format.space_after = Pt(2)
    c = WD_ALIGN_PARAGRAPH.CENTER
    header = sec.header.paragraphs[0]
    header.alignment = c
    r = header.add_run("RANCANGAN PENGAJARAN TAHUNAN · PENDIDIKAN MORAL SJKC · TAHUN 1")
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor.from_string(ACCENT)
    text_paragraph(doc, "CIKGULAJU", 14, True, c, 9)
    text_paragraph(doc, "RANCANGAN PENGAJARAN TAHUNAN", 23, True, c, 5)
    text_paragraph(doc, "PENDIDIKAN MORAL SJKC · TAHUN 1", 19, True, c, 4)
    text_paragraph(doc, "KURIKULUM PERSEKOLAHAN 2027", 13, True, c, 4)
    text_paragraph(doc, "Berpandukan Buku Teks", 13, False, c, 10)
    crest = doc.add_table(rows=1, cols=1)
    crest.alignment = WD_TABLE_ALIGNMENT.CENTER
    crest.autofit = False
    crest.columns[0].width = Mm(33)
    crest.cell(0,0).width = Mm(33)
    crest.rows[0].height = Mm(30)
    shade(crest.cell(0,0), LIGHT)
    fill(crest.cell(0,0), [("LENCANA SEKOLAH", True)], 9, True)
    text_paragraph(doc, "NAMA SEKOLAH", 10, True, c, 2)
    text_paragraph(doc, "____________________________________________", 12, False, c, 9)
    text_paragraph(doc, "NAMA GURU", 10, True, c, 2)
    text_paragraph(doc, "____________________________________________", 12, False, c, 10)
    text_paragraph(doc, "113 PdP · 19 topik · 57 Standard Pembelajaran", 11, False, c, 4)
    text_paragraph(doc, "SEMAKAN PELAKSANAAN", 9, True, c)
    doc.add_page_break()
    text_paragraph(doc, "RANCANGAN PENGAJARAN TAHUNAN 2027", 14, True, c, 5)
    table = doc.add_table(rows=1, cols=5)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = (12, 56, 76, 103, 26)
    for col, width in zip(table.columns, widths):
        col.width = Mm(width)
    labels = ("PdP", "Tema / Tajuk", "Standard Kandungan / Standard Pembelajaran", "Aktiviti / Kriteria Kejayaan", "Buku Teks")
    for cell, width, label in zip(table.rows[0].cells, widths, labels):
        cell.width = Mm(width)
        shade(cell, LIGHT)
        fill(cell, [(label, True)], 9, True)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for row in rows:
        cells = table.add_row().cells
        for cell, width in zip(cells, widths):
            cell.width = Mm(width)
        fill(cells[0], [(f"{row['number']:03d}", True)], 9, True)
        fill(cells[1], [(row["theme"], False), (row["topic"], False), (row["title"], True)])
        sk, sp = row["content_standard"], row["learning_standard"]
        fill(cells[2], [(sk["code"]+" "+sk["text"], True),(sp["code"]+" "+sp["text"],False)])
        fill(cells[3], [(row["textbook_task"], False), ("Kriteria: "+row["success_criteria"], False)])
        fill(cells[4], [("hlm. "+row["textbook_pages"], False)], 9, True)
        table.rows[-1]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    doc.add_page_break()
    text_paragraph(doc, "CATATAN PELAKSANAAN DAN CUTI", 14, True, c, 8)
    for note in (
        "Satu urutan 113 PdP digunakan untuk kedua-dua kumpulan; tarikh pengajaran disesuaikan dengan takwim dan jadual waktu sekolah.",
        "Bilangan dan urutan SP mengikut RPT asal CikguLaju yang dipadankan dengan Dokumen Kurikulum Pendidikan Moral Tahun 1. Hari cuti penggal, cuti umum negeri dan pentaksiran tidak dimasukkan sebagai PdP.",
        "Peruntukkan masa untuk pentaksiran dan pemulihan berdasarkan jadual sekolah. Sahkan tarikh sebenar sebelum digunakan; tiada tarikh cuti baharu direka dalam draf ini.",
        "Aktiviti adalah adaptasi guru daripada situasi dalam buku teks, bukan salinan kandungan buku. Gunakan bahasa pengantar SJKC yang sesuai.",
    ):
        text_paragraph(doc, note, 11, False, None, 5)
    doc.add_page_break()
    text_paragraph(doc, "RUJUKAN PENGAJARAN", 14, True, c, 8)
    text_paragraph(doc, "Kementerian Pendidikan Malaysia. Dokumen Kurikulum Pendidikan Moral Tahun 1, Kurikulum Persekolahan 2027, terbitan 2026. ISBN 978-967-420-803-5.", 11)
    text_paragraph(doc, "Pendidikan Moral Tahun 1, Sekolah Jenis Kebangsaan Cina (He Le Tong Xing), edisi KP2027. Rujukan nombor halaman cetakan 1–83.", 11)
    text_paragraph(doc, "CikguLaju: RPT dan RPH Pendidikan Moral Tahun 1, bank 113 PdP yang dipadankan dengan 57 SP.", 11)
    if identity:
        from web.kp2027_year1_rpt_personalize import _identity_fields
        school,teacher,state,logo=_identity_fields(identity)
        for label,value in (("NAMA SEKOLAH",school),("NAMA GURU",teacher)):
            paragraphs=doc.paragraphs
            hits=[i for i,p in enumerate(paragraphs) if p.text==label]
            if len(hits)!=1:
                raise ValueError("Unexpected RPT cover")
            p=paragraphs[hits[0]+1]
            if value:
                p.runs[0].text=value
        if logo:
            cell=crest.cell(0,0)
            p=cell.paragraphs[0]
            p.clear()
            p.alignment=c
            p.add_run().add_picture(io.BytesIO(logo),height=Mm(24))
    doc.save(target)

def convert_batch(paths, output, profile):
    subprocess.run(["libreoffice", "-env:UserInstallation="+profile.as_uri(), "--headless",
                    "--convert-to", "pdf", "--outdir", str(output), *map(str, paths)],
                   check=True, timeout=180, capture_output=True)

def pdf_layout_text(text):
    text = text.replace("\u00ad", "")
    text = re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", "-", text)
    return normalized(text)

def verify_rph(path, row, *, bm_layout=False):
    import fitz
    with (fitz.open(stream=path,filetype="pdf") if isinstance(path,bytes) else fitz.open(path)) as pdf:
        if len(pdf) != 1:
            raise ValueError(f"RPH {row['number']:03d}: {len(pdf)} pages")
        p = pdf[0]
        if abs(p.rect.width-595.28)>2 or abs(p.rect.height-841.89)>2:
            raise ValueError("RPH not A4")
        text = pdf_layout_text(p.get_text())
        for key, expected in (("title",row["title"]),("sp",row["learning_standard"]["text"]),
                ("textbook_task",row["textbook_task"]),("activity1","Aktiviti 1 –" if bm_layout else "Aktiviti 1:"),
                ("activity2","Aktiviti 2 –" if bm_layout else "Aktiviti 2:"),("activity3","Aktiviti 3 –" if bm_layout else "Aktiviti 3:"),
                ("reflection","Refleksi"),("pages","hlm. "+row["textbook_pages"])):
            if pdf_layout_text(expected) not in text:
                raise ValueError(f"RPH {row['number']:03d}: missing {key}")
        if bm_layout and not all(x in text for x in ("Maklumat Kelas","Pentaksiran / PBD","Pemulihan / Pengayaan")):
            raise ValueError("Kedudukan medan BM tidak sepadan")
        for b in p.get_text("blocks"):
            if b[0]<4 or b[1]<4 or b[2]>p.rect.width-4 or b[3]>p.rect.height-4:
                raise ValueError("RPH bounds")

def verify_rpt(path, rows):
    import fitz
    with (fitz.open(stream=path,filetype="pdf") if isinstance(path,bytes) else fitz.open(path)) as pdf:
        joined = " ".join(pdf_layout_text(p.get_text()) for p in pdf)
        seen = []
        for p in pdf:
            text = p.get_text()
            if not text.strip() or abs(p.rect.width-841.89)>2 or abs(p.rect.height-595.28)>2:
                raise ValueError("Blank or non-landscape RPT page")
            seen.extend(int(n) for n in re.findall(r"(?m)^\s*(\d{3})\s*$", text))
            for b in p.get_text("blocks"):
                if b[0]<3 or b[1]<3 or b[2]>p.rect.width-3 or b[3]>p.rect.height-3:
                    raise ValueError("RPT bounds")
        if seen != list(range(1,114)):
            raise ValueError(f"RPT lesson sequence {len(seen)}/113")
        for row in rows:
            for key,value in (("title",row["title"]),("sp",row["learning_standard"]["text"]),("textbook_task",row["textbook_task"])):
                if pdf_layout_text(value) not in joined:
                    raise ValueError(f"RPT {row['number']:03d}: missing {key}")
        return len(pdf)

def build(out):
    rows = inventory()
    out = out.resolve()
    word, pdf = out/"Word", out/"PDF"
    for d in (word,pdf):
        d.mkdir(parents=True, exist_ok=True)
    paths = []
    for row in rows:
        target = word/(row["id"]+".docx")
        rph_word(row, target)
        paths.append(target)
    rpt = word/(PREFIX+"_RPT.docx")
    rpt_word(rows, rpt)
    paths.append(rpt)
    with tempfile.TemporaryDirectory(prefix="moral-v2-") as tmp:
        for start in range(0,len(paths),12):
            convert_batch(paths[start:start+12], pdf, Path(tmp)/str(start))
    import fitz
    for row in rows:
        target=pdf/(row["id"]+".pdf")
        verify_rph(target, row)
        with fitz.open(target) as document:
            if pdf_layout_text(default_reflection(row)) not in pdf_layout_text(document[0].get_text()):
                raise ValueError(f"RPH {row['number']:03d}: missing criterion-specific reflection")
    pages = verify_rpt(pdf/(rpt.stem+".pdf"), rows)
    if verify_rpt((pdf/(rpt.stem+".pdf")).read_bytes(), rows) != pages:
        raise ValueError("RPT byte-stream verification mismatch")
    files = [{"name": str(p.relative_to(out)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(list(word.glob("*.docx"))+list(pdf.glob("*.pdf")))]
    manifest = {"status":"QA_HOLD","ready":False,"rph":113,"rpt":1,"rpt_pages":pages,
                "standards":57,"files":files,"pdf_from_word":True,
                "remaining":["full visual review","academic final approval","private publication and authenticated download"]}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(f"MORAL_SJKC_V2_QA_HOLD RPH=113 RPT=1 RPT_PAGES={pages} WORD=114 PDF=114")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--inventory-only", action="store_true")
    a = p.parse_args()
    if a.inventory_only:
        print(f"MORAL_SJKC_V2_INVENTORY {len(inventory())}/113")
    else:
        build(a.output)

if __name__ == "__main__":
    main()
