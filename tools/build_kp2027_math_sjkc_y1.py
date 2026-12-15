"""Matematik SJKC KP2027: 125 RPH + one RPT; Word master first; QA candidates only."""
from __future__ import annotations
import argparse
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

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"audits/kp2027_math_sjkc_y1_structured_20261204.json"
LOCK="b64f4cb82a8eb371ea4be1e0502bd11245859294"
PREFIX="CIKGULAJU_KP2027_MATH_SJKC_T1"
ACCENT="244B76"
LIGHT="E5EFFA"

DK_CONTENT={
    "1.1":"1.1 Nilai Nombor",
    "1.2":"1.2 Ikatan nombor",
    "2.1":"2.1 Tambah hingga 30",
    "2.2":"2.2 Tolak dalam lingkungan 30",
    "3.1":"3.1 Wang kertas dan duit syiling",
    "3.2":"3.2 Nilai wang",
    "4.1":"4.1 Bentuk dua dimensi",
    "5.1":"5.1 Masa dalam sehari",
    "5.2":"5.2 Tarikh, hari, minggu, bulan dan tahun",
    "6.1":"6.1 Unit bukan piawai",
    "6.2":"6.2 Unit piawai",
    "7.1":"7.1 Piktograf",
}
def dk_content(row):
    return "; ".join(dict.fromkeys(DK_CONTENT[s["code"].rsplit(".",1)[0]] for s in row["standards"]))

def inventory():
    raw=SOURCE.read_bytes()
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=LOCK:
        raise ValueError("Source lock mismatch")
    obj=json.loads(raw)
    rows=obj["records"]
    if obj["ready"] is not False or obj["status"]!="QA_HOLD" or [r["number"] for r in rows]!=list(range(1,126)):
        raise ValueError("Inventory or release status")
    if len({s["code"] for r in rows for s in r["standards"]})!=30:
        raise ValueError("SP coverage")
    if len({r["textbook_pages"] for r in rows})!=119:
        raise ValueError("Textbook page coverage")
    if sum(r["kind"]=="PENGUKUHAN" for r in rows)!=6:
        raise ValueError("Consolidation count")
    for r in rows:
        dk_content(r)
        if not r["standards"] or len(r["activities"])!=3:
            raise ValueError("Missing standard or activity")
        if any(len(a["steps"])!=2 for a in r["activities"]):
            raise ValueError("Incomplete numbered activities")
        for part in r["textbook_pages"].split(","):
            m=re.fullmatch(r"\s*(\d+)(?:[–-](\d+))?\s*",part)
            if not m or not 1<=int(m[1])<=int(m[2] or m[1])<=119:
                raise ValueError("Invalid textbook page")
    if len({r["objective"] for r in rows})!=125 or any("melaksanakan tugasan" in r["objective"] for r in rows):
        raise ValueError("Objectives must be lesson-specific")
    for n in (28,45,48):
        r=rows[n-1]
        if "18" not in r["objective"] or "18" not in r["success_criteria"] or "18" not in r["activities"][2]["steps"][0]:
            raise ValueError("Mental calculation scope")
    return rows

def shade(cell,color):
    pr=cell._tc.get_or_add_tcPr()
    element=OxmlElement("w:shd")
    element.set(qn("w:fill"),color)
    pr.append(element)

def para(parent,text,bold=False,size=9,first=False,center=False,after=1):
    p=parent.paragraphs[0] if first else parent.add_paragraph()
    p.paragraph_format.space_after=Pt(after)
    p.paragraph_format.space_before=Pt(0)
    p.paragraph_format.line_spacing=1.0
    if center:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=p.add_run(text)
    r.font.name="Arial"
    r.font.size=Pt(size)
    r.bold=bold
    return p

def setup(doc,landscape=False):
    sec=doc.sections[0]
    sec.page_width,sec.page_height=(Mm(297),Mm(210)) if landscape else (Mm(210),Mm(297))
    sec.left_margin=sec.right_margin=Mm(11)
    sec.top_margin=sec.bottom_margin=Mm(10)
    sec.header_distance=sec.footer_distance=Mm(4)
    style=doc.styles["Normal"]
    style.font.name="Arial"
    style.font.size=Pt(9)
    style.paragraph_format.space_after=Pt(0)
    doc.core_properties.author="CikguLaju"
    return sec

