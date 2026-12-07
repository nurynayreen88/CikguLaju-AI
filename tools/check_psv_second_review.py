"""CikguLaju editorial Web source cross-check for the 84 held Year 3/6 plans.

Requires the six original KPM scans in a private workspace (not redistributed).
Art activities and the source diagrams were independently read for this review;
this script preserves their pinpoint references and checks lesson-level identity.
"""
import ast
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import fitz

root=Path(sys.argv[1])
books=Path(sys.argv[2])
dst=Path(sys.argv[3])
manifest="audits/psv_web_second_editorial_20261207.json"
audit="rph_standalone/psv/audits/psv_individual_210_review_20261105.csv"
std="rph_standalone/psv/kssr_standard_descriptions.json"

def digest(p):
    return sha256(Path(p).read_bytes()).hexdigest()

def tokens(s):
    return re.sub(r'[^a-z0-9 ]',' ',' '.join(s.casefold().split()))

def getpages(y,p):
    if y==6:
        return "book1.pdf",p+8
    if p<=15:
        return "book0.pdf",p+6
    if p<=64:
        return "book3.pdf",p-14
    return "book4.pdf",p-63

book_ids={"book0.pdf":"1xk9QUhc11oSdTK4HyoL60eihKX0D85kL",
          "book3.pdf":"1_2I5eNaRe-BSxFOIrBiH-uLN4RLAjwJW",
          "book4.pdf":"1c17_cdd15n729Wl5RoueK9HJQY7idI0q",
          "book1.pdf":"1G70EpjkbixctcAt4ZlR-bcMk-NNIW-QM",
          "dskp3.pdf":"1asgoqHa5EPOTzhcDz9k5G4WzdGSAg8tY",
          "book2.pdf":"1-EmxKXK_Fn3tK-wY42ST4TNOIO0CHBHy"}
sources={fn:fitz.open(books/fn) for fn in book_ids}
fingerprints={book_ids[k]:digest(books/k) for k in sources}
wordcheck=next(ast.literal_eval(x.value) for x in ast.parse(
    (root/"tests/test_psv_84_individual_textbook_semantics_20261105.py").read_text()).body
    if isinstance(x,ast.Assign) and any(getattr(n,"id",None)=="REQUIRED" for n in x.targets))
with (root/audit).open(encoding="utf-8-sig",newline="") as f:
    reviewed=list(csv.DictReader(f))

# Verified evidence anchors from the actual printed spreads. The 84 exact lesson
# activities remain distinct; a series may use the same book spread for different phases.
art3=[
    (1,4,"Silang pangkah, kedudukan dan jarak garisan; lokomotif, roda dan asap."),
    (5,8,"Montaj Poster Perayaan; susun imej, latar warna dan tajuk."),
    (9,12,"Capan Selempang Pancar; bendi, batang saderi dan ulangan susunan pancaran."),
    (13,16,"Asemblaj mobail serangga; gantungan, ikatan pada cawan kertas dan imbangan."),
    (17,19,"Kraf warisan dan jalinan rafia; model kadbod hiasan tumpul, bukan alat berfungsi."),
    (20,21,"BT mengandungi persembahan gabungan; galeri Seni Visual sahaja ialah adaptasi berdasarkan DSKP hlm. 35–36."),
    (22,25,"Kolaj belon udara; koyakan dan tampalan bertindih, kontra serta jalinan."),
    (26,29,"Gurisan Kad Untukmu; lapisan media kering dan kesan batang aiskrim tumpul."),
    (30,33,"Terendak Lampu Bercahaya; jalinan renjisan dan percikan, panel rangka tanpa api."),
    (34,37,"Boneka tali; gulungan tisu, simpulan penggerak dan imbangan pergerakan."),
    (38,40,"Anyaman kelarai atas-bawah, variasi motif dan alas mangkuk."),
    (41,42,"BT mengandungi persembahan boneka gabungan; galeri Seni Visual sahaja ialah adaptasi berdasarkan DSKP hlm. 35–36."),
]
art6=[
    (1,1,"Kampungku: jalinan tampak kaktus, garisan silang pangkah, kontra dan pertindihan."),
    (2,2,"Lakaran alat tulis dan kajian pelbagai media kering."),
    (3,3,"Tingkap Damai: tetingkap fokus, garisan perspektif dan kedalaman ruang."),
    (4,4,"Dunia Gemilang: bentuk, kontra dan keseimbangan arca tiga dimensi."),
    (5,5,"Arca stabail melalui tanggam dan susunan tapak."),
    (6,6,"Kotak Kejutan: hamparan, lipatan dan cantuman kad."),
    (7,7,"Realiti Alam: penegasan warna, kepelbagaian dan ruang."),
    (8,8,"Lihat dan Sentuh: jalinan capan, susunan kolaj dan montaj."),
    (9,9,"Kaktus Khatulistiwa: komposisi teknik gabungan dan hiasan."),
    (10,13,"Kotak lebah dan madu: lakaran idea, susun corak, bina kotak, folio dan apresiasi."),
    (14,17,"Si Cilik Koi: lakaran tapak/ikan, bina dan cat arca, putaran dan folio. Paksi karton tumpul ialah adaptasi selamat."),
    (18,18,"Susunan Kreatif: rupa, jalinan dan pola sisik ikan pada kulit buku nota."),
    (19,19,"Gerak Beritma: saiz dan rupa berulang, laluan beralun dan susunan berpancar."),
    (20,20,"Dompet Lemon Kesayanganku: susunan motif, resis, kad busa dan velkro."),
    (21,23,"Celupan Kreatif: corak tidak terancang, ikatan, perbandingan sampel dan sarung botol."),
    (24,26,"Projek Penggal Satu: jawatankuasa, kapsyen dan pameran serta pengemasan. Penempatan jadual ialah adaptasi."),
    (27,27,"Seni Kraf Warisan: rupa motif, imbangan dan fungsi loket serta pending."),
    (28,28,"Cucuk Sanggul Sang Puteri: jalinan kelopak, susunan motif dan cekak."),
    (29,29,"Tanjak Seri Kencana: origami, lipatan dan jalur pengikat."),
    (30,34,"Wau Bulan Sirih Pinang: motif daun sirih, kajian warna, bahan felt, rambu, gambar akhir dan apresiasi."),
    (35,39,"Beg Batik Rekaanku: sumber motif bunga raya, susunan, resis, cantuman, velkro, folio dan ulasan."),
    (40,42,"Panduan projek ms 46–49; ms 88–89 buku foto seni sahaja. Penempatan jadual ialah adaptasi."),
]
known_dskp={3:[31,32,33,34,35,36,37,39,40,41,42,43,45,47,48],
            6:[31,34,37,39,41,43,44]}
