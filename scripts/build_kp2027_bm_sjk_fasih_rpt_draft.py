"""Private BM SJK FASIH RPT candidate, limited to 66 verified visible source anchors."""
from pathlib import Path
import argparse, json, re, shutil, subprocess
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from build_kp2027_bm_sjk_fasih_drafts import load_records, SP

SK = {
    "1.1": "Mendengar dan memahami maklumat penting dengan telitinya.",
    "1.2": "Mendengar dan memberikan respons terhadap maklumat yang disaring secara sopan.",
    "2.1": "Bertutur berdasarkan maklumat penting secara sopan dalam pelbagai situasi.",
    "2.2": "Bertutur dan memberikan respons terhadap maklumat yang disaring secara berhemah.",
    "2.3": "Bertutur dan menyampaikan pelbagai maklumat secara berhemah.",
    "3.1": "Membaca pelbagai bahan dan mendapatkan maklumat penting.",
    "3.2": "Membaca dan memahami pelbagai maklumat penting secara jelas dan tepat.",
    "4.1": "Menulis ayat secara mekanis dengan betulnya dan kemasnya.",
    "4.2": "Membina dan menulis ayat yang bermakna.",
}
THEMES = {"Bermain Sambil Belajar": "Bermain Sambil Belajar", "Sayangi Keluarga": "Tema 1: Sayangi Keluarga", "Hidup Selesa": "Tema 2: Hidup Selesa", "Bersih dan Sihat": "Tema 3: Bersih dan Sihat", "Kami Selamat": "Tema 4: Kami Selamat", "Hidup Harmoni": "Tema 5: Hidup Harmoni", "Budaya Kita": "Tema 6: Budaya Kita"}
STAMP="DRAF SEMAKAN AKADEMIK — AGIHAN TAHUNAN BELUM DISAHKAN"
STEM="CIKGULAJU_KP2027_BM_SJK_FASIH_T1_RPT_DRAF"
WIDTHS=(54,53,75,66,25)

def p(parent,text,bold=False,size=9,first=False,center=False,after=2):
    para=parent.paragraphs[0] if first else parent.add_paragraph()
    para.paragraph_format.space_after=Pt(after)
    para.paragraph_format.line_spacing=1.0
    if center: para.alignment=WD_ALIGN_PARAGRAPH.CENTER
    run=para.add_run(text); run.bold=bold; run.font.size=Pt(size)
    return para

def shade(cell):
    s=OxmlElement("w:shd");s.set(qn("w:fill"),"E8F0F6");cell._tc.get_or_add_tcPr().append(s)

