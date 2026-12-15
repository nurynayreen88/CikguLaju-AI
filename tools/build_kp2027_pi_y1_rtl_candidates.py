"""Private Jawi-only RTL Word master; no delivery or access changes."""
from copy import deepcopy
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_TABLE_DIRECTION, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

ROOT=Path(__file__).resolve().parents[1]
AUDITS=ROOT/"audits"
DIGITS=str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩")
def digits(s):
    return str(s).translate(DIGITS)

def load():
    mapping=json.loads((AUDITS/"kp2027_rpt_t1_pendidikan_islam_20261130.json").read_text())
    rows=[]
    for batch in range(1,30):
        date="20261202" if batch<=3 else "20261203"
        src=json.loads((AUDITS/f"kp2027_pendidikan_islam_y1_rph_rtl_batch{batch:02d}_{date}.json").read_text())
        if src["ready"] is not False or len(src["records"])!=(1 if batch==29 else 4):raise ValueError("Invalid private scope")
        rows.extend(src["records"])
    for i,row in enumerate(rows):
        sp=row["learning_standard"]["code"]
        if row["ready"] is not False or row["status"]!="QA_HOLD" or row["id"]!=f"PI-KP2027-Y1-CAND-{i+1:03d}" or any([code for week in mapping["calendar"][g] for code in week["standards"]][i]!=sp for g in ("A","B")) or row["learning_standard"]["text"]!=mapping["standards"][sp]["statement"]:
            raise ValueError("Source mismatch")
    return rows

def rtl_paragraph(p,value,bold=False,size=12,center=False):
    pr=p._p.get_or_add_pPr()
    bidi=OxmlElement("w:bidi");bidi.set(qn("w:val"),"1");pr.append(bidi)
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.RIGHT
    if not center:
        # Logical start aligns to the right for bidi paragraphs in Word and LibreOffice.
        pr.jc.set(qn("w:val"),"start")
    p.paragraph_format.space_before=Pt(0)
    p.paragraph_format.space_after=Pt(2)
    p.paragraph_format.line_spacing=1.02
    r=p.add_run(digits(value))
    r.font.name="Amiri";r.font.size=Pt(size);r.bold=bold
    rp=r._r.get_or_add_rPr()
    fonts=rp.rFonts;fonts.set(qn("w:cs"),"Amiri")
    for tag,val in (("w:rtl","1"),("w:szCs",str(size*2)),("w:bCs","1" if bold else "0")):
        node=OxmlElement(tag);node.set(qn("w:val"),val);rp.append(node)
    return r

def shade(cell):
    node=OxmlElement("w:shd");node.set(qn("w:fill"),"E7F1D9");cell._tc.get_or_add_tcPr().append(node)

def _split_house_order(doc, table):
    """Keep original Jawi rows and RTL table settings in the three house boxes."""
    rows = tuple(table._tbl.findall(qn("w:tr")))
    groups = ((0,1,2,3,4,10,11,12,13), (5,6,7), (8,9,14))
    if len(rows) != 15:
        raise ValueError("Unexpected Jawi RPH layout")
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


