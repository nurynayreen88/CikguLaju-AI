"""Private KP2027 Pendidikan Moral Year 1 candidate print builder. Never grants access."""
from copy import deepcopy
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
AUDITS = ROOT / "audits"

def load_records():
    mapping = json.loads((AUDITS / "kp2027_rpt_t1_pendidikan_moral_20261130.json").read_text())
    records = []
    for batch in range(1, 9):
        date = "20261202" if batch <= 3 else "20261203"
        data = json.loads((AUDITS / f"kp2027_pendidikan_moral_y1_rph_batch{batch:02d}_{date}.json").read_text())
        if data["ready"] is not False:
            raise ValueError("Unexpected release status")
        records.extend(data["records"])
    calendars = {g: [sp for row in mapping["calendar"][g] for sp in row["standards"]] for g in ("A","B")}
    if len(records) != 113:
        raise ValueError("Wrong batch size")
    for i, row in enumerate(records, 1):
        if row["id"] != f"PM-KP2027-Y1-CAND-{i:03d}" or row["ready"] is not False or row["status"] != "QA_HOLD":
            raise ValueError("Invalid candidate")
        sp = row["learning_standard"]["code"]
        source = mapping["standards"][sp]
        if any(sp != values[i-1] for values in calendars.values()) or row["learning_standard"]["text"] != source["statement"] or row["content_standard"]["text"] != source["content_topic"] or row["content_standard"]["code"] != source["content_topic_code"]:
            raise ValueError("Source mapping mismatch")
    return records

def shade(cell, fill):
    node = OxmlElement("w:shd")
    node.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(node)

def paragraph(cell, text, bold=False, first=False, size=11):
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.line_spacing = 1.12
    r = p.add_run(text)
    r.bold = bold
    r.font.name = "Calibri"
    r.font.size = Pt(size)
    return p

def _split_house_order(doc, table):
    """Keep original Moral rows and existing table settings in the three house boxes."""
    rows = tuple(table._tbl.findall(qn("w:tr")))
    groups = ((0,1,2,3,4,10,11,12,13), (5,6,7), (8,9,14))
    if len(rows) != 15:
        raise ValueError("Unexpected Moral RPH layout")
    for n, group in enumerate(groups):
        if n:
            gap = doc.add_paragraph()
            fmt = gap.paragraph_format
            fmt.space_before = fmt.space_after = Pt(0)
            fmt.line_spacing = Pt(5)
            table._tbl.addprevious(gap._p)
        section = deepcopy(table._tbl)
        for item in list(section.findall(qn("w:tr"))):
            section.remove(item)
        for index in group:
            section.append(deepcopy(rows[index]))
        table._tbl.addprevious(section)
    table._tbl.getparent().remove(table._tbl)