def table_setup(table,widths):
    table.alignment=WD_TABLE_ALIGNMENT.CENTER
    table.style="Table Grid"
    table.autofit=False
    for c,w in zip(table.columns,widths):
        c.width=Mm(w)
    margins=OxmlElement("w:tblCellMar")
    for name,value in (("top","36"),("bottom","36"),("left","60"),("right","60")):
        a=OxmlElement("w:"+name);a.set(qn("w:w"),value);a.set(qn("w:type"),"dxa");margins.append(a)
    table._tbl.tblPr.append(margins)

def row_setup(row,widths):
    for c,w in zip(row.cells,widths):
        c.width=Mm(w)
        c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

def reflection_text(r):
    return r["reflection"]

def rph_word(r,target,teacher=None):
    teacher=teacher or {}
    doc=Document()
    setup(doc)
    doc.core_properties.title=r["title"]
    doc.core_properties.subject="Matematik SJKC Tahun 1 KP2027"
    p=para(doc,"Rancangan Pengajaran Harian",True,15,center=True,after=4)
    p.runs[0].font.color.rgb=RGBColor.from_string(ACCENT)
    widths=(42,52,94)
    t=doc.add_table(1,3)
    table_setup(t,widths);row_setup(t.rows[0],widths)
    l=t.cell(0,0).merge(t.cell(0,1));right=t.cell(0,2)
    shade(l,LIGHT);shade(right,"F2F6FB")
    para(l,"Maklumat Kelas",True,10,first=True)
    for label in ("Kelas","Tarikh","Masa","Bil. Murid"):
        para(l,label+": "+(teacher.get(label) or "________________"),False,9)
    para(right,"Matematik SJKC",False,11,first=True)
    para(right,"Tahun 1",False,10)
    para(right,f"Unit {r['unit']}: {r['unit_label']}",False,9)
    para(right,r["title"],True,10)
    def add(label,values):
        row=t.add_row();row_setup(row,widths)
        c=row.cells[0];v=row.cells[1].merge(row.cells[2]);shade(c,LIGHT)
        para(c,label,True,9,first=True)
        for i,(value,bold) in enumerate(values):
            para(v,value,bold,9,first=(i==0),after=0)
    add("Kandungan Pembelajaran",[(dk_content(r),False)])
    add("Standard Pembelajaran",[(s["code"]+" "+s["text"],False) for s in r["standards"]])
    add("Objektif Pembelajaran",[(r["objective"],False)])
    add("Kriteria Kejayaan",[(r["success_criteria"],False)])
    add("Set Induksi",[("1. "+r["induction"],False)])
    a=[]
    for i,act in enumerate(r["activities"],1):
        a.append((f"Aktiviti {i}: "+act["title"],True))
        a.extend((f"{j}. "+step,False) for j,step in enumerate(act["steps"],1))
    add("Aktiviti Utama",a)
    add("Penutup",[("1. "+r["closure"],False)])
    add("Pemulihan",[(r["remedial"],False)])
    add("Pengayaan",[(r["enrichment"],False)])
    for label,key in (("BBM","bbm"),("EMK","emk"),("PAK21","pak21")):
        add(label,[(r[key],False)])
    add("Pentaksiran",[("Rekod evidens berdasarkan kriteria kejayaan serta pemerhatian dalam Aktiviti 3.",False)])
    add("Refleksi",[(teacher.get("Refleksi") or reflection_text(r),False)])
    doc.save(target)

