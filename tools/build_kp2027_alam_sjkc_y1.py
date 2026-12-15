"""Alam dan Manusia SJKC KP2027: 93 RPH + one RPT; Word master first; QA candidates only."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
LOCKS={'kp2027_alam_sjkc_y1_rph_001_033_20261205.json': 'e68a5da6a489007c74e6b695b9b5cc7423cfd819676b24fa4bfe6c484139259a', 'kp2027_alam_sjkc_y1_rph_034_067_20261205.json': '48b294653f27f8261840f00bb72ecab35e643b85abaa444d9643a10321fb89ec', 'kp2027_alam_sjkc_y1_rph_068_093_20261205.json': '2bf2bcb305125e5285aede948533639b70911ffafcfac13e423cd6e0db25a92a'}
PREFIX="CIKGULAJU_KP2027_ALAM_SJKC_T1"
ACCENT="315D46"
LIGHT="E5F1E8"

def inventory():
    rows=[]
    for name,lock in LOCKS.items():
        raw=(ROOT/"audits"/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=lock:
            raise ValueError("Source lock mismatch")
        obj=json.loads(raw)
        if obj["status"]!="QA_HOLD" or obj["ready"] is not False:
            raise ValueError("Release gate")
        rows.extend(obj["records"])
    if [r["number"] for r in rows]!=list(range(1,94)):
        raise ValueError("Sequence mismatch")
    if len({r["standards"][0]["code"] for r in rows})!=83:
        raise ValueError("SP coverage")
    if len({r["success_criteria"] for r in rows})!=93:
        raise ValueError("Duplicate success criteria")
    for r in rows:
        if r["status"]!="QA_HOLD" or len(r["standards"])!=1 or len(r["activities"])!=3:
            raise ValueError("Incomplete RPH or release status")
        if any(not a["steps"] for a in r["activities"]):
            raise ValueError("Missing activity")
        if any(not 1<=int(p.strip())<=121 for p in r["textbook_pages"].split(",")):
            raise ValueError("Textbook page outside printed range")
    return rows

def shade(cell,color):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    pr=cell._tc.get_or_add_tcPr()
    element=OxmlElement("w:shd")
    element.set(qn("w:fill"),color)
    pr.append(element)

def para(parent,text,bold=False,size=9,first=False,center=False,after=1):
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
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
    from docx.shared import Mm, Pt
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
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm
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
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.shared import Mm
    for c,w in zip(row.cells,widths):
        c.width=Mm(w)
        c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

def default_reflection(r):
    return ("___ / ___ murid mencapai kriteria (" + r["success_criteria"].removeprefix("Murid dapat ").rstrip(".") +
            "). ___ murid memerlukan bimbingan. Tindakan susulan: ____________________.")

def rph_word(r,target,teacher=None):
    from docx import Document
    from docx.shared import RGBColor
    teacher=teacher or {}
    doc=Document()
    setup(doc)
    doc.core_properties.title=r["title"]
    doc.core_properties.subject="Alam dan Manusia SJKC Tahun 1 KP2027"
    p=para(doc,"Rancangan Pengajaran Harian",True,15,center=True,after=4)
    p.runs[0].font.color.rgb=RGBColor.from_string(ACCENT)
    widths=(42,86,60)
    t=doc.add_table(1,3)
    table_setup(t,widths);row_setup(t.rows[0],widths)
    l=t.cell(0,0);right=t.cell(0,1).merge(t.cell(0,2))
    shade(l,LIGHT);shade(right,LIGHT)
    for i,label in enumerate(("Kelas","Tarikh","Masa","Bil. Murid")):
        para(l,label+": "+(teacher.get(label) or "________"),False,10,first=i==0,after=1)
    para(right,"Alam dan Manusia SJKC · Tahun 1",False,11,first=True)
    para(right,r["theme"]+" · "+r["topic"],False,10)
    para(right,r["title"],True,11)
    def add(label,values):
        row=t.add_row();row_setup(row,widths)
        c=row.cells[0];v=row.cells[1].merge(row.cells[2]);shade(c,LIGHT)
        para(c,label,True,10,first=True)
        for i,(value,bold) in enumerate(values):
            para(v,value,bold,10.5,first=(i==0),after=1)
    add("Buku Teks", [("hlm. "+r["textbook_pages"], False)])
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
    add("Pentaksiran",[(r["assessment"],False)])
    add("Refleksi",[(teacher.get("Refleksi") or default_reflection(r),False)])
    doc.save(target)

def rpt_word(rows,target,identity=None):
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.shared import Mm
    doc=Document()
    sec=setup(doc,True)
    sec.different_first_page_header_footer=True
    para(sec.header,"RANCANGAN PENGAJARAN TAHUNAN · ALAM DAN MANUSIA SJKC · TAHUN 1",True,9,first=True,center=True)
    para(doc,"CIKGULAJU",True,14,center=True,after=8)
    para(doc,"RANCANGAN PENGAJARAN TAHUNAN",True,23,center=True,after=4)
    para(doc,"ALAM DAN MANUSIA SJKC · TAHUN 1",True,18,center=True,after=4)
    para(doc,"KURIKULUM PERSEKOLAHAN 2027",True,13,center=True,after=7)
    crest=doc.add_table(1,1);crest.alignment=WD_TABLE_ALIGNMENT.CENTER;crest.autofit=False
    crest.columns[0].width=Mm(34);crest.cell(0,0).width=Mm(34)
    crest.rows[0].height=Mm(28)
    shade(crest.cell(0,0),LIGHT)
    para(crest.cell(0,0),"LENCANA SEKOLAH",True,9,first=True,center=True)
    for label in ("NAMA SEKOLAH","NAMA GURU"):
        para(doc,label,True,10,center=True,after=2)
        para(doc,"________________________________________",False,12,center=True,after=8)
    para(doc,"93 PdP · 83 Standard Pembelajaran · Berpandukan Buku Teks",False,11,center=True,after=4)
    para(doc,"SEMAKAN PELAKSANAAN",True,9,center=True)
    doc.add_page_break()
    para(doc,"RANCANGAN PENGAJARAN TAHUNAN 2027",True,14,center=True,after=4)
    widths=(12,45,103,93,22)
    table=doc.add_table(1,5);table_setup(table,widths)
    row_setup(table.rows[0],widths)
    for cell,label in zip(table.rows[0].cells,("PdP","Tema / Tajuk","Standard Pembelajaran","Aktiviti / Kriteria Kejayaan","Buku Teks")):
        shade(cell,LIGHT);para(cell,label,True,9,first=True,center=True)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for r in rows:
        row=table.add_row();row_setup(row,widths);c=row.cells
        para(c[0],f"{r['number']:03d}",True,9,first=True,center=True)
        para(c[1],r["theme"]+" — "+r["topic"],False,9,first=True)
        para(c[1],r["title"],True,9)
        for i,s in enumerate(r["standards"]):
            para(c[2],s["code"]+" "+s["text"],False,9,first=i==0,after=0)
        para(c[3],r["activities"][1]["steps"][0],False,9,first=True)
        para(c[3],"Kriteria: "+r["success_criteria"],False,9)
        para(c[4],"hlm. "+r["textbook_pages"],False,9,first=True,center=True)
    doc.add_page_break()
    para(doc,"CATATAN PELAKSANAAN DAN CUTI",True,14,center=True,after=8)
    for s in ("Satu urutan 93 PdP untuk kedua-dua kumpulan. Tarikh ditetapkan berdasarkan takwim dan jadual sekolah; cuti tidak dikira sebagai PdP.",
              "Guru menyesuaikan skop aktiviti dengan masa dan kemampuan murid. Pentaksiran berdasarkan evidens sebenar dan kriteria kejayaan.",
              "Buku teks SJKC menjadi sumber utama; penyesuaian guru bagi SP yang tidak mempunyai tugasan eksplisit ditanda dalam rekod sumber.",
              "Lindungi privasi murid. Jalankan aktiviti keselamatan, deria dan pembinaan dengan bahan selamat serta pengawasan guru."):
        para(doc,s,False,11,after=5)
    doc.add_page_break()
    para(doc,"RUJUKAN PENGAJARAN",True,14,center=True,after=8)
    para(doc,"Kementerian Pendidikan Malaysia. Dokumen Kurikulum Alam dan Manusia: Pembelajaran Bersepadu Tahun 1, KP2027, ISBN 978-967-420-806-6.",False,11,after=4)
    para(doc,"Alam dan Manusia: Pembelajaran Bersepadu Tahun 1 SJKC, ISBN 978-629-492-574-8. Halaman cetakan 1–121.",False,11,after=4)
    para(doc,"CikguLaju: bank 93 PdP, 83 SP; aktiviti adaptasi guru berpandukan buku teks.",False,11)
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
    return " ".join(s.split())

def check_pdf(path,rows,rpt=False,*,bm_layout=False):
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
        if rpt and seen!=list(range(1,94)):raise ValueError("RPT lesson sequence")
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
    with tempfile.TemporaryDirectory(prefix="alam-sjkc-") as tmp:
        for start in range(0,len(paths),12):
            profile=(Path(tmp)/str(start)).as_uri()
            subprocess.run(["libreoffice","-env:UserInstallation="+profile,"--headless","--convert-to","pdf","--outdir",str(pdf),*map(str,paths[start:start+12])],check=True,timeout=180,capture_output=True)
    import fitz
    for r,p in zip(rows,paths):
        target=pdf/(p.stem+".pdf")
        check_pdf(target,[r])
        with fitz.open(target) as document:
            if norm(default_reflection(r)) not in norm(document[0].get_text()):
                raise ValueError(f"PdP {r['number']:03d} missing criterion-specific reflection")
    pages=check_pdf(pdf/(rpt.stem+".pdf"),rows,rpt=True)
    files=[{"name":str(p.relative_to(out)),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(list(word.glob("*.docx"))+list(pdf.glob("*.pdf")))]
    if len(files)!=188:raise ValueError("Incomplete outputs")
    (out/"manifest.json").write_text(json.dumps({"status":"QA_HOLD","ready":False,"rph":93,"rpt":1,"rpt_pages":pages,"word":94,"pdf":94,"pdf_from_word":True,"files":files},indent=2)+"\n")
    print(f"ALAM_SJKC_QA_HOLD RPH=93 RPT=1 RPT_PAGES={pages} WORD=94 PDF=94")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--inventory-only",action="store_true")
    a=parser.parse_args()
    if a.inventory_only:print("ALAM_SJKC inventory",len(inventory()),"93/83 SP")
    else:build(a.output)