def render_word(row, path, teacher=None, *, house_order=False):
    teacher = teacher or {}
    doc = Document()
    doc.core_properties.title = row["title"]
    doc.core_properties.subject = "KP2027 Pendidikan Moral Tahun 1 - QA HOLD"
    doc.core_properties.author = "CikguLaju"
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(14)
    sec.top_margin = sec.bottom_margin = Mm(12)
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(1)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run("Rancangan Pengajaran Harian")
    run.bold = True
    run.font.size = Pt(16)
    run.font.color.rgb = RGBColor.from_string("573D70")
    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    for col, width in zip(table.columns, (42, 84, 56)):
        col.width = Mm(width)
    for cell, width in zip(table.rows[0].cells, (42, 84, 56)):
        cell.width = Mm(width)
    left = table.cell(0,0).merge(table.cell(0,1))
    right = table.cell(0,2)
    shade(left,"EDE5F5")
    shade(right,"F4F7FA")
    def metadata_line(cell, label, value="", first=False, stop=65):
        p = paragraph(cell, label+"\t:"+(" "+value if value else ""),
                      first=first, size=10)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(stop))
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.left_indent = Pt(stop+7)
        p.paragraph_format.first_line_indent = Pt(-stop-7)
    metadata_line(left, "Subjek", "Pendidikan Moral", True)
    metadata_line(left, "Tahun", "1")
    metadata_line(left, "Tajuk", row["title"])
    metadata_line(left, "Kandungan", row["content_standard"]["text"])
    p = paragraph(right,"Maklumat Kelas",bold=True,first=True,size=10)
    p.paragraph_format.space_after = Pt(1)
    day = teacher.get("Hari") or ""
    if not day and teacher.get("Tarikh"):
        from datetime import datetime
        try:
            weekday = datetime.strptime(teacher["Tarikh"], "%d/%m/%Y").weekday()
        except ValueError:
            pass
        else:
            day = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")[weekday]
    for label in ("Kelas","Tarikh","Hari","Masa","Bil. Murid"):
        value = day if label == "Hari" else teacher.get(label,"") or ""
        metadata_line(right, label, value, stop=62)
    def add(label, values):
        cells = table.add_row().cells
        for cell, width in zip(cells,(42,84,56)):
            cell.width = Mm(width)
        content = cells[1].merge(cells[2])
        shade(cells[0],"EDE5F5")
        paragraph(cells[0],label,True,True)
        for j, (value, bold) in enumerate(values):
            paragraph(content,value,bold,j==0)
    for label, key in (("Standard Kandungan","content_standard"),("Standard Pembelajaran","learning_standard")):
        value = row[key]
        add(label,[(value["code"]+" "+value["text"],False)])
    for label,key in (("Objektif Pembelajaran","objective"),("Kriteria Kejayaan","success_criteria")):
        add(label,[(row[key],False)])
    add("Set Induksi",[("1. "+row["set_induction"],False)])
    acts = []
    for n, activity in enumerate(row["main_activities"],1):
        acts.append((f"Aktiviti {n}: {activity['title']}",True))
        acts.extend((f"{j}. {step}",False) for j,step in enumerate(activity["steps"],1))
    add("Aktiviti Utama",acts)
    add("Penutup",[("1. "+row["closure"],False)])
    add("Pemulihan",[(row["remedial"],False)])
    add("Pengayaan",[(row["enrichment"],False)])
    for label,key in (("EMK","cross_curricular_element"),("PAK21","pak21"),("BBM","materials"),("Pentaksiran","assessment")):
        add(label,[(row[key],False)])
    manual = teacher.get("Refleksi")
    criterion = " ".join(row["success_criteria"].split())
    reflection = manual or (criterion + "\nBilangan murid menguasai: "
                            "\nBilangan murid belum menguasai:     Susulan: bimbingan mengikut aktiviti pemulihan.")
    add("Refleksi",[(reflection,False)])
    for tr in table.rows:
        pr = tr._tr.get_or_add_trPr()
        pr.append(OxmlElement("w:cantSplit"))
        for cell in tr.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    if house_order:
        _split_house_order(doc, table)
        from web.rph_black_type import apply
        apply(doc)
    doc.save(path)

def normalized(text):
    return " ".join(text.split())

def check_pdf(path,row):
    import fitz
    with fitz.open(path) as pdf:
        if len(pdf)!=1:
            raise ValueError(f"{row['id']} page count {len(pdf)}")
        page=pdf[0]
        if abs(page.rect.width-595.28)>2 or abs(page.rect.height-841.89)>2:
            raise ValueError("Not A4")
        text=normalized(page.get_text())
        for val in (row["title"],row["content_standard"]["text"],row["learning_standard"]["text"],"Aktiviti 1:","Aktiviti 2:","Aktiviti 3:","Pemulihan","Pengayaan","Refleksi"):
            if normalized(val) not in text:
                raise ValueError(f"{row['id']} missing {val}")
        for block in page.get_text("blocks"):
            if block[0]<5 or block[1]<5 or block[2]>page.rect.width-5 or block[3]>page.rect.height-5:
                raise ValueError(f"{row['id']} text outside safe page bounds")
        return page.get_pixmap(matrix=fitz.Matrix(1.3,1.3))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--start",type=int,default=1)
    p.add_argument("--end",type=int,default=113)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if not 1<=args.start<=args.end<=113:
        raise ValueError("Invalid range")
    selected=load_records()[args.start-1:args.end]
    out=args.output.resolve()
    word=out/"Word"; pdf=out/"PDF"; previews=out/"Previews"
    for d in (word,pdf,previews): d.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for row in selected:
        render_word(row,word/(row["id"]+".docx"))
    with tempfile.TemporaryDirectory(prefix="moral-rph-lo-") as tmp:
        for i in range(0,len(selected),12):
            batch=selected[i:i+12]
            profile=(Path(tmp)/str(i)).as_uri()
            subprocess.run(["libreoffice","-env:UserInstallation="+profile,"--headless","--convert-to","pdf","--outdir",str(pdf),*[str(word/(r["id"]+".docx")) for r in batch]],check=True,timeout=180)
            for row in batch:
                stem=row["id"]
                w=word/(stem+".docx"); f=pdf/(stem+".pdf")
                pix=check_pdf(f,row)
                pix.save(previews/(stem+".png"))
                manifest.append({"id":stem,"status":"QA_HOLD","ready":False,"word_sha256":hashlib.sha256(w.read_bytes()).hexdigest(),"pdf_sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"single_a4":True,"pdf_from_word":True})
    (out/"manifest.json").write_text(json.dumps({"status":"QA_HOLD","ready":False,"count":len(manifest),"records":manifest},indent=2)+"\n")
    print(f"QA HOLD: {len(manifest)} Word masters and converted single-page PDFs")

if __name__=="__main__":
    main()
