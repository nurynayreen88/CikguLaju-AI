"""Generate separate A/B review DOCX from the four audited KP2027 datasets.
Offline only. No production publication or automatic READY promotion.
Run: python tools/kp2027_four_subject_rpt_review.py --output /path/to/review
"""
import argparse
import json
from pathlib import Path
from hashlib import sha256
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
SUBJECTS = {
    "bahasa_inggeris_sk": ("Bahasa Inggeris SK", 24, (151,150)),
    "bahasa_arab": ("Bahasa Arab", 20, (113,113)),
    "pendidikan_islam": ("Pendidikan Islam", 24, (113,113)),
    "pendidikan_moral": ("Pendidikan Moral", 57, (113,113)),
}
ARABIC_NUMBERS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

def load(key):
    path = ROOT / "audits" / f"kp2027_rpt_t1_{key}_20261130.json"
    raw = path.read_bytes()
    data = json.loads(raw)
    _, count, totals = SUBJECTS[key]
    assert len(data["standards"]) == count
    for i, group in enumerate(("A", "B")):
        codes = [c for block in data["calendar"][group] for c in block["standards"]]
        assert len(codes) == totals[i]
        assert set(codes) == set(data["standards"])
    assert all(v.get("content_topic") for v in data["standards"].values())
    return data, sha256(raw).hexdigest()

def rtl(paragraph):
    ppr = paragraph._p.get_or_add_pPr()
    ppr.append(OxmlElement("w:bidi"))
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in paragraph.runs:
        rpr = run._element.get_or_add_rPr()
        rpr.append(OxmlElement("w:rtl"))
        fonts = OxmlElement("w:rFonts")
        for attr in ("ascii", "hAnsi", "cs"):
            fonts.set(qn("w:"+attr), "Amiri")
        rpr.append(fonts)

def render(key, group, data, output):
    name, _, totals = SUBJECTS[key]
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = Cm(29.7), Cm(21)
    sec.top_margin = sec.bottom_margin = Cm(1.5)
    sec.left_margin = sec.right_margin = Cm(1.5)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(3)
    # Preserve positional markers required by the existing Word cover adapter.
    lines = [
        "CIKGULAJU • KP2027", "RANCANGAN PENGAJARAN TAHUNAN", "RPT 2027",
        "KURIKULUM PERSEKOLAHAN 2027", "NAMA SEKOLAH: ",
        "SUBJEK: "+name, "TAHUN: 1", "KUMPULAN: "+group+"     NEGERI: ",
        "NAMA GURU: ", "VERSI SEMAKAN • BELUM DILULUSKAN",
        "Disediakan oleh:      Disemak oleh: ", "",
        "Kumpulan "+group+" • "+str(totals[0 if group=="A" else 1])+" sesi",
        "Rujukan: Dokumen Kurikulum BPK 2026",
    ]
    for i,line in enumerate(lines):
        p=doc.add_paragraph()
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        run=p.add_run(line)
        run.bold=i in (0,1,2,5,9)
        run.font.size=Pt(22 if i in (1,2) else 12)
    doc.add_page_break()
    english=key=="bahasa_inggeris_sk"
    doc.add_heading("2027 Lesson Sequence" if english else "Agihan PdP 2027", level=1)
    table=doc.add_table(rows=1,cols=5)
    table.style="Table Grid"
    table.autofit=False
    for col,width in zip(table.columns,(1.5,3.3,6.2,9.0,6.7)):
        col.width=Cm(width)
    headers=("Lesson","Date range","Content / topic","Learning Standard","Lesson focus") if english else ("PdP","Julat tarikh","Kandungan / tajuk","Standard Pembelajaran","Fokus PdP")
    for cell,label in zip(table.rows[0].cells,headers):
        cell.text=label
        cell.paragraphs[0].runs[0].bold=True
        shade=OxmlElement("w:shd")
        shade.set(qn("w:fill"),"DCEAF5")
        cell._tc.get_or_add_tcPr().append(shade)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    idx=0
    for block in data["calendar"][group]:
        for code in block["standards"]:
            idx+=1
            item=data["standards"][code]
            label=f"{idx:03d}"
            display_code=code
            if key=="pendidikan_islam":
                label=label.translate(ARABIC_NUMBERS)
                display_code=code.translate(ARABIC_NUMBERS)
            cells=table.add_row().cells
            for cell,width in zip(cells,(1.5,3.3,6.2,9.0,6.7)):
                cell.width=Cm(width)
            values=(label,block["from"][8:]+"/"+block["from"][5:7]+" – "+block["until"][8:]+"/"+block["until"][5:7],
                    item["content_topic_code"]+" "+item["content_topic"],
                    display_code+" "+item["statement"],item["activity"])
            for cell,value in zip(cells,values):
                cell.text=value
            if key in ("bahasa_arab","pendidikan_islam"):
                rtl(cells[3].paragraphs[0])
            table.rows[-1]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    assert idx==totals[0 if group=="A" else 1]
    doc.add_page_break()
    doc.add_heading("Cuti dan rujukan",level=1)
    doc.add_paragraph("Semak cuti umum, cuti negeri dan jadual sekolah sebelum menetapkan hari PdP. Senarai cuti terperinci belum dimasukkan dalam versi semakan ini.")
    doc.add_paragraph("Rujukan: "+data["source"])
    doc.add_paragraph("Status HOLD: pengesahan teks asal, buku teks, PBD, kalendar, reka bentuk dan personalisasi PDF masih diperlukan.")
    doc.save(output)
    assert len(Document(output).tables[0].rows)==idx+1

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    manifest={"status":"HOLD","files":[]}
    for key in SUBJECTS:
        data,digest=load(key)
        for group in ("A","B"):
            path=args.output/f"RPT_KP2027_T1_{key}_{group}_SEMAKAN.docx"
            if path.exists():
                raise FileExistsError(path)
            render(key,group,data,path)
            manifest["files"].append({"name":path.name,"sha256":sha256(path.read_bytes()).hexdigest(),"source_sha256":digest})
    with (args.output/"MANIFEST_SEMAKAN.json").open("x",encoding="utf-8") as f:
        json.dump(manifest,f,ensure_ascii=False,indent=2)
if __name__=="__main__":
    main()