sp_pages={}
for y,fn in ((3,"dskp3.pdf"),(6,"book2.pdf")):
    sp_pages[y]={}
    for p in known_dskp[y]:
        for code in re.findall(r"\b[1-5]\.\d\.\d+\b",sources[fn][p-1].get_text()):
            sp_pages[y][code]=p
records={}
for row in reviewed:
    y,n=int(row["Tahun"]),int(row["PdP"])
    if y not in (3,6):
        continue
    assert row["Kelulusan_terbit"]=="BELUM_READY" and n in wordcheck[y]
    path=root/row["Fail_RPH"]
    raw=path.read_text()
    assert f"\n**SK:** {row['SK']}" in raw and f"\n**SP:** {row['SP']}" in raw
    assert all(needle in raw.casefold() for needle in wordcheck[y][n]),(y,n)
    ref=row["Rujukan_BT_dalam_RPT"]
    page_nums=re.findall(r"\d+",ref.split("(")[0])
    assert len(page_nums)==2,(y,n,ref)
    p0,p1=map(int,page_nums)
    refs=[]
    for p in range(p0,p1+1):
        fn,seq=getpages(y,p)
        source=sources[fn][seq-1]
        txt=source.get_text().strip()
        assert re.search(rf"(?<!\d){p}(?!\d)",txt) and len(txt)>100,(y,n,p)
        refs.append({"file_id":book_ids[fn],"pdf_page":seq,"printed_page":p})
    dskp={code:sp_pages[y][code] for code in row["SP"].split("; ")}
    note=next(c for lo,hi,c in (art3 if y==3 else art6) if lo<=n<=hi)
    records[f"{y}/{n:03d}"]={
        "sha256":digest(path), "book_pages":refs, "dskp_sp_pdf_pages":dskp,
        "focus":row["Fokus_atau_aktiviti"], "notes":note,
        "review":"WEB_EDITORIAL_VISUAL_AND_DSKP",
    }
assert len(records)==84
p=dst/manifest
p.write_text(json.dumps({"audited_input_sha256":digest(root/audit),
     "standards_sha256":digest(root/std),"source_pdf_sha256":fingerprints,
     "rpt_sha256":{str(y):digest(root/f"rpt_2027/psv/RPT_PSV_Tahun_{y}_2027_DRAF.csv") for y in (3,6)},
     "records":records},ensure_ascii=False,indent=2)+"\n")
print("84 source mappings, each with actual printed-book / DSKP page evidence.")