def rpt_word(rows,target,identity=None):
    doc=Document()
    sec=setup(doc,True)
    sec.different_first_page_header_footer=True
    para(sec.header,"RANCANGAN PENGAJARAN TAHUNAN · MATEMATIK SJKC · TAHUN 1",True,9,first=True,center=True)
    para(doc,"CIKGULAJU",True,14,center=True,after=8)
    para(doc,"RANCANGAN PENGAJARAN TAHUNAN",True,23,center=True,after=4)
    para(doc,"MATEMATIK SJKC · TAHUN 1",True,18,center=True,after=4)
    para(doc,"KURIKULUM PERSEKOLAHAN 2027",True,13,center=True,after=7)
    crest=doc.add_table(1,1);crest.alignment=WD_TABLE_ALIGNMENT.CENTER;crest.autofit=False
    crest.columns[0].width=Mm(34);crest.cell(0,0).width=Mm(34)
    crest.rows[0].height=Mm(28)
    shade(crest.cell(0,0),LIGHT)
    para(crest.cell(0,0),"LENCANA SEKOLAH",True,9,first=True,center=True)
    for label in ("NAMA SEKOLAH","NAMA GURU"):
        para(doc,label,True,10,center=True,after=2)
        para(doc,"________________________________________",False,12,center=True,after=8)
    para(doc,"125 PdP · 30 Standard Pembelajaran · Berpandukan Buku Teks",False,11,center=True,after=4)
    para(doc,"SEMAKAN PELAKSANAAN",True,9,center=True)
    doc.add_page_break()
    para(doc,"RANCANGAN PENGAJARAN TAHUNAN 2027",True,14,center=True,after=4)
    widths=(12,45,103,93,22)
    table=doc.add_table(1,5);table_setup(table,widths)
    row_setup(table.rows[0],widths)
    for cell,label in zip(table.rows[0].cells,("PdP","Unit / Tajuk","Kandungan & Standard Pembelajaran","Aktiviti / Kriteria Kejayaan","Buku Teks")):
        shade(cell,LIGHT);para(cell,label,True,9,first=True,center=True)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for r in rows:
        row=table.add_row();row_setup(row,widths);c=row.cells
        para(c[0],f"{r['number']:03d}",True,9,first=True,center=True)
        para(c[1],f"Unit {r['unit']}: {r['unit_label']}",False,9,first=True)
        para(c[1],r["title"],True,9)
        para(c[2],dk_content(r),True,9,first=True,after=0)
        for s in r["standards"]:
            para(c[2],s["code"]+" "+s["text"],False,9,after=0)
        para(c[3],r["activities"][1]["steps"][0],False,9,first=True)
        para(c[3],"Kriteria: "+r["success_criteria"],False,9)
        para(c[4],"hlm. "+r["textbook_pages"],False,9,first=True,center=True)
    doc.add_page_break()
    para(doc,"CATATAN PELAKSANAAN DAN CUTI",True,14,center=True,after=8)
    for s in ("Satu urutan 125 PdP untuk kedua-dua kumpulan. Tarikh ditetapkan berdasarkan takwim dan jadual sekolah; cuti tidak dikira sebagai PdP.",
              "DK Matematik mencadangkan tujuh waktu seminggu (hlm. 18); 125 PdP ialah agihan kerja yang perlu diselaraskan dengan jadual rasmi SJKC.",
              "Guru menyesuaikan tempoh aktiviti mengikut kemampuan murid tanpa mengubah had nombor dan operasi dalam DK.",
              "Bahan pengukuhan tambahan dirancang oleh guru; bukan latihan yang disalin daripada buku teks."):
        para(doc,s,False,11,after=5)
    doc.add_page_break()
    para(doc,"RUJUKAN PENGAJARAN",True,14,center=True,after=8)
    para(doc,"Kementerian Pendidikan Malaysia. Dokumen Kurikulum Matematik Tahun 1, KP2027, ISBN 978-967-420-801-1.",False,11,after=4)
    para(doc,"数字星河 / Matematik Tahun 1 SJKC, ISBN 978-983-77-5207-8. Halaman cetakan 1–119.",False,11,after=4)
    para(doc,"CikguLaju: bank 125 PdP, 30 SP; aktiviti adaptasi guru berpandukan buku teks.",False,11)
    if identity:
        from web.kp2027_year1_rpt_personalize import _identity_fields
        school,teacher,state,logo=_identity_fields(identity)
        for label,value in (("NAMA SEKOLAH",school),("NAMA GURU",teacher)):
            hits=[i for i,p in enumerate(doc.paragraphs) if p.text==label]
            if len(hits)!=1:
                raise ValueError("Unexpected cover placeholder")
            if value:
                doc.paragraphs[hits[0]+1].runs[0].text=value
        if logo:
            p=crest.cell(0,0).paragraphs[0]
            p.clear()
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(io.BytesIO(logo),height=Mm(22))
    doc.save(target)

def norm(s):
    s=s.replace("\u00ad","")
    s=re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)","-",s)
    s=re.sub(r"(?<=\d)[ \t]*\r?\n[ \t]*(?=–\d)","",s)
    s=re.sub(r"(?<=\d–)[ \t]*\r?\n[ \t]*(?=\d)","",s)
    return " ".join(s.split())