def row_setup(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    for c,w in zip(row.cells,WIDTHS):c.width=Mm(w)

def build(rows,target):
    doc=Document(); sec=doc.sections[0]
    sec.orientation=WD_ORIENT.LANDSCAPE
    sec.page_width,sec.page_height=Mm(297),Mm(210)
    sec.left_margin=sec.right_margin=Mm(12)
    sec.top_margin=Mm(12);sec.bottom_margin=Mm(11)
    sec.header_distance=Mm(4);sec.footer_distance=Mm(4)
    sec.different_first_page_header_footer=True
    normal=doc.styles["Normal"];normal.font.name="Liberation Sans";normal.font.size=Pt(9)
    p(sec.header,"RANCANGAN PENGAJARAN TAHUNAN · BAHASA MELAYU SJK · TAHUN 1",True,9,True,True)
    p(sec.footer,STAMP,False,7,True,True)
    p(doc,"CIKGULAJU",True,14,center=True,after=8)
    p(doc,"RANCANGAN PENGAJARAN TAHUNAN",True,23,center=True,after=5)
    p(doc,"BAHASA MELAYU SJK · TAHUN 1",True,18,center=True)
    p(doc,"FASIH · KURIKULUM PERSEKOLAHAN 2027",True,13,center=True,after=8)
    crest=doc.add_table(1,1);crest.alignment=WD_TABLE_ALIGNMENT.CENTER;crest.autofit=False
    crest.columns[0].width=Mm(34);crest.cell(0,0).width=Mm(34);crest.rows[0].height=Mm(28)
    shade(crest.cell(0,0));p(crest.cell(0,0),"LENCANA SEKOLAH",True,9,True,True)
    for label in ("NAMA SEKOLAH","NAMA GURU"):
        p(doc,label,True,10,center=True);p(doc,"________________________________________",size=12,center=True,after=8)
    p(doc,"66 cadangan pengajaran · 26 Standard Pembelajaran · 16 subtopik",size=11,center=True)
    p(doc,STAMP,True,10,center=True)
    p(doc,"Bukan jumlah PdP tahunan rasmi; halaman BT dan agihan waktu masih belum lengkap.",size=10,center=True)
    doc.add_page_break()
    p(doc,"RANCANGAN PENGAJARAN TAHUNAN 2027 — DRAF URUTAN SUMBER",True,13,center=True,after=3)
    table=doc.add_table(rows=1,cols=5);table.style="Table Grid";table.autofit=False
    for col,w in zip(table.columns,WIDTHS):col.width=Mm(w)
    row_setup(table.rows[0])
    for c,t in zip(table.rows[0].cells,("Tema / Subtopik / Tajuk","Standard Kandungan","Standard Pembelajaran","Aktiviti / Kriteria Kejayaan","Buku Teks / Buku Aktiviti")):
        shade(c);p(c,t,True,9,True,True)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for r in rows:
        row=table.add_row();row_setup(row);c=row.cells;code=r["standard_code"];key=code.rsplit(".",1)[0]
        p(c[0],THEMES[r["theme"]],True,9,True)
        p(c[0],r["subtopic"],size=9);p(c[0],r["title"],True,9)
        p(c[1],key+" "+SK[key],size=9,first=True)
        p(c[2],code+" "+SP[code],size=9,first=True)
        p(c[3],r["activities"][1]["step"],size=9,first=True)
        p(c[3],"Kriteria: "+r["success_criteria"],size=9)
        p(c[4],"BT "+", ".join(map(str,r["textbook_pages"])),size=9,first=True)
        p(c[4],"BA "+(", ".join(map(str,r["activity_book_pages"])) if r["activity_book_pages"] else "belum dipadankan"),size=9)
    doc.add_page_break()
    p(doc,"CATATAN PELAKSANAAN DAN CUTI",True,14,center=True,after=6)
    for s in ("Satu dokumen untuk Kumpulan A dan B. Tidak ada tarikh minggu tetap; guru menggunakan takwim dan jadual sekolah.",
        "Agihan PdP tahunan tidak ditetapkan kerana agihan waktu rasmi Bahasa Melayu SJK dan PPPBT belum tersedia dalam sumber semasa. 66 rekod ialah urutan cadangan berdasarkan halaman buku, bukan 66 jumlah PdP tahunan.",
        "Halaman BT 28, 29, 66 dan 67 tiada dalam imbasan. BA 27, 61 dan 62 masih memerlukan semakan silang. Jangan dianggap liputan halaman lengkap.",
        "Untuk mengelakkan rekaan sumber, cadangan tambahan hanya akan dibuat selepas halaman dan agihan waktu diperoleh. Cuti dan pengumuman sekolah tidak dikira sebagai PdP."):
        p(doc,s,size=11,after=5)
    doc.add_page_break()
    p(doc,"RUJUKAN PENGAJARAN",True,14,center=True,after=6)
    for s in ("Kementerian Pendidikan Malaysia. Dokumen Kurikulum Bahasa Melayu Sekolah Jenis Kebangsaan Tahun 1, KP2027. Terbitan 2026, ISBN 978-967-420-798-4. Standard Kandungan dan Standard Pembelajaran: hlm. 22–24, 30–32, 38–39, 44.",
        "FASIH Bahasa Melayu Sekolah Jenis Kebangsaan Tahun 1. Dewan Bahasa dan Pustaka, cetakan pertama 2026. Imbasan 78 daripada 82 halaman bercetak.",
        "Buku Aktiviti FASIH SJK Tahun 1. 76 halaman bercetak. Cadangan padanan BT/BA mengikuti rekod audit sumber.",
        "CikguLaju: bank draf 66 anchor sumber, 26 SP, 16 subtopik, semakan langsung sumber yang tersedia."):
        p(doc,s,size=11,after=5)
    doc.core_properties.title="RPT Draf Bahasa Melayu SJK FASIH Tahun 1"
    doc.save(target)

def norm(s):return " ".join(s.split())

def verify(path,rows):
    import fitz
    with fitz.open(path) as pdf:
        assert len(pdf)>3
        texts=[]
        for page in pdf:
            assert abs(page.rect.width-841.89)<3 and abs(page.rect.height-595.28)<3
            assert page.get_text().strip()
            assert all(0<=b[0]<b[2]<=page.rect.width and 0<=b[1]<b[3]<=page.rect.height for b in page.get_text("blocks") if str(b[4]).strip())
            texts.append(norm(page.get_text()))
        joined=" ".join(texts)
        assert "RUJUKAN PENGAJARAN" in texts[-1]
        assert "CATATAN PELAKSANAAN DAN CUTI" in texts[-2]
        assert "DRAF SEMAKAN AKADEMIK" in texts[0]
        for r in rows:
            assert norm(r["title"]) in joined, r["record_id"]
            assert norm(r["standard_code"]+" "+SP[r["standard_code"]]) in joined, r["record_id"]
            assert norm(r["success_criteria"]) in joined, r["record_id"]
        print("RPT_DRAFT_VERIFIED",len(rows),"anchors",len(pdf),"pages")

def main():
    cli=argparse.ArgumentParser();cli.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1]);cli.add_argument("--output",type=Path,required=True);cli.add_argument("--pdf",action="store_true");a=cli.parse_args()
    rows=load_records(a.root);out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    word=out/(STEM+".docx");build(rows,word)
    if a.pdf:
        converter=shutil.which("libreoffice") or shutil.which("soffice")
        assert converter
        subprocess.run([converter,"-env:UserInstallation="+(out/"lo-rpt-profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(out),str(word)],check=True,timeout=180)
        verify(out/(STEM+".pdf"),rows)

if __name__=="__main__":main()
