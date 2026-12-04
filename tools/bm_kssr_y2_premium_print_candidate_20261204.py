"""Internal print QA for BM KSSR Year 2. No runtime route or publishing."""
from pathlib import Path
from hashlib import sha1
from functools import lru_cache
from io import BytesIO
import json
import re
from bs4 import BeautifulSoup
from docx import Document
from docx.shared import Cm, Pt
from web.kp2027_bm_premium_candidate_20261204 import _table, _xml, _p, _gap, _body_row, COLOR

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "audits/bm_kssr_y2_premium_manifest_20261204.json"
RPT = "rpt_2027/bahasa_melayu/RPT_BM_Tahun_2_2027_Format_2026_DRAF.html"
def pinned(path, expected):
    raw=(ROOT/path).read_bytes()
    actual=sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if actual!=expected:raise ValueError("Source blob mismatch: "+path)
    return raw
def norm(s):return " ".join(s.split())
@lru_cache(maxsize=1)
def sources():
    manifest=json.loads(pinned(MANIFEST,"f94ed4ec7607088f67d61df8ed6790b5c1855107"))
    if manifest["status"]!="DRAFT_NOT_FOR_PUBLICATION":raise ValueError("Draft only")
    rows={}
    for batch in manifest["source_batches"]:
        data=json.loads(pinned(batch["path"],batch["blob"]))
        if data["status"]!="DRAFT_NOT_FOR_PUBLICATION" or len(data["records"])!=batch["count"]:raise ValueError("Batch mismatch")
        for r in data["records"]:
            n=r["pdp"]
            if n in rows or len(r["activities"])!=3 or any(len(a["steps"])!=3 for a in r["activities"]):raise ValueError("Invalid activity coverage")
            rows[n]=dict(r,theme=r.get("theme",data.get("theme")),unit=r.get("unit",data.get("unit")))
    if sorted(rows)!=list(range(48,165)):raise ValueError("Coverage mismatch")
    for item in manifest["records"]:
        r=rows[item["pdp"]]
        if any(r.get(k)!=item.get(k) for k in ("title","sp","source_blob")) or item["release_status"]!="HOLD":raise ValueError("Identity or release mismatch")
    return rows
@lru_cache(maxsize=1)
def rpt_rows():
    soup=BeautifulSoup(pinned(RPT,"3615041db52985fad6e388b08774598321ec836c"),"html.parser")
    result={}
    for tr in soup.find_all("tr"):
        number=tr.select_one(".pd")
        if not number:continue
        m=re.fullmatch(r"PdP\s+(\d+)",number.get_text(strip=True))
        if not m:continue
        n=int(m[1]);td=tr.find_all("td",recursive=False)
        theme=tr.select_one("td.theme")
        if theme is None or len(td)<4 or n in result:raise ValueError("Invalid RPT row")
        title=tr.select_one(".ref-title")
        for tag in title.select(".pd,.code"):tag.decompose()
        result[n]={"title":norm(title.get_text(" ",strip=True)).lstrip("· ").strip(),
                   "theme_unit":norm(theme.get_text(" ",strip=True)),
                   "sk":norm(td[-3].get_text(" ",strip=True)),
                   "sp":norm(td[-2].get_text(" ",strip=True)),
                   "refs":norm(tr.select_one(".refs").get_text(" ",strip=True)) if tr.select_one(".refs") else ""}
    if sorted(result)!=list(range(1,165)):raise ValueError("RPT coverage")
    return result