def check_pdf(path,rows,rpt=False,teacher=None,*,bm_layout=False):
    import fitz
    with (fitz.open(stream=path,filetype="pdf") if isinstance(path,bytes) else fitz.open(path)) as d:
        if not rpt and len(d)!=1:raise ValueError(f"RPH {rows[0]['number']:03d}: {len(d)} pages")
        width,height=(841.89,595.28) if rpt else (595.28,841.89)
        seen=[];texts=[]
        for p in d:
            if abs(p.rect.width-width)>2 or abs(p.rect.height-height)>2:
                raise ValueError("Wrong page size")
            txt=p.get_text()
            if not txt.strip():raise ValueError("Blank page")
            seen.extend(int(n) for n in re.findall(r"(?m)^\s*(\d{3})\s*$",txt))
            texts.append(norm(txt))
            for b in p.get_text("blocks"):
                if min(b[0],b[1])<4 or b[2]>p.rect.width-4 or b[3]>p.rect.height-4:
                    raise ValueError("Outside safe bounds")
        joined=" ".join(texts)
        if rpt and seen!=list(range(1,126)):raise ValueError("RPT lesson sequence")
        for r in rows:
            checks=[("title",r["title"]),("pages","hlm. "+r["textbook_pages"])]
            checks.extend((s["code"],s["code"]+" "+s["text"]) for s in r["standards"])
            checks.append(("task",r["activities"][1]["steps"][0]))
            checks.append(("criteria",r["success_criteria"]))
            if not rpt:
                headings=tuple(f"Aktiviti {n} –" if bm_layout else f"Aktiviti {n}:" for n in (1,2,3))
                labels=("Pemulihan","Pengayaan","Refleksi")
                if bm_layout:labels+=("Maklumat Kelas","Pentaksiran / PBD","Pemulihan / Pengayaan")
                checks.extend((x,x) for x in (*headings,*labels))
                checks.append(("objektif khusus",r["objective"]))
                checks.append(("refleksi", (teacher or {}).get("Refleksi") or ("Bilangan murid belum menguasai: ______" if bm_layout else reflection_text(r))))
            if rpt:
                checks.append(("kandungan pembelajaran",dk_content(r)))
            for k,v in checks:
                if norm(v) not in joined:
                    raise ValueError(f"PdP {r['number']:03d} missing {k}")
        return len(d)

def build(out):
    rows=inventory()
    out=out.resolve();word=out/"Word";pdf=out/"PDF"
    for p in (word,pdf):p.mkdir(parents=True,exist_ok=True)
    paths=[]
    for r in rows:
        target=word/f"{PREFIX}_PDP{r['number']:03d}.docx"
        rph_word(r,target);paths.append(target)
    rpt=word/(PREFIX+"_RPT.docx");rpt_word(rows,rpt);paths.append(rpt)
    with tempfile.TemporaryDirectory(prefix="math-sjkc-") as tmp:
        for start in range(0,len(paths),12):
            profile=(Path(tmp)/str(start)).as_uri()
            subprocess.run(["libreoffice","-env:UserInstallation="+profile,"--headless","--convert-to","pdf","--outdir",str(pdf),*map(str,paths[start:start+12])],check=True,timeout=180,capture_output=True)
    for r,p in zip(rows,paths):
        check_pdf(pdf/(p.stem+".pdf"),[r])
    pages=check_pdf(pdf/(rpt.stem+".pdf"),rows,rpt=True)
    files=[{"name":str(p.relative_to(out)),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(list(word.glob("*.docx"))+list(pdf.glob("*.pdf")))]
    if len(files)!=252:raise ValueError("Incomplete outputs")
    (out/"manifest.json").write_text(json.dumps({"status":"QA_HOLD","ready":False,"rph":125,"rpt":1,"rpt_pages":pages,"word":126,"pdf":126,"pdf_from_word":True,"files":files},indent=2)+"\n")
    print(f"MATH_SJKC_QA_HOLD RPH=125 RPT=1 RPT_PAGES={pages} WORD=126 PDF=126")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--inventory-only",action="store_true")
    a=parser.parse_args()
    if a.inventory_only:print("MATH_SJKC inventory",len(inventory()),"125/30 SP")
    else:build(a.output)