def render(row,path,teacher=None,*,house_order=False):
    teacher = teacher or {}
    d=Document();d.core_properties.title=row["title"];d.core_properties.subject="Pendidikan Islam KP2027 Y1 private QA HOLD"
    sec=d.sections[0];sec.page_width=Mm(210);sec.page_height=Mm(297);sec.left_margin=sec.right_margin=Mm(14);sec.top_margin=sec.bottom_margin=Mm(12)
    rtl_paragraph(d.add_paragraph(),"رانچڠن ڤڠاجرن هارين",True,17,True).font.color.rgb=RGBColor.from_string("365126")
    t=d.add_table(rows=1,cols=3);t.style="Table Grid";t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.table_direction=WD_TABLE_DIRECTION.RTL
    widths=(42,84,56)
    for c,w in zip(t.columns,widths):c.width=Mm(w)
    for c,w in zip(t.rows[0].cells,widths):c.width=Mm(w)
    right=t.cell(0,0).merge(t.cell(0,1));left=t.cell(0,2)
    shade(right)
    node=OxmlElement("w:shd");node.set(qn("w:fill"),"F4F7FA");left._tc.get_or_add_tcPr().append(node)
    def fill(c,lines):
        for i,(v,b) in enumerate(lines):rtl_paragraph(c.paragraphs[0] if i==0 else c.add_paragraph(),v,b)
    def meta(cell,label,value="", *, first=False, stop=65):
        p=cell.paragraphs[0] if first else cell.add_paragraph()
        rtl_paragraph(p,label+"\t:"+("\t"+value if value else ""),False,size=10)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(stop),WD_TAB_ALIGNMENT.RIGHT)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(stop+13),WD_TAB_ALIGNMENT.RIGHT)
        p.paragraph_format.line_spacing=1.10
        p.paragraph_format.space_after=Pt(1)
    meta(right,"ماتا ڤلاجرن","ڤنديديقن اسلام",first=True)
    meta(right,"تاهون","١")
    meta(right,"تاجوق",row["title"])
    meta(right,"کندوڠن",row["content_standard"]["text"])
    h=left.paragraphs[0]
    rtl_paragraph(h,"معلومت کلس",True,size=10)
    h.paragraph_format.space_after=Pt(1)
    day=""
    if teacher.get("Tarikh:"):
        from datetime import datetime
        try:
            index=datetime.strptime(teacher["Tarikh:"],"%d/%m/%Y").weekday()
            day=("ايسنين","سلاسا","رابو","خميس","جمعة","سبتو","احد")[index]
        except ValueError:
            pass
    for label,value in (("کلس",teacher.get("Kelas:")),("تاريخ",teacher.get("Tarikh:")),
                        ("هاري",day),("ماس",teacher.get("Masa:")),("بيلڠن موريد",teacher.get("Bil. Murid:"))):
        meta(left,label,value or "",stop=72)
    def add(label,lines):
        cells=t.add_row().cells
        for c,w in zip(cells,widths):c.width=Mm(w)
        content=cells[1].merge(cells[2]);shade(cells[0]);fill(cells[0],[(label,True)]);fill(content,lines)
    for label,k in (("ستندرد کندوڠن","content_standard"),("ستندرد ڤمبلاجرن","learning_standard")):
        v=row[k];add(label,[(v["code"]+" "+v["text"],False)])
    add("اوبجيکتيف ڤمبلاجرن",[(row["objective"],False)])
    add("کريتيريا کجاياءن",[(row["success_criteria"],False)])
    add("سيت ايندوکسي",[("١. "+row["set_induction"],False)])
    lines=[]
    for i,act in enumerate(row["main_activities"],1):
        lines.append((f"اکتيۏيتي {i}: "+act["title"],True))
        lines.extend((f"{n}. "+s,False) for n,s in enumerate(act["steps"],1))
    add("اکتيۏيتي اوتام",lines)
    add("ڤنوتوڤ",[("١. "+row["closure"],False)])
    for label,k in (("ڤموليهن","remedial"),("ڤڠاياءن","enrichment"),("نيلاي مورني","cross_curricular_element"),("ڤمبلاجرن ابد ک٢١","pak21"),("باهن بنتو مڠاجر","materials"),("ڤنتکسيرن","assessment"),("ريفليکسي","reflection")):
        value = row[k]
        if k == "reflection":
            manual = teacher.get("_reflection")
            criterion = " ".join(row["success_criteria"].split())
            value = manual or (criterion + "\nبيلڠن موريد مڠواساءي: "
                              "\nبيلڠن موريد بلوم مڠواساءي:     تيندقن سوسولن: بيمبيڠن مڠيکوت اکتيۏيتي ڤموليهن.")
        add(label,[(value,False)])
    for tr in t.rows:
        tr._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for cell in tr.cells:cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    if house_order:
        _split_house_order(d, t)
    d.save(path)

def main():
    import argparse,fitz
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--start",type=int,default=1);p.add_argument("--end",type=int,default=113);a=p.parse_args()
    if not 1<=a.start<=a.end<=113:raise ValueError("Invalid range")
    out=a.output.resolve();word=out/"Word";pdf=out/"PDF";preview=out/"Previews"
    for folder in (word,pdf,preview):folder.mkdir(parents=True,exist_ok=True)
    rows=load()[a.start-1:a.end]
    for row in rows:render(row,word/(row["id"]+".docx"))
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["libreoffice","-env:UserInstallation="+Path(tmp).as_uri(),"--headless","--convert-to","pdf","--outdir",str(pdf),*map(str,word.glob("*.docx"))],check=True,timeout=180)
    results=[]
    for row in rows:
        key=row["id"];w=word/(key+".docx");f=pdf/(key+".pdf")
        with fitz.open(f) as doc:
            if len(doc)!=1:raise ValueError(key+" pagination")
            page=doc[0]
            if abs(page.rect.width-595.28)>2 or abs(page.rect.height-841.89)>2:raise ValueError(key+" A4")
            text=page.get_text()
            if sum("\u0600"<=ch<="\u06ff" for ch in text)<200 or "\ufffd" in text:raise ValueError(key+" Arabic extraction")
            page.get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(preview/(key+".png"))
        results.append({"id":key,"ready":False,"status":"QA_HOLD","single_a4":True,"pdf_from_word":True,"word_sha256":hashlib.sha256(w.read_bytes()).hexdigest(),"pdf_sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"visual_review_pending":True})
    (out/"manifest.json").write_text(json.dumps({"ready":False,"records":results},indent=2)+"\n")
if __name__=="__main__":main()