# Original objectives from source markdown 048–052. Other metadata below is
# editorial draft content, not a claim of verified official SK/SP wording.
DETAIL={
48:("Pada akhir PdP, murid dapat memberikan tiga respons sesuai terhadap permintaan ibu.","Guru menunjukkan gambar bilik dan meminta murid menyebut satu tugas mengemas.","Murid menyebut satu respons sopan terhadap permintaan ibu; guru merumuskan pembelajaran.","Kesantunan, tanggungjawab","Komunikasi; lakonan berpasangan","Buku teks Jilid 1 m/s 44, kad gambar tindakan, senarai semak PBD."),
49:("Pada akhir PdP, murid dapat menulis tiga isi tersirat disokong fakta daripada petikan.","Guru menunjukkan gambar keluarga mengemas rumah dan meminta murid menyebut tindakan yang dilihat.","Murid menyatakan satu isi tersirat dan buktinya; guru merumuskan pembelajaran.","Kerjasama, kebersihan","Kolaborasi; pemikiran kritis melalui bukti teks","Buku teks Jilid 1 m/s 45, jadual tindakan dan nilai, buku latihan."),
50:("Pada akhir PdP, murid dapat menjawab empat soalan termasuk dua soalan yang memerlukan alasan.","Guru menunjukkan gambar buah jambu dan bertanya tentang persediaan sebelum makan.","Murid menyatakan satu amalan kebersihan dan sebabnya; guru merumuskan pembelajaran.","Kebersihan, tanggungjawab","Semakan rakan; penjelasan sebab","Buku teks Jilid 1 m/s 46, kad soalan, buku latihan."),
51:("Pada akhir PdP, murid dapat melafazkan dua rangkap dan mengenal pasti rima serta jeda.","Guru menunjukkan gambar amalan kebersihan diri dan mengaitkannya dengan pantun.","Murid menyatakan satu ciri pantun dan satu amalan kebersihan; guru merumuskan pembelajaran.","Kebersihan, disiplin","Persembahan berpasangan; pengecaman ciri pantun","Buku teks Jilid 1 m/s 47, kad rima dan jeda, senarai semak lafaz."),
52:("Pada akhir PdP, murid dapat melengkapkan empat kata adjektif bentuk dan dua ayat berdasarkan teks.","Guru menunjukkan gambar objek dapur dan meminta murid menyebut bentuk yang dilihat.","Murid menyatakan satu kata adjektif bentuk dan contoh objek; guru merumuskan pembelajaran.","Kebersihan, ketelitian","Padanan gambar; komunikasi berpasangan","Buku teks Jilid 1 m/s 48, kad kata adjektif bentuk, buku latihan."),
53:("Pada akhir PdP, murid dapat memberi tiga respons beralasan kepada soalan bercapah tentang penjagaan mata.","Guru menunjukkan gambar situasi menonton televisyen dan meminta murid menyatakan satu pemerhatian.","Murid menyatakan satu panduan penjagaan mata daripada dialog dan menerangkan sebabnya.","Kesihatan, tanggungjawab","Komunikasi berpasangan; tafsiran soalan bercapah","Buku teks Jilid 1 m/s 49, kad situasi, senarai semak respons lisan."),
54:("Pada akhir PdP, murid dapat mengenal pasti dua idea utama daripada dua bahan grafik pemakanan.","Guru menunjukkan dua grafik pemakanan dan meminta murid meneliti tajuk setiap grafik.","Murid menyatakan satu idea utama daripada grafik pilihan dan menunjukkan bukti dalam bahan.","Kesihatan, ketelitian","Kolaborasi; rumusan maklumat grafik","Buku teks Jilid 1 m/s 50, dua grafik pemakanan, buku latihan."),
55:("Pada akhir PdP, murid dapat menjawab empat soalan tentang amalan meminum air dengan alasan berdasarkan petikan.","Guru menunjukkan gambar air minuman dan menghubungkan pemerhatian murid dengan tajuk petikan.","Murid membaca satu jawapan beralasan daripada tugasan; guru mengukuhkan cara menjawab soalan.","Kesihatan, tanggungjawab","Semakan rakan; penjelasan sebab","Buku teks Jilid 1 m/s 51, kad soalan, buku latihan."),
56:("Pada akhir PdP, murid dapat mengenal pasti format pantun empat kerat dan melafazkan dua rangkap.","Guru menunjukkan gambar amalan menjaga kesihatan dan mengaitkan pemerhatian dengan pantun.","Murid menyatakan satu ciri pantun empat kerat serta satu pengajaran daripada rangkap.","Kesihatan, disiplin","Persembahan berpasangan; pengecaman struktur pantun","Buku teks Jilid 1 m/s 52, kad pembayang dan maksud, senarai semak persembahan."),
57:("Pada akhir PdP, murid dapat memilih lima kata adjektif waktu daripada petikan dan membina dua ayat.","Guru menunjukkan gambar program senamrobik dan meminta murid menerangkan waktu kegiatan.","Murid menyebut satu contoh kata adjektif waktu dan menerangkan penggunaannya dalam ayat.","Disiplin, ketelitian","Pengelasan fungsi kata; semakan rakan","Buku teks Jilid 1 m/s 53, kad contoh ayat, buku latihan."),
61:("Pada akhir PdP, murid dapat melengkapkan empat kata hubung dan membina dua ayat majmuk berkaitan pergigian.","Guru menunjukkan gambar klinik pergigian dan meminta murid menyebut dua tindakan yang berkaitan.","Murid membaca satu ayat majmuk dan menjelaskan fungsi kata hubung yang digunakan.","Kesihatan, tanggungjawab","Padanan idea; komunikasi berpasangan","Buku teks Jilid 1 m/s 54, kad klausa dan kata hubung, buku latihan."),
62:("Pada akhir PdP, murid dapat memberi dua tafsiran dan respons sesuai kepada pesanan rakan.","Guru menunjukkan gambar murid berjalan ke sekolah dan meminta murid menyatakan satu pesanan berkaitan situasi.","Murid menyebut semula satu maksud pesanan dengan tindakan susulan yang sesuai.","Kesantunan, kerjasama","Lakonan berpasangan; tafsiran pesanan","Buku teks Jilid 1 m/s 55, kad situasi dan pesanan, senarai semak lisan."),
63:("Pada akhir PdP, murid dapat mencatat tiga idea sampingan bagi idea utama faedah menaiki tangga.","Guru memaparkan gambar tangga dan meminta murid menyatakan satu pemerhatian sebelum membaca.","Murid menyatakan satu idea sampingan serta kaitannya dengan idea utama petikan.","Kesihatan, keselamatan","Peta pemikiran; pemilihan bukti bacaan","Buku teks Jilid 1 m/s 56, jadual idea utama dan sampingan, buku latihan."),
64:("Pada akhir PdP, murid dapat melengkapkan peta alir tiga fasa mencuci basikal dengan enam langkah tepat.","Guru menunjukkan gambar basikal dan meminta murid menyatakan satu kegiatan penjagaan basikal.","Murid menerangkan satu langkah bagi setiap fasa; guru merumuskan kepentingan urutan.","Kebersihan, tanggungjawab","Peta alir; penyusunan urutan","Buku teks Jilid 1 m/s 57, kad tindakan dan peta alir, buku latihan."),
65:("Pada akhir PdP, murid dapat mengisi empat kata sendi nama dalam situasi mengemas bilik serta membina dua ayat.","Guru menunjukkan gambar meja belajar dan meminta murid menyatakan kedudukan satu objek.","Murid membaca satu ayat yang mengandungi kata sendi nama dan menerangkan fungsinya.","Kebersihan, ketelitian","Padanan lokasi dan arah; semakan ayat","Buku teks Jilid 1 m/s 58, kad kata sendi nama dan gambar, buku latihan."),
67:("Pada akhir PdP, murid dapat mengisi lima kata arah yang sesuai dengan kedudukan objek pada gambar.","Guru menunjukkan gambar almari baju dan meminta murid menyebut kedudukan satu objek.","Murid menyatakan satu kata arah dan menunjukkan kedudukan objek yang sepadan.","Kebersihan, ketelitian","Padanan kedudukan; komunikasi berpasangan","Buku teks Jilid 1 m/s 59, gambar almari dan kad kata arah, buku latihan."),
69:("Pada akhir PdP, murid dapat mengecam tiga kata sendi nama dan tiga kata arah serta mengikuti arahan dengan selamat.","Guru menunjukkan kad arahan mudah dan meminta murid membezakan arah dengan lokasi.","Murid menyebut satu kata sendi nama dan satu kata arah yang digunakan semasa simulasi.","Keselamatan, disiplin","Simulasi arahan; pengelasan kata","Buku teks Jilid 1 m/s 60, kad arahan, penanda ruang dan jadual pengelasan."),
72:("Pada akhir PdP, murid dapat menerangkan tiga fakta tentang Tarian Dabus dengan bahasa santun.","Guru menunjukkan gambar persembahan Tarian Dabus daripada bahan dan meminta murid menyebut satu pemerhatian.","Murid menyampaikan semula satu fakta tarian dengan bahasa santun.","Menghargai warisan, kesantunan","Peta maklumat; pembentangan ringkas","Buku teks Jilid 1 m/s 64, gambar sumber dan peta tiga fakta."),
73:("Pada akhir PdP, murid dapat menulis satu rumusan idea keseluruhan daripada dua idea sampingan.","Guru menunjukkan gambar hidangan nasi ambeng dan meminta murid menerangkan cara hidangan berdasarkan gambar.","Murid membaca satu rumusan dan menunjukkan isi sampingan yang menyokongnya.","Menghargai budaya, kebersamaan","Rumusan bacaan; semakan bukti berpasangan","Buku teks Jilid 1 m/s 65, kad isi dan peta maklumat, buku latihan."),
74:("Pada akhir PdP, murid dapat menulis lima perkataan serta tiga frasa secara imlak daripada proses amplang.","Guru menunjukkan gambar amplang dan membimbing murid menyebut kosa kata proses daripada petikan.","Murid menyebut satu perkataan atau frasa yang telah dibetulkan ejaannya; guru mengukuhkan imlak.","Ketelitian, menghargai warisan","Semakan kendiri; imlak berpandu","Buku teks Jilid 1 m/s 66, petikan proses, kad kosa kata dan buku latihan."),
75:("Pada akhir PdP, murid dapat menerangkan dua mesej lirik serta menyampaikan satu rangkap dengan aksi sesuai.","Guru menunjukkan gambar budaya Sabah daripada bahan dan mengaitkannya dengan mesej seni kata.","Murid menyatakan satu mesej lirik dan menjelaskan kaitannya dengan aksi persembahan.","Perpaduan, menghargai warisan","Persembahan berkumpulan; tafsiran mesej lirik","Buku teks Jilid 1 m/s 67, seni kata dan panduan melodi sah selepas disahkan."),
76:("Pada akhir PdP, murid dapat melengkapkan tiga kata tanya dan membina dua soalan mengenai Baju Kurung Kedah.","Guru menunjukkan gambar Baju Kurung Kedah dan meminta murid mengemukakan satu soalan mudah.","Murid membaca satu soalan yang dibina dan menyatakan maklumat yang ingin diperoleh.","Kesantunan, menghargai warisan","Padanan maklumat dan kata tanya; soal jawab","Buku teks Jilid 1 m/s 68, gambar pakaian, kad kata tanya dan buku latihan."),
81:("Pada akhir pembelajaran murid dapat membezakan tiga maklumat tersurat dan dua maklumat tersirat mengenai Rumah Kutai.","Guru menunjukkan gambar Rumah Kutai dan meminta murid menyatakan satu ciri binaan yang kelihatan.","Murid menyatakan satu fakta dan satu inferens serta menjelaskan perbezaannya.","Menghargai warisan, ketelitian","Peta fakta dan inferens; penerangan lisan","Buku teks Jilid 1 m/s 69, gambar Rumah Kutai dan jadual fakta-inferens."),
82:("Pada akhir pembelajaran murid dapat menyatakan tiga nilai daripada seni kata yang dibaca.","Guru memaparkan seni kata dan meminta murid mengenal satu kegiatan yang dinyatakan.","Murid menyatakan satu nilai daripada seni kata serta satu contoh amalan berkaitan.","Kerajinan, menghargai masa","Padanan nilai dan bukti; semakan rakan","Buku teks Jilid 1 m/s 70, seni kata bercetak, jadual nilai dan bukti."),
83:("Pada akhir pembelajaran murid dapat menulis sekurang-kurangnya satu perenggan imlak dengan ejaan nama khas dan tanda baca betul.","Guru menunjukkan gambar tokoh seni daripada bahan dan membimbing sebutan nama khas.","Murid menyatakan satu pembetulan ejaan atau tanda baca daripada hasil imlak.","Ketelitian, menghargai sumbangan tokoh","Imlak berpandu; semakan kendiri","Buku teks Jilid 1 m/s 71, petikan tokoh seni, kad nama khas dan buku latihan."),
84:("Pada akhir pembelajaran murid dapat memilih lima kata perintah dan melengkapkan dialog sopan.","Guru menunjukkan gambar ketupat palas dan meminta murid mengenal satu ujaran arahan yang sopan.","Murid menyebut satu kata perintah serta fungsi dalam dialog; guru merumuskan pembelajaran.","Kesantunan, menghargai tradisi","Lakonan dialog; padanan fungsi kata","Buku teks Jilid 1 m/s 72–73, kad ujaran dan dialog, buku latihan."),
85:("Pada akhir pembelajaran murid dapat melengkapkan lima kata kerja aktif transitif berobjek dalam proses membuat bidai.","Guru menunjukkan gambar bidai dan meminta murid menyebut satu tindakan dalam proses berdasarkan bahan.","Murid menyebut satu kata kerja aktif transitif bersama objeknya dalam ayat.","Ketelitian, menghargai kraf tradisional","Padanan tindakan dan objek; semakan ayat","Buku teks Jilid 1 m/s 74, kad kata kerja dan objek, buku latihan."),
}
SKILLS={"1":"Mendengar dan Bertutur","2":"Membaca","3":"Menulis","4":"Seni Bahasa","5":"Tatabahasa"}
def draft_word(n):
    if n not in DETAIL:raise ValueError("Only reviewed draft metadata may be rendered")
    r=sources()[n]; ref=rpt_rows()[n]
    if norm(r["title"])!=ref["title"] or not ref["sp"].startswith(r["sp"]+" "):raise ValueError("RPT mismatch")
    if r["unit"].replace("Unit ","U",1) not in ref["theme_unit"]:raise ValueError("Unit mismatch")
    obj,induction,closure,emk,pak,bbm=DETAIL[n]
    d=Document();sec=d.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.25)
    sec.top_margin=Cm(1.2);sec.bottom_margin=Cm(1.15)
    sec.footer_distance=Cm(.45)
    ft=sec.footer.paragraphs[0];ft.alignment=1
    run=ft.add_run("DRAF SEMAKAN — BUKAN UNTUK EDARAN"+(" | Komponen BM sahaja; PKJR belum disahkan" if "+ PKJR" in r["title"] else "")+(" | Melodi belum disahkan" if n==75 else ""));run.font.size=Pt(8)
    normal=d.styles["Normal"];normal.font.name="Arial";normal.font.size=Pt(9)
    normal.paragraph_format.space_after=Pt(0)
    title=d.add_paragraph();title.alignment=1;title.paragraph_format.space_after=Pt(8)
    run=title.add_run("RANCANGAN PENGAJARAN HARIAN");run.bold=True;run.font.size=Pt(14)
    head=_table(d,1,(11.6,6.9));left,right=head.rows[0].cells
    _xml(right._tc.get_or_add_tcPr(),"shd",{"fill":COLOR})
    for i,(label,value) in enumerate((("Subjek","Bahasa Melayu SK"),("Tahun","2"),("Tema",r["theme"]),("Unit",r["unit"]),("Tajuk",r["title"]),("Kemahiran",SKILLS[r["sp"][0]]))):
        p=_p(left,label,bold=True,size=11,before=0,after=1,line=1,first=i==0)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(75.1))
        run=p.add_run("\t: "+value);run.bold=False;run.font.size=Pt(11)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    for label in ("Kelas:","Tarikh:","Masa:","Bil. Murid:"):_p(right,label,before=0,after=1)
    _gap(d)
    values=[("Standard Kandungan",ref["sk"]),("Standard Pembelajaran",ref["sp"]),("Objektif Pembelajaran",obj),("Kriteria Kejayaan",r["criteria"]),("EMK / Nilai",emk),("PAK21 / KBAT",pak),("BBM",bbm),("Pentaksiran / PBD",r["criteria"])]
    t=_table(d,len(values),(4.65,13.85))
    for row,(label,value) in zip(t.rows,values):_body_row(row,label,value)
    _gap(d);act=_table(d,3,(4.65,13.85))
    for row,label in zip(act.rows,("Set Induksi","Aktiviti Utama","Penutup")):_p(row.cells[0],label,bold=True,first=True)
    _p(act.cell(0,1),"1.\t"+induction,before=0,after=1,indent=True,first=True)
    _p(act.cell(2,1),"1.\t"+closure,before=0,after=1,indent=True,first=True)
    for i,a in enumerate(r["activities"],1):
        _p(act.cell(1,1),f"Aktiviti {i} – "+a["title"],bold=True,before=4 if i>1 else 0,after=1,first=i==1)
        for j,step in enumerate(a["steps"],1):_p(act.cell(1,1),f"{j}.\t{step}",before=0,after=1,indent=True)
    _gap(d);footer=_table(d,2,(4.65,13.85))
    for i,label in enumerate(("Pemulihan / Pengayaan","Refleksi")):_p(footer.cell(i,0),label,bold=True,first=True)
    for i,(label,key) in enumerate((("Pemulihan: ","remedial"),("Pengayaan: ","extension"))):
        p=_p(footer.cell(0,1),label,bold=True,before=0,after=1,first=i==0);p.add_run(r[key])
    _p(footer.cell(1,1),"____ / ____ murid mencapai kriteria kejayaan. Tindakan susulan: ____________________",first=True)
    b=BytesIO();d.save(b);return b.getvalue()
