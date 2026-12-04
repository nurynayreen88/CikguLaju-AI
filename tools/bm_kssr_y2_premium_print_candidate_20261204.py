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
86:("Pada akhir PdP, murid dapat menyebut semula empat frasa serta dua ayat dalam dialog berbudi bahasa.","Guru menunjukkan gambar situasi salam dan meminta murid menyebut satu ujaran sopan.","Murid menyebut satu frasa kesantunan dan guru mengukuhkan sebutannya.","Kesantunan, hormat-menghormati","Lakonan berpasangan; komunikasi","Buku teks Jilid 1 m/s 75, kad situasi, senarai semak sebutan."),
88:("Pada akhir PdP, murid dapat melengkapkan enam ruang kosong dan menghasilkan satu karangan pendek berurutan.","Guru menunjukkan gambar teater daripada bahan dan meminta murid meneka peristiwa berdasarkan gambar.","Murid menyatakan satu peristiwa dan nilai kejujuran daripada cerita.","Kejujuran, amanah","Susunan peristiwa; semakan rakan","Buku teks Jilid 1 m/s 77, kad peristiwa, rangka karangan."),
89:("Pada akhir PdP, murid dapat melengkapkan lima kata seru yang sesuai dengan suasana muzium kaca.","Guru menunjukkan gambar muzium kaca dan meminta murid menyatakan perasaan berdasarkan gambar.","Murid menyebut satu kata seru dengan intonasi dan konteks yang sesuai.","Kesantunan, menghargai pengalaman","Lakonan dialog; padanan emosi","Buku teks Jilid 1 m/s 78, kad emosi dan kata seru."),
90:("Pada akhir PdP, murid dapat membezakan empat kata perintah dan empat kata seru dalam dialog lawatan.","Guru menunjukkan gambar lawatan ke muzium dan meminta murid menyebut satu arahan sopan.","Murid memberikan satu contoh kata perintah dan satu kata seru serta membezakan fungsinya.","Disiplin, kesantunan","Pengelasan kata tugas; dialog","Buku teks Jilid 1 m/s 79, kad ujaran dan jadual pengelasan."),
95:("Pada akhir PdP, murid dapat memberikan tiga respons kepada soalan tentang amalan bersikap mulia.","Guru menunjukkan gambar amalan mulia daripada bahan dan mengemukakan satu soalan.","Murid memberikan satu respons sopan dan menyatakan satu amalan mulia.","Hormat-menghormati, patriotisme","Lakonan berkumpulan; soal jawab","Buku teks Jilid 2 m/s 2, kad soalan dan gambar situasi."),
96:("Pada akhir PdP, murid dapat menjelaskan tiga nilai patriotik berdasarkan rangkap pantun.","Guru meminta murid menyatakan satu sebab menghargai bahasa kebangsaan sebelum membaca pantun.","Murid menyebut satu nilai patriotik dan menunjukkan bukti daripada rangkap.","Patriotisme, menghargai bahasa","Jadual nilai dan bukti; semakan rakan","Buku teks Jilid 2 m/s 3, kad rangkap dan jadual nilai."),
97:("Pada akhir PdP, murid dapat melengkapkan lima ayat karangan bukan naratif berasaskan grafik sekolah.","Guru menunjukkan grafik SK Lanai dan meminta murid menyebut satu butiran yang kelihatan.","Murid membaca satu ayat yang menepati fakta grafik sekolah.","Patriotisme, ketelitian","Padanan fakta; semakan rakan","Buku teks Jilid 2 m/s 4–5, grafik sekolah dan rangka ayat."),
99:("Pada akhir PdP, murid dapat mengelaskan lima kata dasar dan membina tiga ayat berdasarkan perbuatan murid.","Guru menunjukkan gambar kegiatan Hasan di sekolah dan meminta murid menyebut satu perbuatan.","Murid menyatakan satu kata dasar dan membaca ayat yang sesuai.","Disiplin, kebersihan","Padanan kata dan gambar; semakan ayat","Buku teks Jilid 2 m/s 6, kad kata dasar dan gambar."),
100:("Pada akhir PdP, murid dapat memberikan tiga respons sopan kepada suruhan berdasarkan slaid ayah Hasan.","Guru memaparkan gambar guru daripada bahan dan meminta murid mendengar satu suruhan mudah.","Murid memberikan satu respons sopan yang menepati suruhan guru.","Hormat-menghormati, kesantunan","Lakonan berpasangan; respons lisan","Buku teks Jilid 2 m/s 7, gambar dan kad suruhan."),
101:("Pada akhir PdP, murid dapat memadankan tiga nilai dengan tindakan watak guru daripada cerita.","Guru menunjukkan gambar kegiatan guru dan meminta murid menyatakan satu tugas guru.","Murid menyatakan satu nilai daripada cerita berserta bukti peristiwa.","Kasih sayang, tanggungjawab","Jadual tindakan dan nilai; semakan bukti","Buku teks Jilid 2 m/s 8, petikan dan jadual nilai."),
102:("Pada akhir PdP, murid dapat membetulkan sekurang-kurangnya enam kesalahan ejaan dan menulis semula satu perenggan.","Guru memaparkan satu contoh ejaan yang perlu disunting daripada bahan.","Murid menyebut satu pembetulan ejaan dan menerangkan sebabnya.","Ketelitian, menghargai keluarga","Penyuntingan berpasangan; semakan kendiri","Buku teks Jilid 2 m/s 9, petikan suntingan dan buku latihan."),
103:("Pada akhir PdP, murid dapat mengenal pasti tiga peranan tentera dan mempersembahkan satu rangkap dengan aksi sesuai.","Guru menunjukkan gambar tiga cabang perkhidmatan daripada bahan dan mengaitkannya dengan seni kata.","Murid menyatakan satu peranan tentera berdasarkan seni kata.","Patriotisme, tanggungjawab","Persembahan berkumpulan; padanan peranan","Buku teks Jilid 2 m/s 10, seni kata dan panduan melodi sah selepas disahkan."),
104:("Pada akhir PdP, murid dapat menggunakan enam kata tunggal dengan betul dalam ayat berkaitan cerita nenek.","Guru menunjukkan gambar daripada kisah nenek Elis dan meminta murid menyebut satu maklumat.","Murid membaca satu ayat yang menggunakan kata tunggal dengan tepat.","Menghargai jasa, ketelitian","Padanan kata; pembinaan ayat","Buku teks Jilid 2 m/s 11, bank kata dan buku latihan."),
105:("Pada akhir PdP, murid dapat melengkapkan enam kata berimbuhan awalan mengikut konteks cerita tok batin.","Guru menunjukkan gambar kegiatan masyarakat daripada bahan dan mengemukakan satu contoh kata berimbuhan.","Murid menyatakan satu kata dasar dan awalan yang sesuai dalam ayat.","Kerjasama, tanggungjawab","Padanan kata dasar dan imbuhan; semakan rakan","Buku teks Jilid 2 m/s 12, kad kata dasar dan awalan."),
106:("Pada akhir PdP, murid dapat menyampaikan semula tiga maklumat pesanan dengan sebutan jelas dan santun.","Guru menunjukkan gambar pondok kawalan daripada bahan dan mengaitkannya dengan situasi menerima pesanan.","Murid menyampaikan semula satu butiran pesanan dengan tepat.","Tanggungjawab, keselamatan","Lakonan penyampaian pesanan; komunikasi","Buku teks Jilid 2 m/s 13, kad butiran pesanan dan senarai semak."),
107:("Pada akhir PdP, murid dapat menyampaikan satu rangkap lagu secara berirama dan menerangkan dua mesej patriotik.","Guru memaparkan seni kata dan meminta murid mengenal satu mesej tentang kemudahan awam.","Murid menyatakan satu mesej patriotik dengan bukti daripada seni kata.","Patriotisme, menghargai kemudahan","Persembahan berirama; penjelasan mesej","Buku teks Jilid 2 m/s 14, seni kata dan panduan irama sah selepas disahkan."),
108:("Pada akhir PdP, murid dapat membetulkan enam kesalahan tanda baca dalam dialog dan membaca semula dengan intonasi sesuai.","Guru menunjukkan contoh ujaran tanpa tanda baca daripada dialog dan meminta murid mengenal jenis ujaran.","Murid membaca satu ayat yang telah dibetulkan dengan intonasi sesuai.","Ketelitian, tanggungjawab","Penyuntingan dialog; semakan rakan","Buku teks Jilid 2 m/s 15, kad tanda baca dan petikan dialog."),
109:("Pada akhir PdP, murid dapat membezakan dua ciri setiap sajak dan mendeklamasikan satu rangkap dengan intonasi betul.","Guru memaparkan bentuk dua sajak dalam bahan dan meminta murid memerhatikan susunan baris.","Murid menyatakan satu perbezaan bentuk sajak dan menunjukkan contoh dalam bahan.","Patriotisme, menghargai bahasa","Jadual perbandingan; deklamasi","Buku teks Jilid 2 m/s 16, dua sajak dan kad ciri."),
110:("Pada akhir PdP, murid dapat melengkapkan lima kata berimbuhan akhiran dalam dialog dan membina dua ayat.","Guru menunjukkan bahan buku skrap tokoh guru dan meminta murid mengenal satu contoh kata berimbuhan.","Murid menyatakan satu kata berimbuhan akhiran dan penggunaannya dalam ayat.","Menghargai jasa, ketelitian","Padanan kata dasar dan akhiran; semakan ayat","Buku teks Jilid 2 m/s 17, kad akhiran dan buku latihan."),
114:("Pada akhir PdP, murid dapat memberi empat respons sopan kepada permintaan mengalihkan tumbuhan.","Guru menunjukkan gambar pokok hiasan dan kereta sorong serta mengemukakan satu permintaan mudah.","Murid memberikan satu respons sopan yang menepati permintaan; guru merumuskan pembelajaran.","Kesantunan, tanggungjawab","Simulasi berpasangan; respons lisan","Buku teks Jilid 2 m/s 22–23, kad gambar tindakan, senarai semak respons."),
115:("Pada akhir PdP, murid dapat membaca cerita dengan sebutan betul dan melakonkan dua watak dengan intonasi.","Guru menunjukkan gambar pokok Sena daripada bahan dan meminta murid menyatakan satu pemerhatian.","Murid menyatakan satu pengajaran cerita dan memperagakan satu ujaran watak dengan intonasi sesuai.","Kelestarian alam, kerjasama","Bacaan berwatak; persembahan","Buku teks Jilid 2 m/s 24, kad watak, senarai semak bacaan."),
117:("Pada akhir PdP, murid dapat melengkapkan dua rangkap pantun dengan pembayang dan maksud sepadan.","Guru menunjukkan gambar flora dan fauna serta meminta murid menyebut kosa kata yang sesuai.","Murid melafazkan satu baris pantun ciptaan dan menyatakan maksudnya.","Kelestarian alam, kreativiti","Penciptaan pantun berpandu; persembahan","Buku teks Jilid 2 m/s 26, rangka pantun, bank kata."),
118:("Pada akhir PdP, murid dapat mengenal enam kata majmuk dan menggunakannya dalam tiga ayat.","Guru menunjukkan gambar air terjun dan memperkenalkan contoh kata majmuk yang berkaitan.","Murid menyebut satu kata majmuk yang sah dan membaca ayat yang menggunakannya.","Kebersihan, tanggungjawab","Padanan kata; semakan rakan","Buku teks Jilid 2 m/s 27, kad pasangan kata, buku latihan."),
119:("Pada akhir PdP, murid dapat mengelaskan enam kata ganda dan membina empat ayat.","Guru menunjukkan gambar hutan lipur serta mengemukakan contoh kata ganda daripada bahan.","Murid menyebut satu kata ganda dan menjelaskan jenisnya berdasarkan contoh.","Kelestarian alam, disiplin","Pengelasan kata; pembinaan ayat","Buku teks Jilid 2 m/s 28, kad kata ganda, jadual pengelasan."),
120:("Pada akhir PdP, murid dapat menjawab tiga soalan mengapa/bagaimana dengan alasan yang relevan.","Guru menunjukkan gambar situasi penjagaan alam dan mengemukakan satu soalan mengapa.","Murid memberikan satu respons beralasan berdasarkan perbualan yang didengar.","Kelestarian alam, tanggungjawab","Soal jawab; tafsiran maklumat lisan","Buku teks Jilid 2 m/s 29, kad soalan bercapah, senarai semak."),
122:("Pada akhir PdP, murid dapat menulis satu perenggan lima ayat mengikut urutan langkah mengasingkan bahan.","Guru menunjukkan gambar bahan kitar semula dan meminta murid mengenal kategori bahan.","Murid membaca satu ayat daripada perenggan dan menyatakan kedudukannya dalam urutan.","Kebersihan, kelestarian alam","Penyusunan urutan; semakan rakan","Buku teks Jilid 2 m/s 31, kad bahan dan urutan, buku latihan."),
123:("Pada akhir PdP, murid dapat melengkapkan empat baris sajak dengan kosa kata alam dan membacanya dengan sebutan jelas.","Guru menunjukkan gambar amalan menjaga alam dan mengumpulkan kosa kata daripada murid.","Murid mempersembahkan satu baris sajak dan menjelaskan mesejnya.","Kelestarian alam, kreativiti","Penciptaan sajak berpandu; persembahan","Buku teks Jilid 2 m/s 32, rangka sajak, kad kosa kata."),
124:("Pada akhir PdP, murid dapat membina empat ayat dengan empat pola asas berdasarkan kegiatan mural.","Guru menunjukkan gambar mural penutup botol serta meminta murid menyebut satu tindakan yang kelihatan.","Murid membaca satu ayat ciptaan dan menyatakan pola ayatnya.","Kreativiti, kerjasama","Padanan subjek-predikat; semakan pola","Buku teks Jilid 2 m/s 33, kad pola ayat, gambar mural."),
125:("Pada akhir PdP, murid dapat menulis lima ayat penyata berdasarkan maklumat projek tanaman kelas.","Guru menunjukkan gambar bilik darjah dengan tanaman dan meminta murid menyatakan satu keadaan yang dilihat.","Murid membaca satu ayat penyata dan guru mengukuhkan penggunaan noktah.","Kebersihan, tanggungjawab","Pembinaan ayat; semakan rakan","Buku teks Jilid 2 m/s 34, gambar tanaman dan bahan kitar semula."),
126:("Pada akhir PdP, murid dapat memberi tiga respons lisan yang menerangkan sebab mengeluarkan barang berlebihan daripada kereta.","Guru menunjukkan gambar barang di dalam kereta dan meminta murid mendengar satu pesanan.","Murid menyatakan maksud pesanan dan satu alasan yang berkaitan.","Kelestarian alam, tanggungjawab","Lakonan; tafsiran pesanan","Buku teks Jilid 2 m/s 35, gambar barang, kad pesanan."),
128:("Pada akhir PdP, murid dapat menulis dua jawapan fakta dan dua jawapan bersebab berdasarkan keluarga Elis.","Guru menunjukkan gambar amalan menjimatkan air atau elektrik dan mengaitkannya dengan petikan.","Murid membaca satu jawapan fakta dan satu jawapan bersebab untuk membezakan kedua-duanya.","Kelestarian alam, berjimat cermat","Semakan rakan; penjelasan sebab","Buku teks Jilid 2 m/s 37, kad soalan dan buku latihan."),
129:("Pada akhir PdP, murid dapat membina empat ayat tanya dengan kata tanya yang sesuai.","Guru menunjukkan gambar peti sejuk dan meminta murid membentuk satu soalan tentang penggunaannya.","Murid membaca satu ayat tanya dan menyatakan maklumat yang hendak diperoleh.","Berjimat cermat, ketelitian","Soal jawab berpasangan; padanan kata tanya","Buku teks Jilid 2 m/s 38, kad kata tanya, gambar situasi."),
}
SKILLS={"1":"Mendengar dan Bertutur","2":"Membaca","3":"Menulis","4":"Seni Bahasa","5":"Tatabahasa"}
def reflection_text(criteria):
    """Retain the actual measurable criterion, with no invented attainment."""
    if not isinstance(criteria,str) or not criteria.strip():
        raise ValueError("Specific success criterion required")
    target=norm(criteria).rstrip(".")
    target=target[0].lower()+target[1:]
    return "____ daripada ____ murid dapat "+target+". ____ murid memerlukan bimbingan lanjut."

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
    run=ft.add_run("DRAF SEMAKAN — BUKAN UNTUK EDARAN"+(" | Komponen BM sahaja; PKJR belum disahkan" if "+ PKJR" in r["title"] else "")+(" | Melodi belum disahkan" if n in (75,103,107) else ""));run.font.size=Pt(8)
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
    _p(footer.cell(1,1),reflection_text(r["criteria"]),first=True)
    b=BytesIO();d.save(b);return b.getvalue()
