"""Internal print QA for BM KSSR Year 2. No runtime route or publishing."""
from pathlib import Path
from hashlib import sha1
from functools import lru_cache
from io import BytesIO
import json
import re
from html import unescape
from docx import Document
from docx.shared import Cm, Pt
from web.kp2027_pilot_teacher_fields import parse_teacher_fields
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
    # This is a strictly SHA-pinned generated HTML file, not arbitrary HTML.
    # Parse the exact known row grammar with the standard library, fail closed.
    html=pinned(RPT,"3615041db52985fad6e388b08774598321ec836c").decode("utf-8")
    def cleaned(value):
        return norm(unescape(re.sub(r"<[^>]*>"," ",value)))
    result={}
    for tr in re.findall(r"<tr\b[^>]*>[\s\S]*?</tr>",html):
        number=re.search(r'<span class="pd">PdP\s+(\d+)</span>',tr)
        if not number:continue
        n=int(number[1])
        td=re.findall(r"<td\b([^>]*)>([\s\S]*?)</td>",tr)
        theme=[value for attrs,value in td if 'class="theme"' in attrs]
        title=re.search(r'<div class="ref-title">([\s\S]*?)</div>',tr)
        refs=re.search(r'<span class="refs">([\s\S]*?)</span>',tr)
        if len(theme)!=1 or len(td)<4 or n in result or title is None:raise ValueError("Invalid RPT row")
        title_text=re.sub(r'<span class="(?:pd|code)">[\s\S]*?</span>',"",title[1])
        result[n]={"title":cleaned(title_text).lstrip("· ").strip(),
                   "theme_unit":cleaned(theme[0]),
                   "sk":cleaned(td[-3][1]),
                   "sp":cleaned(td[-2][1]),
                   "refs":cleaned(refs[1]) if refs else ""}
    if sorted(result)!=list(range(1,165)):raise ValueError("RPT coverage")
    return result

# Original objectives from source markdown 048–052. Other metadata below is
# editorial draft content, not a claim of verified official SK/SP wording.
DETAIL={
48:("Pada akhir PdP, murid dapat memberikan tiga respons sesuai terhadap permintaan ibu.","Guru menunjukkan gambar bilik dan meminta murid menyebut satu tugas mengemas.","Murid menyebut satu respons sopan terhadap permintaan ibu; guru merumuskan pembelajaran.","Kesantunan, tanggungjawab","Komunikasi; lakonan berpasangan","Buku teks Jilid 1 m/s 44, kad gambar tindakan, senarai semak PBD."),
49:("Pada akhir PdP, murid dapat menulis tiga isi tersirat disokong fakta daripada petikan.","Guru menunjukkan gambar keluarga mengemas rumah dan meminta murid menyebut tindakan yang dilihat.","Murid menyatakan satu isi tersirat dan buktinya; guru merumuskan pembelajaran.","Kerjasama, kebersihan","Kolaborasi; pemikiran kritis melalui bukti teks","Buku teks Jilid 1 m/s 45, jadual tindakan dan nilai, buku latihan."),
50:("Pada akhir PdP, murid dapat menjawab empat soalan termasuk dua soalan yang memerlukan alasan.","Guru menunjukkan gambar buah jambu dan bertanya tentang persediaan sebelum makan.","Murid menyatakan satu amalan kebersihan dan sebabnya; guru merumuskan pembelajaran.","Kebersihan, tanggungjawab","Semakan rakan; penjelasan sebab","Buku teks Jilid 1 m/s 46, kad soalan, buku latihan."),
51:("Pada akhir PdP, murid dapat melafazkan dua rangkap pantun serta mengenal pasti rima akhir dan tempat jeda pada kedua-dua rangkap.","Guru menunjukkan gambar amalan kebersihan diri dan mengaitkannya dengan pantun.","Murid menyatakan satu ciri pantun dan satu amalan kebersihan; guru merumuskan pembelajaran.","Kebersihan, disiplin","Persembahan berpasangan; pengecaman ciri pantun","Buku teks Jilid 1 m/s 47, kad rima dan jeda, senarai semak lafaz."),
52:("Pada akhir PdP, murid dapat memadankan empat kata adjektif bentuk dengan gambar tambahan guru dan membina serta menyebut dua ayat lengkap.","Guru menunjukkan gambar objek dapur dan meminta murid menyebut bentuk yang kelihatan.","Murid menyebut satu ayat tentang bentuk objek dapur; guru merumuskan penggunaan kata adjektif bentuk.","Kerajinan, ketelitian","Padanan gambar; bercerita berpasangan","Buku teks Jilid 1 m/s 48, empat kad gambar tambahan guru dan buku latihan."),
53:("Pada akhir PdP, murid dapat memberi tiga respons beralasan kepada soalan bercapah tentang penjagaan mata.","Guru menunjukkan gambar situasi menonton televisyen dan meminta murid menyatakan satu pemerhatian.","Murid menyatakan satu panduan penjagaan mata daripada dialog dan menerangkan sebabnya.","Kesihatan, tanggungjawab","Komunikasi berpasangan; tafsiran soalan bercapah","Buku teks Jilid 1 m/s 49, kad situasi, senarai semak respons lisan."),
54:("Pada akhir PdP, murid dapat mengenal pasti dua idea utama daripada dua bahan grafik pemakanan.","Guru menunjukkan dua grafik pemakanan dan meminta murid meneliti tajuk setiap grafik.","Murid menyatakan satu idea utama daripada grafik pilihan dan menunjukkan bukti dalam bahan.","Kesihatan, ketelitian","Kolaborasi; rumusan maklumat grafik","Buku teks Jilid 1 m/s 50, dua grafik pemakanan, buku latihan."),
55:("Pada akhir PdP, murid dapat menjawab empat soalan tentang amalan meminum air dengan alasan berdasarkan petikan.","Guru menunjukkan gambar air minuman dan menghubungkan pemerhatian murid dengan tajuk petikan.","Murid membaca satu jawapan beralasan daripada tugasan; guru mengukuhkan cara menjawab soalan.","Kesihatan, tanggungjawab","Semakan rakan; penjelasan sebab","Buku teks Jilid 1 m/s 51, kad soalan, buku latihan."),
56:("Pada akhir PdP, murid dapat mengenal pasti format pantun empat kerat dan melafazkan dua rangkap.","Guru menunjukkan gambar amalan menjaga kesihatan dan mengaitkan pemerhatian dengan pantun.","Murid menyatakan satu ciri pantun empat kerat serta satu pengajaran daripada rangkap.","Kesihatan, disiplin","Persembahan berpasangan; pengecaman struktur pantun","Buku teks Jilid 1 m/s 52, kad pembayang dan maksud, senarai semak persembahan."),
57:("Pada akhir PdP, murid dapat mengenal pasti tiga kata adjektif waktu dalam petikan dan membina dua ayat dengan tepat.","Guru menunjukkan gambar program senamrobik dan meminta murid menerangkan waktu kegiatan.","Murid menyebut satu contoh kata adjektif waktu dan menerangkan penggunaannya dalam ayat.","Disiplin, ketelitian","Pengelasan fungsi kata; semakan rakan","Buku teks Jilid 1 m/s 53, kad contoh ayat, buku latihan."),
61:("Pada akhir PdP, murid dapat melengkapkan empat kata hubung dan membina dua ayat majmuk berkaitan pergigian.","Guru menunjukkan gambar klinik pergigian dan meminta murid menyebut dua tindakan yang berkaitan.","Murid membaca satu ayat majmuk dan menjelaskan fungsi kata hubung yang digunakan.","Kesihatan, tanggungjawab","Padanan idea; komunikasi berpasangan","Buku teks Jilid 1 m/s 54, kad klausa dan kata hubung, buku latihan."),
62:("Pada akhir PdP, murid dapat memberi dua tafsiran dan respons sesuai kepada pesanan rakan.","Guru menunjukkan gambar murid berjalan ke sekolah dan meminta murid menyatakan satu pesanan berkaitan situasi.","Murid menyebut semula satu maksud pesanan dengan tindakan susulan yang sesuai.","Kesantunan, kerjasama","Lakonan berpasangan; tafsiran pesanan","Buku teks Jilid 1 m/s 55, kad situasi dan pesanan, senarai semak lisan."),
63:("Pada akhir PdP, murid dapat mencatat tiga idea sampingan bagi idea utama faedah menaiki tangga.","Guru memaparkan gambar tangga dan meminta murid menyatakan satu pemerhatian sebelum membaca.","Murid menyatakan satu idea sampingan serta kaitannya dengan idea utama petikan.","Kesihatan, keselamatan","Peta pemikiran; pemilihan bukti bacaan","Buku teks Jilid 1 m/s 56, jadual idea utama dan sampingan, buku latihan."),
64:("Pada akhir PdP, murid dapat melengkapkan peta alir tiga fasa mencuci basikal dengan enam langkah tepat.","Guru menunjukkan gambar basikal dan meminta murid menyatakan satu kegiatan penjagaan basikal.","Murid menerangkan satu langkah bagi setiap fasa; guru merumuskan kepentingan urutan.","Kebersihan, tanggungjawab","Peta alir; penyusunan urutan","Buku teks Jilid 1 m/s 57, kad tindakan dan peta alir, buku latihan."),
65:("Pada akhir PdP, murid dapat mengisi empat kata sendi nama dalam situasi mengemas bilik serta membina dua ayat.","Guru menunjukkan gambar meja belajar dan meminta murid menyatakan kedudukan satu objek.","Murid membaca satu ayat yang mengandungi kata sendi nama dan menerangkan fungsinya.","Kebersihan, ketelitian","Padanan lokasi dan arah; semakan ayat","Buku teks Jilid 1 m/s 58, kad kata sendi nama dan gambar, buku latihan."),
67:("Pada akhir PdP, murid dapat melengkapkan tiga kata arah dalam petikan dan dua dalam latihan tambahan guru dengan tepat.","Guru menunjukkan gambar almari baju dan meminta murid menyebut kedudukan satu objek.","Murid menyatakan satu kata arah dan menunjukkan kedudukan objek yang sepadan.","Kebersihan, ketelitian","Padanan kedudukan; komunikasi berpasangan","Buku teks Jilid 1 m/s 59, gambar almari dan kad kata arah, buku latihan."),
69:("Pada akhir PdP, murid dapat mengecam tiga kata sendi nama dan tiga kata arah serta mengikuti arahan dengan selamat.","Guru menunjukkan kad arahan mudah dan meminta murid membezakan arah dengan lokasi.","Murid menyebut satu kata sendi nama dan satu kata arah yang digunakan semasa simulasi.","Keselamatan, disiplin","Simulasi arahan; pengelasan kata","Buku teks Jilid 1 m/s 60, kad arahan, penanda ruang dan jadual pengelasan."),
72:("Pada akhir PdP, murid dapat menerangkan tiga fakta tentang Tarian Dabus dengan bahasa santun.","Guru menunjukkan gambar persembahan Tarian Dabus daripada bahan dan meminta murid menyebut satu pemerhatian.","Murid menyampaikan semula satu fakta tarian dengan bahasa santun.","Menghargai warisan, kesantunan","Peta maklumat; pembentangan ringkas","Buku teks Jilid 1 m/s 64, gambar sumber dan peta tiga fakta."),
73:("Pada akhir PdP, murid dapat menulis satu rumusan idea keseluruhan daripada dua idea sampingan.","Guru menunjukkan gambar hidangan nasi ambeng dan meminta murid menerangkan cara hidangan berdasarkan gambar.","Murid membaca satu rumusan dan menunjukkan isi sampingan yang menyokongnya.","Menghargai budaya, kebersamaan","Rumusan bacaan; semakan bukti berpasangan","Buku teks Jilid 1 m/s 65, kad isi dan peta maklumat, buku latihan."),
74:("Pada akhir PdP, murid dapat menulis lima perkataan serta tiga frasa secara imlak daripada proses amplang.","Guru menunjukkan gambar amplang dan membimbing murid menyebut kosa kata proses daripada petikan.","Murid menyebut satu perkataan atau frasa yang telah dibetulkan ejaannya; guru mengukuhkan imlak.","Ketelitian, menghargai warisan","Semakan kendiri; imlak berpandu","Buku teks Jilid 1 m/s 66, petikan proses, kad kosa kata dan buku latihan."),
75:("Pada akhir PdP, murid dapat menerangkan dua mesej lirik serta menyampaikan satu rangkap dengan aksi sesuai.","Guru menunjukkan gambar budaya Sabah daripada bahan dan mengaitkannya dengan mesej seni kata.","Murid menyatakan satu mesej lirik dan menjelaskan kaitannya dengan aksi persembahan.","Perpaduan, menghargai warisan","Persembahan berkumpulan; tafsiran mesej lirik","Buku teks Jilid 1 m/s 67, seni kata dan panduan melodi sah selepas disahkan."),
76:("Pada akhir PdP, murid dapat melengkapkan tiga kata tanya dan membina dua soalan mengenai Baju Kurung Kedah.","Guru menunjukkan gambar Baju Kurung Kedah dan meminta murid mengemukakan satu soalan mudah.","Murid membaca satu soalan yang dibina dan menyatakan maklumat yang ingin diperoleh.","Kesantunan, menghargai warisan","Padanan maklumat dan kata tanya; soal jawab","Buku teks Jilid 1 m/s 68, gambar pakaian, kad kata tanya dan buku latihan."),
81:("Pada akhir pembelajaran murid dapat membezakan tiga maklumat tersurat dan dua maklumat tersirat mengenai Rumah Kutai.","Guru menunjukkan gambar Rumah Kutai dan meminta murid menyatakan satu ciri binaan yang kelihatan.","Murid menyatakan satu fakta dan satu inferens serta menjelaskan perbezaannya.","Menghargai warisan, ketelitian","Peta fakta dan inferens; penerangan lisan","Buku teks Jilid 1 m/s 69, gambar Rumah Kutai dan jadual fakta-inferens."),
82:("Pada akhir pembelajaran murid dapat menyatakan tiga nilai daripada seni kata yang dibaca.","Guru memaparkan seni kata dan meminta murid mengenal satu kegiatan yang dinyatakan.","Murid menyatakan satu nilai daripada seni kata serta satu contoh amalan berkaitan.","Kerajinan, menghargai masa","Padanan nilai dan bukti; semakan rakan","Buku teks Jilid 1 m/s 70, seni kata bercetak, jadual nilai dan bukti."),
83:("Pada akhir pembelajaran murid dapat menulis tiga ayat imlak dengan ejaan, huruf besar nama khas dan tanda baca yang tepat.","Guru menunjukkan gambar tokoh seni daripada bahan dan membimbing sebutan nama khas.","Murid menyatakan satu pembetulan ejaan atau tanda baca daripada hasil imlak.","Ketelitian, menghargai sumbangan tokoh","Imlak berpandu; semakan kendiri","Buku teks Jilid 1 m/s 71, petikan tokoh seni, kad nama khas dan buku latihan."),
84:("Pada akhir pembelajaran murid dapat memilih lima kata perintah dan melengkapkan dialog sopan.","Guru menunjukkan gambar ketupat palas dan meminta murid mengenal satu ujaran arahan yang sopan.","Murid menyebut satu kata perintah serta fungsi dalam dialog; guru merumuskan pembelajaran.","Kesantunan, menghargai tradisi","Lakonan dialog; padanan fungsi kata","Buku teks Jilid 1 m/s 72–73, kad ujaran dan dialog, buku latihan."),
85:("Pada akhir pembelajaran murid dapat melengkapkan empat kata kerja aktif transitif dalam petikan dan satu ayat tambahan guru dengan objek yang tepat.","Guru menunjukkan gambar bidai dan meminta murid menyebut satu tindakan dalam proses berdasarkan bahan.","Murid menyebut satu kata kerja aktif transitif bersama objeknya dalam ayat.","Ketelitian, menghargai kraf tradisional","Padanan tindakan dan objek; semakan ayat","Buku teks Jilid 1 m/s 74, kad kata kerja dan objek, buku latihan."),
86:("Pada akhir PdP, murid dapat mengecam dan menyebut empat frasa, satu ayat tunggal dan satu ayat majmuk dengan betul.","Guru menunjukkan gambar situasi salam dan meminta murid menyebut satu ujaran sopan.","Murid menyebut satu frasa kesantunan dan guru mengukuhkan sebutannya.","Kesantunan, hormat-menghormati","Lakonan berpasangan; komunikasi","Buku teks Jilid 1 m/s 75, kad situasi, senarai semak sebutan."),
88:("Pada akhir PdP, murid dapat melengkapkan lima ruang dalam karangan sumber dan menghasilkan karangan pendek berurutan secara separa terkawal.","Guru menunjukkan gambar teater daripada bahan dan meminta murid meneka peristiwa berdasarkan gambar.","Murid menyatakan satu peristiwa dan nilai kejujuran daripada cerita.","Kejujuran, amanah","Susunan peristiwa; semakan rakan","Buku teks Jilid 1 m/s 77, kad peristiwa, rangka karangan."),
89:("Pada akhir PdP, murid dapat melengkapkan empat kata seru dalam dialog dan satu ujaran tambahan guru dengan tepat.","Guru menunjukkan gambar muzium kaca dan meminta murid menyatakan perasaan berdasarkan gambar.","Murid menyebut satu kata seru dengan intonasi dan konteks yang sesuai.","Kesantunan, menghargai pengalaman","Lakonan dialog; padanan emosi","Buku teks Jilid 1 m/s 78, kad emosi dan kata seru."),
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
106:("Pada akhir PdP, murid dapat memberikan respons santun terhadap pesanan dan menyampaikan semula tiga butiran dengan tepat.","Guru menunjukkan gambar pondok kawalan daripada bahan dan mengaitkannya dengan situasi menerima pesanan.","Murid menyampaikan semula satu butiran pesanan dengan tepat.","Tanggungjawab, keselamatan","Lakonan penyampaian pesanan; komunikasi","Buku teks Jilid 2 m/s 13, kad butiran pesanan dan senarai semak."),
107:("Pada akhir PdP, murid dapat menyampaikan satu rangkap lagu secara berirama dan menerangkan dua mesej patriotik.","Guru memaparkan seni kata dan meminta murid mengenal satu mesej tentang kemudahan awam.","Murid menyatakan satu mesej patriotik dengan bukti daripada seni kata.","Patriotisme, menghargai kemudahan","Persembahan berirama; penjelasan mesej","Buku teks Jilid 2 m/s 14, seni kata dan panduan irama sah selepas disahkan."),
108:("Pada akhir PdP, murid dapat membetulkan enam kesalahan tanda baca dalam dialog dan membaca semula dengan intonasi sesuai.","Guru menunjukkan contoh ujaran tanpa tanda baca daripada dialog dan meminta murid mengenal jenis ujaran.","Murid membaca satu ayat yang telah dibetulkan dengan intonasi sesuai.","Ketelitian, tanggungjawab","Penyuntingan dialog; semakan rakan","Buku teks Jilid 2 m/s 15, kad tanda baca dan petikan dialog."),
109:("Pada akhir PdP, murid dapat menyatakan dua ciri setiap bentuk sajak dan mendeklamasikan petikan kedua-duanya dengan sesuai.","Guru memaparkan bentuk dua sajak dalam bahan dan meminta murid memerhatikan susunan baris.","Murid menyatakan satu perbezaan bentuk sajak dan menunjukkan contoh dalam bahan.","Patriotisme, menghargai bahasa","Jadual perbandingan; deklamasi","Buku teks Jilid 2 m/s 16, dua sajak dan kad ciri."),
110:("Pada akhir PdP, murid dapat melengkapkan lima kata berimbuhan akhiran dalam dialog dan membina dua ayat.","Guru menunjukkan bahan buku skrap tokoh guru dan meminta murid mengenal satu contoh kata berimbuhan.","Murid menyatakan satu kata berimbuhan akhiran dan penggunaannya dalam ayat.","Menghargai jasa, ketelitian","Padanan kata dasar dan akhiran; semakan ayat","Buku teks Jilid 2 m/s 17, kad akhiran dan buku latihan."),
114:("Pada akhir PdP, murid dapat memberi empat respons sopan kepada permintaan mengalihkan tumbuhan.","Guru menunjukkan gambar pokok hiasan dan kereta sorong serta mengemukakan satu permintaan mudah.","Murid memberikan satu respons sopan yang menepati permintaan; guru merumuskan pembelajaran.","Kesantunan, tanggungjawab","Simulasi berpasangan; respons lisan","Buku teks Jilid 2 m/s 22–23, kad gambar tindakan, senarai semak respons."),
115:("Pada akhir PdP, murid dapat membaca cerita dengan sebutan betul dan melakonkan dua watak dengan intonasi.","Guru menunjukkan gambar pokok Sena daripada bahan dan meminta murid menyatakan satu pemerhatian.","Murid menyatakan satu pengajaran cerita dan memperagakan satu ujaran watak dengan intonasi sesuai.","Kelestarian alam, kerjasama","Bacaan berwatak; persembahan","Buku teks Jilid 2 m/s 24, kad watak, senarai semak bacaan."),
117:("Pada akhir PdP, murid dapat melengkapkan dua rangkap pantun dengan pembayang dan maksud sepadan.","Guru menunjukkan gambar flora dan fauna serta meminta murid menyebut kosa kata yang sesuai.","Murid melafazkan satu baris pantun ciptaan dan menyatakan maksudnya.","Kelestarian alam, kreativiti","Penciptaan pantun berpandu; persembahan","Buku teks Jilid 2 m/s 26, rangka pantun, bank kata."),
118:("Pada akhir PdP, murid dapat mengenal enam kata majmuk dan menggunakannya dalam tiga ayat.","Guru menunjukkan gambar air terjun dan memperkenalkan contoh kata majmuk yang berkaitan.","Murid menyebut satu kata majmuk yang sah dan membaca ayat yang menggunakannya.","Kebersihan, tanggungjawab","Padanan kata; semakan rakan","Buku teks Jilid 2 m/s 27, kad pasangan kata, buku latihan."),
119:("Pada akhir PdP, murid dapat mengelaskan enam kata ganda dan membina empat ayat.","Guru menunjukkan gambar hutan lipur serta mengemukakan contoh kata ganda daripada bahan.","Murid menyebut satu kata ganda dan menjelaskan jenisnya berdasarkan contoh.","Kelestarian alam, disiplin","Pengelasan kata; pembinaan ayat","Buku teks Jilid 2 m/s 28, kad kata ganda, jadual pengelasan."),
120:("Pada akhir PdP, murid dapat menjawab tiga soalan mengapa/bagaimana dengan alasan yang relevan.","Guru menunjukkan gambar situasi penjagaan alam dan mengemukakan satu soalan mengapa.","Murid memberikan satu respons beralasan berdasarkan perbualan yang didengar.","Kelestarian alam, tanggungjawab","Soal jawab; tafsiran maklumat lisan","Buku teks Jilid 2 m/s 29, kad soalan bercapah, senarai semak."),
122:("Pada akhir PdP, murid dapat menulis satu perenggan lima ayat mengikut urutan langkah mengasingkan bahan.","Guru menunjukkan gambar bahan kitar semula dan meminta murid mengenal kategori bahan.","Murid membaca satu ayat daripada perenggan dan menyatakan kedudukannya dalam urutan.","Kebersihan, kelestarian alam","Penyusunan urutan; semakan rakan","Buku teks Jilid 2 m/s 31, kad bahan dan urutan, buku latihan."),
123:("Pada akhir PdP, murid dapat melengkapkan tiga ruang sajak sumber berpandukan gambar dan mempersembahkannya dengan sebutan jelas.","Guru menunjukkan gambar amalan menjaga alam dan mengumpulkan kosa kata daripada murid.","Murid mempersembahkan satu baris sajak dan menjelaskan mesejnya.","Kelestarian alam, kreativiti","Penciptaan sajak berpandu; persembahan","Buku teks Jilid 2 m/s 32, rangka sajak, kad kosa kata."),
124:("Pada akhir PdP, murid dapat membina empat ayat dengan empat pola asas berdasarkan kegiatan mural.","Guru menunjukkan gambar mural penutup botol serta meminta murid menyebut satu tindakan yang kelihatan.","Murid membaca satu ayat ciptaan dan menyatakan pola ayatnya.","Kreativiti, kerjasama","Padanan subjek-predikat; semakan pola","Buku teks Jilid 2 m/s 33, kad pola ayat, gambar mural."),
125:("Pada akhir PdP, murid dapat menulis lima ayat penyata berdasarkan maklumat projek tanaman kelas.","Guru menunjukkan gambar bilik darjah dengan tanaman dan meminta murid menyatakan satu keadaan yang dilihat.","Murid membaca satu ayat penyata dan guru mengukuhkan penggunaan noktah.","Kebersihan, tanggungjawab","Pembinaan ayat; semakan rakan","Buku teks Jilid 2 m/s 34, gambar tanaman dan bahan kitar semula."),
126:("Pada akhir PdP, murid dapat memberi tiga respons lisan yang menerangkan sebab mengeluarkan barang berlebihan daripada kereta.","Guru menunjukkan gambar barang di dalam kereta dan meminta murid mendengar satu pesanan.","Murid menyatakan maksud pesanan dan satu alasan yang berkaitan.","Kelestarian alam, tanggungjawab","Lakonan; tafsiran pesanan","Buku teks Jilid 2 m/s 35, gambar barang, kad pesanan."),
128:("Pada akhir PdP, murid dapat menulis empat jawapan bertumpu dan bercapah termasuk dua respons pendapat atau pengalaman.","Guru menunjukkan gambar amalan menjimatkan air atau elektrik dan mengaitkannya dengan petikan.","Murid membaca satu jawapan fakta dan satu jawapan bersebab untuk membezakan kedua-duanya.","Kelestarian alam, berjimat cermat","Semakan rakan; penjelasan sebab","Buku teks Jilid 2 m/s 37, kad soalan dan buku latihan."),
129:("Pada akhir PdP, murid dapat membina empat ayat tanya dengan kata tanya yang sesuai.","Guru menunjukkan gambar peti sejuk dan meminta murid membentuk satu soalan tentang penggunaannya.","Murid membaca satu ayat tanya dan menyatakan maklumat yang hendak diperoleh.","Berjimat cermat, ketelitian","Soal jawab berpasangan; padanan kata tanya","Buku teks Jilid 2 m/s 38, kad kata tanya, gambar situasi."),
132:("Pada akhir PdP, murid dapat memberi penerangan empat ayat yang sopan berdasarkan gambar pokok.","Guru menunjukkan gambar pokok hiasan dan meminta murid menerangkan satu ciri yang kelihatan.","Murid menyampaikan satu maklumat tentang pokok dengan bahasa santun.","Kesantunan, menghargai tumbuhan","Komunikasi; penerangan berpasangan","Buku teks Jilid 2 m/s 43–44, gambar pokok dan kad kata kunci."),
133:("Pada akhir PdP, murid dapat menjelaskan maksud lima perkataan berdasarkan konteks penjagaan pokok paku gunung.","Guru menunjukkan gambar pokok paku gunung dan meminta murid menyebut satu perkataan berkaitan penjagaan tanaman.","Murid menerangkan maksud satu perkataan dengan menunjukkan petunjuk dalam ayat.","Ketelitian, tanggungjawab","Padanan makna; bacaan berpasangan","Buku teks Jilid 2 m/s 45, kad kosa kata dan petikan."),
134:("Pada akhir PdP, murid dapat membina peta fakta yang mempunyai lima maklumat tepat tentang Bucida.","Guru menunjukkan gambar pokok Bucida daripada bahan dan meminta murid menyatakan satu ciri yang diperhatikan.","Murid menyatakan satu fakta daripada peta nota dan menunjukkan sumbernya.","Ketelitian, menghargai tumbuhan","Peta pemikiran; semakan fakta","Buku teks Jilid 2 m/s 46, kad fakta dan peta nota."),
135:("Pada akhir PdP, murid dapat melakonkan dialog tiga watak dengan intonasi dan menyatakan satu pengajaran.","Guru menunjukkan gambar Sang Pokok daripada bahan dan meminta murid meneka perasaan watak berdasarkan gambar.","Murid menyatakan satu pengajaran cerita dan guru mengukuhkan nilai menjaga tanaman.","Kasih sayang, kerjasama","Lakonan berkumpulan; tafsiran watak","Buku teks Jilid 2 m/s 47, kad watak dan urutan peristiwa."),
136:("Pada akhir PdP, murid dapat melengkapkan tiga ujaran perintah dalam dialog dan membina satu ujaran tambahan dengan tepat.","Guru menunjukkan gambar daun kesum dan satu bahan penanaman lalu meminta murid menyebut satu arahan mudah.","Murid membaca satu ayat perintah dengan intonasi yang sesuai.","Kesantunan, kelestarian alam","Simulasi arahan; semakan rakan","Buku teks Jilid 2 m/s 48, kad langkah penanaman dan ujaran."),
137:("Pada akhir PdP, murid dapat memberi tiga fakta tersurat dan dua inferens beralasan secara lisan.","Guru menunjukkan gambar ayam hutan daripada bahan dan meminta murid membezakan pemerhatian dengan andaian.","Murid menyatakan satu fakta dan satu inferens berserta petunjuk daripada dialog.","Ketelitian, menghargai alam","Peta fakta dan inferens; komunikasi","Buku teks Jilid 2 m/s 49, kad soalan, jadual fakta-inferens."),
138:("Pada akhir PdP, murid dapat melengkapkan jadual empat isi tersurat dan tiga isi tersirat.","Guru menunjukkan gambar sangkar ternakan ikan dan meminta murid menyatakan satu ciri yang kelihatan.","Murid membaca satu isi tersurat dan satu isi tersirat serta menyatakan petunjuk yang menyokongnya.","Ketelitian, tanggungjawab","Jadual dua lajur; semakan bukti","Buku teks Jilid 2 m/s 50, gambar ternakan ikan dan jadual isi."),
140:("Pada akhir PdP, murid dapat membina sambungan cerita empat ayat dan melakonkan dialog dua watak.","Guru menunjukkan gambar lembu dan kerbau daripada bahan serta meminta murid menyatakan satu perbezaan.","Murid menyatakan satu pengajaran daripada sambungan cerita yang dipersembahkan.","Rendah hati, menghargai sumbangan","Lakonan berpasangan; penciptaan cerita","Buku teks Jilid 2 m/s 52, kad watak dan rangka sambungan."),
141:("Pada akhir PdP, murid dapat mengenal empat pola ayat dasar dan membina empat ayat berdasarkan gambar.","Guru menunjukkan gambar reban ayam dan meminta murid memadankan satu subjek dengan predikat sesuai.","Murid membaca satu ayat dasar dan menyatakan polanya.","Ketelitian, kerajinan","Padanan subjek-predikat; pengelasan pola","Buku teks Jilid 2 m/s 53, kad pola ayat dan gambar ternakan."),
142:("Pada akhir PdP, murid dapat menulis lima ayat tunggal berdasarkan maklumat ternakan puyuh.","Guru menunjukkan gambar puyuh dan reban daripada bahan serta meminta murid membina satu ayat mudah.","Murid membaca satu ayat tunggal dan mengenal subjek serta predikatnya.","Ketelitian, tanggungjawab","Pembinaan ayat; semakan berpasangan","Buku teks Jilid 2 m/s 54, gambar kegiatan ternakan dan kad ayat."),
143:("Pada akhir PdP, murid dapat memberikan tiga respons beralasan kepada soalan tentang ternakan ayam organik.","Guru menunjukkan gambar kegiatan penternakan dan mengemukakan satu soalan bagaimana.","Murid memberikan satu respons beralasan berdasarkan maklumat yang didengar.","Kerajinan, tanggungjawab","Soal jawab; tafsiran maklumat lisan","Buku teks Jilid 2 m/s 55, kad soalan dan senarai semak lisan."),
145:("Pada akhir PdP, murid dapat melengkapkan lima ruang dalam cerita dan menulis semula karangan naratif secara separa terkawal.","Guru menunjukkan gambar bulu ayam dan bahan guna semula daripada rujukan serta meminta murid menyatakan satu pemerhatian.","Murid membaca satu ayat daripada karangan dan menerangkan manfaat guna semula berdasarkan bahan.","Kreativiti, berjimat cermat","Susunan gambar; penulisan berpandu","Buku teks Jilid 2 m/s 57, kad urutan proses dan rangka karangan."),
146:("Pada akhir PdP, murid dapat membina empat ayat majmuk menggunakan kata hubung yang tepat.","Guru menunjukkan gambar kandang kerbau dan memaparkan dua ayat tunggal yang berkaitan.","Murid membaca satu ayat majmuk serta menjelaskan fungsi kata hubungnya.","Keselamatan, ketelitian","Gabungan klausa; semakan rakan","Buku teks Jilid 2 m/s 58, kad pasangan ayat dan kata hubung."),
147:("Pada akhir PdP, murid dapat menggunakan lima kata kerja aktif transitif dengan objek dalam lima ayat.","Guru menunjukkan gambar tapak semaian dan meminta murid memadankan satu tindakan dengan objek.","Murid menyebut satu kata kerja aktif transitif bersama objeknya dalam ayat.","Kerajinan, tanggungjawab","Padanan tindakan-objek; penulisan ayat","Buku teks Jilid 2 m/s 59, kad kata kerja dan objek."),
148:("Pada akhir PdP, murid dapat membina tiga ayat tunggal dan tiga ayat majmuk berdasarkan gambar.","Guru menunjukkan gambar kolam ikan sepat dan memaparkan contoh dua jenis ayat.","Murid membaca satu ayat tunggal dan satu ayat majmuk serta membezakan struktur kedua-duanya.","Ketelitian, tanggungjawab","Pengelasan jenis ayat; semakan rakan","Buku teks Jilid 2 m/s 60, gambar ternakan ikan dan kad klausa."),
150:("Pada akhir PdP, murid dapat mengecam empat ayat majmuk daripada bacaan guru dan menyebut semula tiga ayat.","Guru menunjukkan gambar Dino bersama keluarga dan meminta murid mendengar satu ayat berkaitan gambar.","Murid menyebut semula satu ayat majmuk yang didengar dengan sebutan tepat.","Kerajinan, tanggungjawab","Pendengaran aktif; pengecaman ayat","Buku teks Jilid 2 m/s 64, gambar watak, kad ayat."),
151:("Pada akhir PdP, murid dapat menyatakan satu idea keseluruhan dan tiga bukti daripada catatan diari murid yang gigih.","Guru menunjukkan gambar pingat dan meminta murid menyatakan satu usaha untuk mencapai kejayaan.","Murid menyatakan idea keseluruhan diari dan satu bukti yang menyokongnya.","Kegigihan, tidak berputus asa","Peta idea; semakan bukti","Buku teks Jilid 2 m/s 65, petikan diari dan peta idea."),
152:("Pada akhir PdP, murid dapat melengkapkan jadual pembelian, harga, jumlah dan baki wang berdasarkan petikan tanpa mengubah angka sumber.","Guru menunjukkan contoh jadual pembelian kosong dan bertanya maklumat yang perlu dicatat.","Murid menyatakan satu maklumat daripada jadual serta nilai kejujuran Elis.","Kejujuran, amanah","Penyusunan maklumat; semakan ketepatan","Buku teks Jilid 2 m/s 66, jadual pembelian dan buku latihan."),
153:("Pada akhir PdP, murid dapat mempersembahkan dua rangkap lagu dengan sebutan sesuai serta menghuraikan dua nilai.","Guru memaparkan seni kata lagu dan meminta murid menyatakan satu pesanan ibu bapa.","Murid menerangkan satu nilai daripada seni kata dan contoh amalan harian.","Hormat-menghormati, kasih sayang","Persembahan berkumpulan; tafsiran nilai","Buku teks Jilid 2 m/s 67, seni kata dan panduan melodi sah selepas disahkan."),
154:("Pada akhir PdP, murid dapat mengenal lima kata majmuk dan membina satu perenggan empat ayat tentang disiplin.","Guru menunjukkan gambar rutin harian Elis dan meminta murid mengenal contoh kata majmuk.","Murid menyebut satu kata majmuk dan membaca ayat yang menggunakannya.","Disiplin, tanggungjawab","Padanan kata; penulisan berpandu","Buku teks Jilid 2 m/s 68, kad kata majmuk dan buku latihan."),
155:("Pada akhir PdP, murid dapat membina dialog enam baris dan menyatakan dua alasan mengakui kesalahan.","Guru menunjukkan situasi murid meminta maaf kepada guru dan meminta contoh ujaran santun.","Murid melafazkan satu ujaran meminta maaf dan menerangkan kepentingan mengakui kesalahan.","Kejujuran, kesantunan","Lakonan berpasangan; komunikasi","Buku teks Jilid 2 m/s 69, kad situasi dan rangka dialog."),
156:("Pada akhir PdP, murid dapat menyatakan empat nilai daripada teks lagu beserta tindakan sekolah yang sepadan.","Guru memaparkan seni kata dan meminta murid mengenal satu amalan baik di sekolah.","Murid menyatakan satu nilai dan contoh tindakan yang sepadan.","Disiplin, kerjasama","Padanan nilai dan tindakan; bacaan berpasangan","Buku teks Jilid 2 m/s 70, seni kata dan jadual nilai."),
157:("Pada akhir PdP, murid dapat mengenal enam perkataan kurang sesuai dan menulis penggantinya.","Guru memaparkan satu ayat bertema ketepatan masa dan meminta murid memilih perkataan yang sesuai.","Murid menunjukkan satu pembetulan kata serta menerangkan sebab pemilihannya.","Menepati masa, ketelitian","Penyuntingan; semakan rakan","Buku teks Jilid 2 m/s 71, petikan suntingan dan kad perkataan."),
158:("Pada akhir PdP, murid dapat menyanyikan dua rangkap dengan sebutan tepat sambil bertepuk tangan mengikut rentak lagu.","Guru menunjukkan gambar amalan terpuji dan menghubungkannya dengan seni kata lagu.","Murid menyatakan satu sikap terpuji dan menerangkan kaitannya dengan persembahan.","Hormat-menghormati, kerjasama","Persembahan berkumpulan; gerak berirama","Buku teks Jilid 2 m/s 72, seni kata dan panduan melodi sah selepas disahkan."),
159:("Pada akhir PdP, murid dapat mengenal pasti enam kata ganda dan bercerita secara lisan menggunakan empat ayat yang sesuai.","Guru menunjukkan gambar perpustakaan dan meminta murid menyatakan satu amalan menjaga adab.","Murid menyebut satu kata ganda yang sah dan menggunakannya dalam ayat.","Disiplin, kesantunan","Pengelasan kata; semakan ayat","Buku teks Jilid 2 m/s 73, kad kata ganda tambahan guru yang dilabel dan buku latihan."),
160:("Pada akhir PdP, murid dapat menerangkan tiga maklumat tersurat dan dua inferens yang disokong dialog.","Guru menunjukkan gambar kemudahan hotel dan meminta murid menyatakan satu cara menjaganya.","Murid menerangkan satu fakta dan satu inferens dengan petunjuk daripada dialog.","Tanggungjawab, menghargai kemudahan","Jadual fakta-inferens; komunikasi","Buku teks Jilid 2 m/s 75, gambar kemudahan dan kad soalan."),
161:("Pada akhir PdP, murid dapat membaca satu petikan dengan sebutan dan intonasi sesuai serta memberi tiga bukti sikap membantu.","Guru memaparkan tajuk buletin murid contoh dan meminta murid menyatakan satu ciri murid terpuji.","Murid membaca satu ayat daripada petikan dan menyatakan bukti sikap membantu.","Baik hati, tanggungjawab","Bacaan persembahan; semakan bukti","Buku teks Jilid 2 m/s 76, petikan buletin dan senarai semak bacaan."),
162:("Pada akhir PdP, murid dapat membetulkan dua kesalahan bagi setiap kategori: ejaan, tanda baca dan penggunaan kata.","Guru menunjukkan contoh ayat yang mengandungi satu kesalahan bahasa dan meminta murid mengenal kategorinya.","Murid menerangkan satu pembetulan dan sebabnya.","Ketelitian, tanggungjawab","Penyuntingan berpasangan; pengelasan kesalahan","Buku teks Jilid 2 m/s 77, petikan suntingan dan jadual tiga kategori."),
163:("Pada akhir PdP, murid dapat membina perenggan enam ayat mengandungi sekurang-kurangnya dua ayat majmuk.","Guru menunjukkan gambar situasi membantu jiran dan meminta murid membina satu ayat mudah.","Murid membaca satu ayat majmuk daripada perenggan dan menyatakan nilai baik hati.","Baik hati, prihatin","Gabungan ayat; semakan perenggan","Buku teks Jilid 2 m/s 78–79, kad peristiwa dan rangka perenggan."),
164:("Pada akhir PdP, murid dapat mengenal pasti enam kata ganda dan menghasilkan karangan pendek empat ayat mengikut konteks.","Guru menunjukkan gambar kucing dan meminta murid menyebut satu perbuatan mencari haiwan peliharaan.","Murid menyebut satu kata ganda yang sah dan membina ayat berkaitan peristiwa.","Kasih sayang, prihatin","Pengelasan kata ganda; pembinaan ayat","Buku teks Jilid 2 m/s 80, kad kata ganda tambahan guru yang dilabel dan buku latihan."),
87:("Pada akhir pembelajaran murid dapat menentukan tiga nilai beserta satu bukti peristiwa bagi setiap nilai.","Guru menunjukkan gambar dalam cerita asal usul Baling dan meminta murid menyatakan satu pemerhatian.","Murid menyatakan satu nilai serta bukti daripada cerita.","Kerajinan, kerjasama","Peta nilai dan bukti; perbincangan berpasangan","Buku teks Jilid 1 m/s 76, jadual peristiwa dan nilai."),
111:("Pada akhir pembelajaran murid dapat mengelaskan empat jenis kata dan melengkapkan enam ruang kosong petikan.","Guru menunjukkan gambar sambutan kemerdekaan dalam bahan dan meminta murid menyebut satu tindakan.","Murid menyatakan satu contoh kata bagi kategori yang dipilih dan menerangkan penggunaannya.","Patriotisme, ketelitian","Pengelasan kata; semakan berpasangan","Buku teks Jilid 2 m/s 18, kad kata dan imbuhan, buku latihan."),
58:("Pada akhir PdP, murid dapat menulis satu ayat idea utama dan empat butiran sokongan berdasarkan poster.","Guru menunjukkan semula poster pemakanan dan meminta murid membezakan tajuk dengan contoh makanan.","Murid menyatakan idea utama poster dan menunjukkan satu butiran sokongan.","Kesihatan, ketelitian","Peta pokok; semakan bukti","Buku teks Jilid 1 m/s 50, poster pemakanan dan kad maklumat."),
59:("Pada akhir PdP, murid dapat menulis empat jawapan pemahaman lengkap dengan alasan yang relevan apabila diperlukan.","Guru mengimbas petikan tentang air dan meminta murid mengenal kehendak satu soalan.","Murid membaca satu jawapan lengkap dan menjelaskan alasan yang menyokongnya.","Kesihatan, tanggungjawab","Semakan rakan; penulisan jawapan","Buku teks Jilid 1 m/s 51, kad soalan tambahan guru, buku latihan."),
60:("Pada akhir PdP, murid dapat mengenal pasti format penulisan dua rangkap pantun empat kerat dan melafazkannya dengan sebutan serta intonasi sesuai.","Guru mengimbas bentuk pantun empat kerat dan meminta murid mengenal pembayang.","Murid melafazkan satu baris pantun serta menyatakan satu nilai penjagaan kesihatan.","Disiplin, kebersihan","Persembahan berkumpulan; tafsiran nilai","Buku teks Jilid 1 m/s 52, kad pantun dan senarai semak lafaz."),
66:("Pada akhir PdP, murid dapat membina empat ayat baharu menggunakan kata sendi nama dengan tepat.","Guru menunjukkan pelan bilik rekaan guru dan meminta murid menerangkan lokasi satu objek.","Murid membaca satu ayat baharu serta menunjukkan lokasi objek pada pelan.","Ketelitian, kebersihan","Simulasi arahan; semakan ayat","Buku teks Jilid 1 m/s 58, pelan bilik tambahan guru dan kad objek."),
68:("Pada akhir PdP, murid dapat memberikan empat arahan lokasi menggunakan kata arah yang gramatis dan tepat.","Guru menunjukkan model almari dan mengubah kedudukan satu kad pakaian.","Murid menyebut satu arahan menggunakan kata arah dan menunjukkan kedudukan yang dimaksudkan.","Ketelitian, disiplin","Simulasi berpasangan; padanan kedudukan","Buku teks Jilid 1 m/s 59, model almari dan kad pakaian."),
77:("Pada akhir PdP, murid dapat menerangkan empat fakta daripada bahan dengan bahasa santun dan menunjukkan satu bukti.","Guru mengimbas gambar persembahan Tarian Dabus dan meminta murid menyebut satu fakta terdahulu.","Murid menyatakan satu fakta dan menunjukkan sumber yang menyokongnya.","Menghargai budaya, kesantunan","Peta maklumat; pembentangan","Buku teks Jilid 1 m/s 63–64, peta fakta dan gambar rujukan."),
78:("Pada akhir PdP, murid dapat menyatakan satu idea utama, satu idea keseluruhan dan tiga isi sokongan daripada petikan.","Guru mengimbas gambar nasi ambeng dan meminta murid menyebut satu maklumat daripada bacaan.","Murid membaca rumusan keseluruhan dan mengaitkannya dengan satu isi sokongan.","Menghargai budaya, kerjasama","Rumusan; semakan bukti","Buku teks Jilid 1 m/s 65, kad isi dan jadual rumusan."),
91:("Pada akhir PdP, murid dapat mengecam dan menyebut dua frasa, dua ayat tunggal dan dua ayat majmuk yang didengar dengan tepat.","Guru menunjukkan gambar situasi bertegur sapa dan memperdengarkan satu ujaran santun.","Murid menyebut satu ujaran sopan berdasarkan situasi pilihan.","Kesantunan, hormat-menghormati","Simulasi ujaran; komunikasi","Buku teks Jilid 1 m/s 75, gambar situasi dan senarai semak sebutan."),
113:("Pada akhir PdP, murid dapat membina empat ayat menggunakan contoh kata dasar, kata tunggal, kata berimbuhan awalan dan akhiran mengikut konteks.","Guru mengimbas ilustrasi sambutan kemerdekaan dan memaparkan satu contoh kata berimbuhan.","Murid membaca satu ayat pengukuhan dan menerangkan bentuk kata yang digunakan.","Patriotisme, ketelitian","Padanan bentuk kata; semakan ayat","Buku teks Jilid 2 m/s 18, kad bentuk kata tambahan guru."),
149:("Pada akhir PdP, murid dapat membina enam ayat mengikut urutan gambar dengan sekurang-kurangnya dua ayat majmuk.","Guru menunjukkan gambar kegiatan ternakan itik dan meminta murid menyusun satu urutan ringkas.","Murid membaca satu ayat majmuk daripada hasil penulisan dan menerangkan urutan kegiatan.","Kerajinan, ketelitian","Susunan gambar; gabungan klausa","Buku teks Jilid 2 m/s 62, kad urutan gambar dan rangka ayat."),
70:("Pada akhir PdP, murid dapat mengenal pasti tiga isi sampingan dan menyatakan dua ayat rumusan berdasarkan petikan.","Guru mengimbas gambar tangga dan meminta murid menyatakan satu faedah menaiki tangga.","Murid menyatakan satu isi sampingan dan kaitannya dengan idea utama.","Keselamatan, kesihatan","Peta isi; semakan bukti","Buku teks Jilid 1 m/s 56, petikan dan peta isi."),
79:("Pada akhir PdP, murid dapat menulis empat perkataan dan empat frasa yang diimlakkan dengan ejaan tepat.","Guru menunjukkan gambar amplang dan mengimbas kosa kata proses penyediaannya.","Murid menyatakan satu pembetulan ejaan daripada hasil imlak.","Ketelitian, menghargai budaya","Imlak berpandu; semakan kendiri","Buku teks Jilid 1 m/s 66, kad kosa kata dan buku latihan."),
80:("Pada akhir PdP, murid dapat menyanyikan rangkap pilihan dengan empat ungkapan jelas serta tiga aksi sesuai dengan lirik.","Guru mengimbas seni kata lagu dan meminta murid mengenal satu ungkapan.","Murid menyatakan satu mesej lagu dan kaitannya dengan aksi persembahan.","Perpaduan, menghargai warisan","Persembahan berkumpulan; tafsiran seni kata","Buku teks Jilid 1 m/s 67, seni kata dan panduan melodi selepas disahkan."),
93:("Pada akhir PdP, murid dapat menghasilkan satu perenggan enam ayat secara separa terkawal dengan urutan sebab dan akibat jelas.","Guru mengimbas sinopsis teater dan meminta murid menyatakan satu peristiwa.","Murid membaca satu ayat daripada perenggan dan mengaitkannya dengan peristiwa cerita.","Kejujuran, amanah","Penyusunan peristiwa; semakan rakan","Buku teks Jilid 1 m/s 77, kad peristiwa dan rangka naratif."),
112:("Pada akhir PdP, murid dapat mempersembahkan satu rangkap mengikut irama dengan jelas dan menulis dua ayat ulasan nilai.","Guru mengimbas seni kata lagu dan meminta murid mengenal satu nilai daripada bahan.","Murid membaca satu ulasan nilai dan menunjukkan bukti seni kata.","Patriotisme, menghargai kemudahan","Persembahan berirama; ulasan nilai","Buku teks Jilid 2 m/s 14, seni kata dan panduan irama selepas disahkan."),
116:("Pada akhir PdP, murid dapat membetulkan lima penggunaan kata kurang sesuai dan menjelaskan alasan pembetulan.","Guru menunjukkan gambar Tasik Biru daripada bahan serta satu contoh penggunaan kata dalam ayat.","Murid menerangkan satu pembetulan dan sebab pemilihan kata.","Ketelitian, menjaga alam","Penyuntingan; semakan rakan","Buku teks Jilid 2 m/s 25, jadual penggunaan kata, buku latihan."),
121:("Pada akhir PdP, murid dapat melafazkan dua rangkap pantun dengan sebutan dan intonasi sesuai serta menerangkan dua amalan penjimatan.","Guru memaparkan pantun dan meminta murid mengenal satu nasihat dalam rangkap.","Murid melafazkan satu baris dan menyatakan satu amalan penjimatan.","Berjimat cermat, menjaga alam","Lafaz berpasangan; tafsiran nasihat","Buku teks Jilid 2 m/s 30, pantun dan senarai semak lafaz."),
127:("Pada akhir PdP, murid dapat mempersembahkan petikan syarahan dengan sebutan dan intonasi sesuai serta menekankan dua isi.","Guru menunjukkan gambar penggunaan air dan meminta murid menyebut satu cara berjimat.","Murid menyatakan satu mesej penjimatan daripada syarahan dengan sebutan jelas.","Berjimat cermat, tanggungjawab","Latihan syarahan; maklum balas rakan","Buku teks Jilid 2 m/s 36, petikan syarahan dan kad isi."),
139:("Pada akhir PdP, murid dapat menulis lima perkataan, tiga frasa dan dua ayat yang diimlakkan dengan ejaan serta tanda baca sesuai.","Guru menunjukkan gambar ternakan kambing dan mengimbas sebutan istilah dalam bahan.","Murid menunjukkan satu pembetulan ejaan atau tanda baca daripada hasil imlak.","Ketelitian, kerajinan","Imlak berpandu; semakan kendiri","Buku teks Jilid 2 m/s 51, petikan dan buku latihan."),
144:("Pada akhir PdP, murid dapat mencatat satu idea utama dan empat idea sampingan yang berkaitan dengan petikan.","Guru menunjukkan gambar tanaman Napier dan meminta murid menyatakan satu pemerhatian.","Murid menunjukkan satu isi sampingan serta menerangkan kaitannya dengan idea utama.","Kerajinan, ketelitian","Peta isi; semakan bukti","Buku teks Jilid 2 m/s 56, petikan dan peta isi."),
71:("Pada akhir PdP, murid dapat membaca dua ayat amalan sihat dan menjawab tiga soalan penjagaan kesihatan dengan alasan sesuai.","Guru menunjukkan papan permainan kesihatan dan meminta murid menyebut satu amalan sihat.","Murid merumuskan satu amalan sihat serta sebab kepentingannya.","Kesihatan, kerjasama","Permainan berpandu; respons lisan","Buku teks Jilid 1 m/s 62, dadu, penanda, token dan panduan jawapan."),
92:("Pada akhir PdP, murid dapat menyatakan tiga nilai dengan satu bukti peristiwa bagi setiap nilai daripada petikan.","Guru mengimbas kisah asal usul Baling dan meminta murid menyatakan satu tindakan petani.","Murid menjelaskan satu nilai dan bukti peristiwa yang menyokongnya.","Kerajinan, kerjasama","Peta nilai; semakan bukti","Buku teks Jilid 1 m/s 76, jadual peristiwa dan nilai."),
94:("Pada akhir PdP, murid dapat menjelaskan tiga maklumat tentang sundatang secara santun dan menyatakan satu idea keseluruhan petikan lepa.","Guru menunjukkan bahan alat muzik dan perahu tradisional serta menerangkan dua tugasan pentaksiran.","Murid menyatakan satu pengetahuan tentang warisan budaya daripada bahan yang dinilai.","Menghargai budaya, kesantunan","Pentaksiran individu; rumusan bacaan","Buku teks Jilid 1 m/s 81, senarai semak bertutur dan membaca."),
98:("Pada akhir PdP, murid dapat melengkapkan sekurang-kurangnya enam ruang karangan berpandukan maklumat dengan tepat dan menulis semula satu perenggan secara separa terkawal.","Guru menunjukkan gambar kampung dan meminta murid menyatakan satu maklumat sebelum meneliti BA2.","Murid menyatakan satu maklumat yang digunakan dalam penulisan; guru merumuskan cara melengkapkan karangan.","Kerjasama, menghargai masyarakat","Padanan maklumat; semakan rakan","BA2 m/s 4–5, Aktiviti 3; jadual maklumat dan buku latihan."),
130:("Pada akhir PdP, murid dapat membetulkan lima penggunaan kata pilihan dan membina tiga ayat penyata menggunakan kata yang dibetulkan.","Guru menunjukkan gambar pokok dan satu contoh penggunaan kata yang kurang sesuai.","Murid membaca satu ayat penyata dan menerangkan satu pembetulan kata.","Kelestarian alam, ketelitian","Penyuntingan; semakan ayat berpasangan","Buku teks Jilid 2 m/s 39, petikan dan buku latihan."),
131:("Pada akhir PdP, murid dapat menjawab tiga soalan fakta dan dua soalan bercapah dengan tepat dan alasan yang sesuai.","Guru menunjukkan gambar kawasan sekolah dan meminta murid menyebut satu kegiatan menjaga kebersihan.","Murid menyatakan satu jawapan beralasan tentang kebersihan sekolah.","Kebersihan, tanggungjawab","Semakan bukti; soal jawab","Buku teks Jilid 2 m/s 41, petikan dan lima soalan kefahaman."),
}
SKILLS={"1":"Mendengar dan Bertutur","2":"Membaca","3":"Menulis","4":"Seni Bahasa","5":"Tatabahasa"}
def reflection_text(criteria):
    """Retain the actual measurable criterion, with no invented attainment."""
    if not isinstance(criteria,str) or not criteria.strip():
        raise ValueError("Specific success criterion required")
    target=norm(criteria).rstrip(".")
    target=target[0].lower()+target[1:]
    return "____ daripada ____ murid dapat "+target+". ____ murid memerlukan bimbingan lanjut."

@lru_cache(maxsize=1)
def last_six_overlay():
    data=json.loads(pinned("audits/bm_kssr_y2_last_six_source_aligned_overlay_20261204.json","953b4bb86269f8a6b07c2a6b1f2cba415de79033"))
    if data["status"]!="DRAFT_NOT_FOR_PUBLICATION":raise ValueError("Draft hold required")
    result={r["pdp"]:r for r in data["records"]}
    if set(result)!={71,92,94,98,130,131}:raise ValueError("Overlay coverage mismatch")
    # Preserve the historical, SHA-pinned RPT and prior draft. BA2 provides
    # the actual teacher-note SP for Kampung Pering, a BA-only lesson.
    correction=json.loads(pinned("audits/bm_y2_pdp098_ba_source_correction_20261206.json","fb9d43f7a9663b1d0c6a78342e364c808fbf6fc4"))
    original=correction["original"]
    fix=correction["record"]
    if (correction["status"]!="DRAFT_SOURCE_CORRECTION_NOT_RELEASE" or
        correction["pdp"]!=98 or fix["pdp"]!=98 or
        original["title"]!=sources()[98]["title"] or
        original["sp"]!=sources()[98]["sp"] or
        not rpt_rows()[98]["sp"].startswith(original["sp"]+" ") or
        fix["sp"].split(" — ")[0]!=correction["source"]["source_sp"] or
        fix["skill"]!="Menulis" or len(fix["activities"])!=3 or
        any(len(a["steps"])!=3 for a in fix["activities"])):
        raise ValueError("PdP098 source correction identity mismatch")
    result[98]=fix
    return result

@lru_cache(maxsize=1)
def first_batch_overlay():
    data=json.loads(pinned("audits/bm_kssr_y2_first_batch_content_overlay_20261204.json","c8c9f31f51e7c026de8f06b123809d18dcec4501"))
    if data["status"]!="DRAFT_NOT_FOR_PUBLICATION":raise ValueError("Draft status required")
    result={r["pdp"]:r for r in data["records"]}
    if set(result)!={51,52}:raise ValueError("First batch overlay mismatch")
    return result

@lru_cache(maxsize=1)
def early_records():
    batches=(
        ("audits/bm_kssr_y2_early_gap_premium_batch01_20261204.json","15cb37c7eb4b69a9b842231ebe08e44d5a36156f"),
        ("audits/bm_kssr_y2_early_gap_premium_batch02_20261204.json","3447d5d01a746b2ed25466aa67bb4df0a85fe2a8"),
        ("audits/bm_kssr_y2_matched_early_premium_batch01_20261204.json","998193bce2df9255cf1ed41fdb97e0d1106f5d15"),
        ("audits/bm_kssr_y2_matched_early_premium_batch02_20261204.json","d86119eb6fcfefe2c2a5eb645cc7db1936c81ee5"),
    )
    result={}
    for path,blob in batches:
        data=json.loads(pinned(path,blob))
        if data["status"]!="DRAFT_NOT_FOR_PUBLICATION":raise ValueError("Draft hold required")
        for r in data["records"]:
            n=r["pdp"]
            if n in result or n in sources() or r["release_status"]!="HOLD":raise ValueError("Early identity or hold mismatch")
            if len(r["activities"])!=3 or any(len(a["steps"])!=3 for a in r["activities"]):raise ValueError("Activity coverage")
            if not all(r.get(k) for k in ("objective","criteria","induction","closure","emk","pak21","bbm","sk","sp","hold_reason","source_blob")):raise ValueError("Incomplete record")
            result[n]=r
    if set(result)!=set(range(1,48)):raise ValueError("Early coverage mismatch")
    return result

def render_numbers():
    return sorted(set(DETAIL)|set(early_records()))

def print_record(n):
    if n in early_records():
        r=dict(early_records()[n])
        if n in (32,36):
            # DSKP p37: exact official term is pembayang dan maksud.
            if "pembayang maksud dan maksud" not in r["sp"]:raise ValueError("Pantun source wording mismatch")
            r["sp"]=r["sp"].replace("pembayang maksud dan maksud","pembayang dan maksud")
            for key in ("criteria","objective"):
                r[key]=r[key].replace("pembayang maksud dan maksud","pembayang dan maksud")
        if n==17:
            # BT1 p14 identifies four explicit action words; assess words
            # AND sentences, without inventing the unverified PKJR component.
            if r["title"]!="Agihan Tugas Kami + PKJR" or r["page"]!=14:raise ValueError("PdP017 identity mismatch")
            import copy
            r=copy.deepcopy(r)
            r["criteria"]="Membaca empat perkataan tugas dan tiga ayat dengan betul serta memadankan empat kegiatan dengan watak berdasarkan bahan."
            r["objective"]="Pada akhir PdP, murid dapat "+r["criteria"][0].lower()+r["criteria"][1:]
            r["activities"][0]["steps"][1]="Murid mengecam dan membaca perkataan menyapu, mengelap, menyusun dan menyidai."
            r["activities"][2]["steps"][0]="Murid membaca empat perkataan tugas dan tiga ayat secara individu."
            r["activities"][2]["steps"][1]="Guru menyemak bacaan perkataan, ayat dan empat padanan watak."
        return r
    r=dict(sources()[n])
    # BT1 pp53 and 52: retain textbook examples; distinguish extra
    # teacher-created practice; explicitly assess pantun format.
    if n in (57,60):
        import copy
        r=copy.deepcopy(r)
        if n==57:
            if r["title"]!="Program Sihat dan Cergas" or r["sp"]!="5.1.3 (v)":raise ValueError("PdP057 source identity")
            r["criteria"]="Mengenal pasti kata adjektif waktu awal, lewat dan singkat dalam petikan serta membina dua ayat baharu dengan tepat."
            r["activities"][0]["steps"][2]="Guru membincangkan contoh dalam jadual buku teks dan fungsi kata berdasarkan konteks ayat."
            r["activities"][1]["steps"]=["Murid mencari awal, lewat dan singkat dalam catatan blog.","Murid menerangkan fungsi ketiga-tiga kata berdasarkan konteks ayat.","Murid membina dua ayat baharu menggunakan kata adjektif waktu yang sesuai."]
            r["activities"][2]["steps"]=["Murid membacakan tiga pilihan dan dua ayat kepada pasangan.","Pasangan menyemak fungsi kata serta makna ayat.","Guru menilai tiga pilihan dan dua ayat serta membimbing pembetulan."]
        else:
            if r["title"]!="Jagalah Kesihatan Diri" or r["sp"]!="4.2.1 (iii)":raise ValueError("PdP060 source identity")
            r["criteria"]="Mengenal pasti format penulisan dua rangkap pantun empat kerat dan melafazkan kedua-duanya dengan sebutan serta intonasi sesuai."
            r["activities"][1]["steps"][2]="Murid menunjukkan susunan empat baris bagi setiap rangkap kepada pasangan."
            r["activities"][2]["steps"][1]="Rakan menyemak empat baris setiap rangkap, sebutan dan intonasi."
            r["activities"][2]["steps"][2]="Guru menilai format dua rangkap dan kelancaran lafaz serta membimbing pembetulan."
    # BT1 printed pp59,64,67,71,73,74: distinguish source tasks
    # from additional teacher-created practice and retain SP focus.
    if n in (67,75,77,80,83,84,85):
        import copy
        r=copy.deepcopy(r)
        if n==67:
            r["criteria"]="Melengkapkan tiga kata arah dalam petikan dan dua kata arah dalam latihan tambahan guru dengan tepat."
            r["activities"][1]["steps"][1]="Murid melengkapkan tiga ruang petikan dan dua ruang latihan tambahan guru."
        elif n in (75,80):
            r["activities"][1]["steps"][0]="Guru merujuk panduan irama Kenek-kenek Udang pada BT1 m/s 67; audio belum disahkan."
        elif n==77:
            r["criteria"]="Menerangkan empat fakta daripada bahan Tarian Dabus dengan bahasa santun dan menunjukkan bukti bagi satu fakta."
            r["activities"][0]["steps"][1]="Murid memilih empat fakta daripada bahan BT1 m/s 64; fakta boleh diulang daripada PdP terdahulu."
            r["activities"][2]["steps"][2]="Guru menilai empat fakta, satu bukti, kejelasan dan kesantunan."
        elif n==83:
            r["criteria"]="Menulis tiga ayat imlak dengan ejaan, huruf besar nama khas dan tanda baca yang tepat."
            r["activities"][0]["steps"][2]="Guru membacakan tiga ayat pilihan daripada petikan untuk latihan mendengar."
            r["activities"][1]["title"]="Imlak tiga ayat"
            r["activities"][1]["steps"][0]="Guru menutup teks dan mengimlakkan tiga ayat pilihan secara berperingkat."
            r["activities"][1]["steps"][2]="Guru membaca semula tiga ayat untuk semakan kendiri."
            r["activities"][2]["title"]="Semak ayat imlak"
            r["activities"][2]["steps"][0]="Guru memaparkan semula tiga ayat sumber selepas imlak."
            r["activities"][2]["steps"][2]="Guru menilai tiga ayat dan membimbing pembetulan."
        elif n==84:
            r["activities"][1]["steps"][1]="Murid melengkapkan lima ruang pilihan daripada enam ruang dialog sumber."
        else:
            r["criteria"]="Melengkapkan empat kata kerja aktif transitif dalam petikan dan satu ayat tambahan guru dengan objek yang tepat."
            r["activities"][1]["steps"][1]="Murid melengkapkan empat ruang dalam petikan dan satu ayat tambahan guru."
            r["activities"][2]["steps"][2]="Guru menilai lima padanan kata kerja dengan objek dan membimbing pembetulan."
    # BT1 pp75–78 and BT2 pp10,13,14,16: distinguish printed tasks
    # from teacher-created extensions; preserve the exact skill assessed.
    if n in (86,88,89,91,103,106,107,109):
        import copy
        r=copy.deepcopy(r)
        if n==86:
            r["criteria"]="Mengecam dan menyebut semula empat frasa, satu ayat tunggal dan satu ayat majmuk dengan betul."
            r["activities"][1]["steps"][0]="Guru memodelkan sebutan satu ayat tunggal dan satu ayat majmuk daripada bahan."
            r["activities"][2]["steps"][0]="Murid menyebut empat frasa, satu ayat tunggal dan satu ayat majmuk secara individu."
        elif n==88:
            r["criteria"]="Melengkapkan lima ruang dalam karangan sumber dan menghasilkan karangan pendek berurutan secara separa terkawal."
            r["activities"][1]["steps"][1]="Murid melengkapkan lima ruang kosong berdasarkan bahan."
            r["activities"][1]["steps"][2]="Murid menulis semula karangan berpandu mengikut urutan peristiwa."
            r["activities"][2]["steps"][1]="Pasangan menyemak lima isian, fakta dan tanda baca berdasarkan bahan."
        elif n==89:
            r["criteria"]="Melengkapkan empat kata seru dalam dialog sumber dan satu ujaran tambahan guru dengan tanda baca yang sesuai."
            r["activities"][1]["steps"][1]="Murid melengkapkan empat ruang dalam dialog dan satu ujaran tambahan guru."
        elif n==91:
            r["criteria"]="Mengecam dan menyebut dua frasa, dua ayat tunggal dan dua ayat majmuk yang didengar dengan tepat."
            r["activities"][0]={"title":"Dengar ujaran santun","steps":["Guru membacakan contoh frasa, ayat tunggal dan ayat majmuk daripada BT1 m/s 75.","Murid mengecam dua contoh bagi setiap jenis ujaran.","Guru mengulang sebutan dan murid menyebutnya semula."]}
            r["activities"][1]={"title":"Latihan sebutan susulan","steps":["Murid mendengar enam ujaran mengikut turutan baharu.","Murid berpasangan menyebut semula ujaran tanpa membaca teks.","Guru membimbing sebutan ayat tunggal dan ayat majmuk."]}
            r["activities"][2]={"title":"Pentaksiran sebutan individu","steps":["Murid mengecam dan menyebut dua frasa, dua ayat tunggal dan dua ayat majmuk.","Guru merekod ketepatan bagi setiap jenis ujaran.","Murid mengulang ujaran yang perlu diperbaik."]}
        elif n==103:
            r["activities"][1]["steps"][0]="Guru merujuk panduan irama Can Mali Can pada BT2 m/s 10; audio belum disahkan."
        elif n==106:
            r["criteria"]="Memberikan respons santun terhadap pesanan dan menyampaikan semula tiga butiran dengan tepat."
            r["activities"][2]["steps"][1]="Murid memberikan respons penerimaan dan menyampaikan tiga butiran secara individu."
        elif n==107:
            r["activities"][1]["steps"][0]="Guru merujuk panduan irama Bapaku Pulang dari Kota pada BT2 m/s 14; audio belum disahkan."
        else:
            r["criteria"]="Menyatakan dua ciri setiap bentuk sajak dan mendeklamasikan petikan daripada kedua-dua sajak dengan sesuai."
            r["activities"][1]["steps"][0]="Guru memodelkan deklamasi petikan sajak berangkap dan sajak bebas."
            r["activities"][1]["steps"][1]="Murid memilih petikan daripada kedua-dua sajak dan berlatih berpasangan."
            r["activities"][1]["steps"][2]="Murid menyampaikan kedua-dua petikan dengan sebutan dan intonasi sesuai."
            r["activities"][2]["steps"][0]="Murid mendeklamasikan petikan kedua-dua sajak kepada kumpulan kecil."
    # BT2 pp14,25,26,28,31,32,37: source tasks and explicit SP focus.
    if n in (112,116,117,119,122,123,128):
        import copy
        r=copy.deepcopy(r)
        if n==112:
            r["activities"][1]["steps"][0]="Guru merujuk panduan irama Bapaku Pulang dari Kota pada BT2 m/s 14; audio belum disahkan."
        elif n==116:
            r["criteria"]="Membetulkan lima penggunaan kata dalam petikan Tasik Biru dan menjelaskan alasan pembetulan."
            r["activities"][0]["steps"][2]="Guru menunjukkan contoh pembetulan tetamu kepada pengunjung dan ketat kepada rapi pada BT2 m/s 25."
            r["activities"][1]["steps"][0]="Murid meneliti lima kata sasaran dalam petikan: tetamu, ketat, dicampak, keruh dan rimas."
            r["activities"][1]["steps"][1]="Guru membimbing pemilihan pengganti yang menepati maksud ayat."
        elif n==117:
            r["activities"][1]["steps"][0]="Guru membimbing murid memilih dua rangkap daripada tugasan padanan baris pantun BT2 m/s 26."
            r["activities"][1]["steps"][1]="Murid memadankan baris pembayang dan maksud menggunakan pilihan yang diberikan."
        elif n==119:
            r["activities"][0]["steps"][2]="Guru menunjukkan empat jenis kata ganda dalam jadual BT2: penuh, separa, berentak dan berimbuhan."
            r["activities"][1]["steps"][0]="Murid mengelaskan enam contoh daripada bahan dan kad guru, merangkumi empat jenis."
        elif n==122:
            r["activities"][0]["steps"][1]="Murid memadankan surat khabar, bekas plastik dan botol kaca dengan tong biru, jingga dan coklat berdasarkan bahan."
        elif n==123:
            r["criteria"]="Melengkapkan tiga ruang sajak sumber berpandukan gambar dan mempersembahkan sajak dengan sebutan jelas."
            r["activities"][1]["steps"][0]="Guru menunjukkan tiga ruang kosong dalam sajak BT2 m/s 32."
            r["activities"][1]["steps"][1]="Murid memilih kata berdasarkan gambar dan makna setiap rangkap."
            r["activities"][1]["steps"][2]="Murid melengkapkan tiga ruang dan berlatih membaca secara berpasangan."
            r["activities"][2]["steps"][1]="Rakan menyemak tiga pelengkapan dan kejelasan sebutan."
        else:
            r["criteria"]="Menulis empat jawapan bagi soalan bertumpu dan bercapah, termasuk dua respons yang memerlukan pendapat atau pengalaman."
            r["activities"][0]["steps"][1]="Murid mengenal tiga amalan dalam bahan: peralatan cekap tenaga, kenderaan awam dan baja kompos."
            r["activities"][1]["steps"][0]="Guru memodelkan satu jawapan fakta dan satu jawapan dengan sebab daripada bahan."
            r["activities"][1]["steps"][1]="Murid menjawab dua soalan pertama berdasarkan maklumat keluarga Elis."
            r["activities"][1]["steps"][2]="Murid menjawab soalan persetujuan dengan alasan dan menjelaskan amalan hijau sendiri."
    # BT2 pp48,57,60,64,67,72,73,77,80: preserve actual source
    # exercise counts and distinguish extension tasks.
    if n in (136,145,148,150,153,158,159,162,164):
        import copy
        r=copy.deepcopy(r)
        if n==136:
            r["criteria"]="Melengkapkan tiga ujaran perintah dalam dialog sumber dan membina satu ujaran tambahan dengan tepat."
            r["activities"][1]["steps"][1]="Murid melengkapkan tiga ujaran perintah dalam dialog dan membina satu ujaran tambahan guru."
        elif n==145:
            r["criteria"]="Melengkapkan lima ruang dalam cerita sumber dan menulis semula karangan naratif secara separa terkawal."
            r["activities"][1]["steps"][1]="Murid melengkapkan lima ruang dalam cerita berpandukan gambar."
            r["activities"][1]["steps"][2]="Murid menulis semula cerita berpandu mengikut urutan proses."
            r["activities"][2]["steps"][1]="Pasangan menyemak lima isian, urutan dan penggunaan kata."
        elif n==148:
            r["activities"][1]["steps"][0]="Guru membimbing murid meneliti dua contoh ayat dan empat ruang pada BT2 m/s 60."
            r["activities"][1]["steps"][1]="Murid melengkapkan empat ruang sumber dengan jenis ayat yang sesuai."
            r["activities"][1]["steps"][2]="Murid menambah latihan guru hingga menghasilkan tiga ayat tunggal dan tiga ayat majmuk."
        elif n==150:
            r["activities"][0]["steps"][2]="Guru memilih tiga ayat majmuk yang jelas daripada cerita dan satu contoh tambahan ciptaan guru."
        elif n==153:
            r["activities"][1]["steps"][0]="Guru merujuk panduan irama Tanya Sama Pokok pada BT2 m/s 67; audio belum disahkan."
        elif n==158:
            r["criteria"]="Menyanyikan dua rangkap dengan sebutan tepat sambil bertepuk tangan mengikut rentak lagu."
            r["activities"][1]["steps"][0]="Guru merujuk panduan irama Jong Jong Inai pada BT2 m/s 72; audio belum disahkan."
            r["activities"][1]["steps"][2]="Murid berlatih bertepuk tangan mengikut rentak lagu."
            r["activities"][2]["steps"][0]="Murid menyanyikan dua rangkap sambil bertepuk tangan mengikut rentak."
            r["activities"][2]["steps"][2]="Guru menilai sebutan, ketepatan rentak tepukan dan kefahaman mesej."
        elif n==159:
            r["criteria"]="Mengenal pasti enam kata ganda yang sah dan bercerita secara lisan menggunakan empat ayat yang sesuai."
            r["activities"][0]["steps"][2]="Guru membimbing pembentukan kata ganda daripada bank kata BT2 m/s 73 dan contoh tambahan yang dilabel."
            r["activities"][1]["steps"][2]="Murid merancang cerita lisan empat ayat menggunakan kata ganda berdasarkan gambar."
            r["activities"][2]["steps"][0]="Murid menyebut enam contoh dan bercerita kepada pasangan."
        elif n==162:
            r["activities"][0]["steps"][1]="Murid memilih dua kesalahan setiap kategori daripada petikan asal BT2 m/s 77 dengan bimbingan guru."
        else:
            r["criteria"]="Mengenal pasti enam kata ganda yang sah dan menghasilkan karangan pendek empat ayat menggunakan kata ganda mengikut konteks."
            r["activities"][0]["steps"][2]="Guru membimbing murid memilih enam contoh daripada petikan dan kata rangsangan sumber."
            r["activities"][1]["steps"][2]="Murid membina karangan pendek empat ayat berurutan menggunakan kata ganda yang sesuai."
            r["activities"][2]["steps"][0]="Murid menyebut enam kata ganda dan membaca karangan kepada pasangan."
            r["activities"][2]["steps"][2]="Guru menilai enam contoh, penggunaan kata dan kesinambungan karangan."
    fix=last_six_overlay().get(n) or first_batch_overlay().get(n)
    if fix:
        for key in ("page","criteria","activities","remedial","extension"):
            if key in fix:r[key]=fix[key]
        if n==98:
            r.update(sp=fix["sp"].split(" — ")[0],ba_reference=fix["ba_reference"],release_hold=fix["release_hold"])
    return r

@lru_cache(maxsize=1)
def full_standard_wording():
    data=json.loads(pinned("audits/bm_kssr_y2_dskp_full_standard_wording_20261204.json","d8a4c4986c57dab9234069d3c397bcbbd9f1a90e"))
    if data["status"]!="DRAFT_STANDARD_WORDING_ONLY":raise ValueError("Unexpected standard evidence status")
    result={r["pdp"]:r for r in data["records"]}
    if set(result)!=set(sources())-set(data["excluded"]) or len(result)!=112:
        raise ValueError("Standard wording coverage mismatch")
    for n,item in result.items():
        if item["original_sp"]!=sources()[n]["sp"]:raise ValueError("Original SP identity mismatch")
    return result

def print_reference(n):
    """Use source-evidenced draft SP corrections; original RPT remains intact."""
    ref=dict(rpt_rows()[n])
    if n in early_records():
        r=print_record(n)
        if n==28:
            # Original RPT gives parent code only; BT1 printed p26 explicitly
            # gives 5.1.2(i), kata kerja aktif transitif. Narrow this one
            # draft record, never weaken the identity guard for other lessons.
            if not ref["sp"].startswith("5.1.2 — ") or not r["sp"].startswith("5.1.2 (i) — ") or r["title"]!="Rakanku Tanggungjawabku" or r["page"]!=26:
                raise ValueError("PdP028 textbook refinement mismatch")
        elif n not in (23,47) and not ref["sp"].startswith(r["sp"].split(" — ")[0]+" "):raise ValueError("Early RPT SP mismatch: "+str(n))
        ref.update(sk=r["sk"],sp=r["sp"])
        return ref
    r=sources()[n]
    if n in (87,111):
        audit=json.loads(pinned("audits/bm_kssr_y2_primary_source_reconciliation_20261204.json","5e6eba3c9f8ecff129d57a379f0e6342e6704e0e"))
        if audit["status"]!="DRAFT_SOURCE_RECONCILIATION_NOT_RELEASE":raise ValueError("Unexpected source status")
        fix=next(item for item in audit["findings"] if item["pdp"]==n)
        if fix["verified_sp"]!=r["sp"] or not ref["sp"].startswith(fix["rpt_sp"]+" "):raise ValueError("Source correction mismatch")
        ref["sp"]=fix["sp"]
    fix=last_six_overlay().get(n)
    if fix:
        ref.update(sk=fix["sk"],sp=fix["sp"])
        if n==98:ref["refs"]=fix["ba_reference"]
    elif not ref["sp"].startswith(r["sp"]+" "):
        raise ValueError("RPT SP identity mismatch before wording expansion")
    wording=full_standard_wording().get(n)
    if wording:
        ref.update(sk=wording["sk"],sp=wording["sp"])
    return ref

FOLLOWUP_DRAFTS = (58,59,60,66,68,70,77,78,79,80,91,93,112,113,149)

# Only the explicitly reviewed supplement uses these changes. The historical
# draft/admin output is unchanged, and original RPT/BA provenance is preserved.
ORDINARY_SUPPLEMENT = {2,7,13,16,22,23,26,34,35,36,43,44,47,58,59,60,66,68,71,75,77,78,80,86,87,91,92,94,98,103,111,113,130,131,149,153,158}

def ordinary_adjustments(n, r, ref, detail):
    import copy
    r, ref = copy.deepcopy(r), dict(ref)
    obj, induction, closure, emk, pak, bbm = detail
    # PBD, pengukuhan and pengayaan have no newly printed SP. Cite
    # relevant existing DSKP focus explicitly as a teacher planning mapping.
    earlier = early_records()
    full = full_standard_wording()
    mapping = {
        23: ((earlier[16]["sk"], earlier[16]["sp"]), (earlier[31]["sk"], earlier[31]["sp"])),
        47: ((earlier[40]["sk"], earlier[40]["sp"]), (full[72]["sk"], full[72]["sp"])),
        71: (("2.1 Asas membaca dan memahami", "2.1.2 (ii) — Membaca dan memahami; ayat."), (earlier[24]["sk"], earlier[24]["sp"])),
        94: ((full[72]["sk"], full[72]["sp"]), (full[73]["sk"], full[73]["sp"])),
        130: ((full[116]["sk"], full[116]["sp"]), (full[125]["sk"], full[125]["sp"])),
        131: ((full[138]["sk"], full[138]["sp"]),),
    }
    if n in mapping:
        pairs = mapping[n]
        ref["sk"] = "; ".join(dict.fromkeys(x[0] for x in pairs))
        ref["sp"] = "; ".join(x[1].rstrip(".") for x in pairs) + ". (Pengukuhan/penilaian: pemetaan kemahiran terdahulu, tiada SP baharu.)"
    if n == 16:
        r["criteria"] = "Membaca empat perkataan tugas dan empat ayat dengan betul serta memadankan empat ahli keluarga dengan tugas masing-masing."
        obj = "Pada akhir PdP, murid dapat " + r["criteria"][0].lower() + r["criteria"][1:]
        r["activities"][2]["steps"][0] = "Murid membaca empat perkataan dan empat ayat berkaitan secara individu."
        r["activities"][2]["steps"][1] = "Guru menyemak bacaan serta empat padanan nama-tugas."
    if n == 58:
        r["activities"][0]["steps"][0] = "Guru mengimbas poster pemakanan BT1 m/s 50."
    if n in (75,80,103,153,158):
        tune = {75:"Kenek-kenek Udang",80:"Kenek-kenek Udang",103:"Can Mali Can",153:"Tanya Sama Pokok",158:"Jong Jong Inai"}[n]
        r["activities"][1]["steps"][0] = "Guru merujuk irama "+tune+" dalam buku teks dan memodelkan nyanyian mengikut rentak."
        bbm = bbm.split(", seni kata")[0] + ", seni kata dan bimbingan irama oleh guru."
        if n in (75,103):
            obj = "Pada akhir PdP, murid dapat menyanyikan satu rangkap dengan sebutan dan intonasi sesuai serta aksi mengikut lirik."
    if n == 92:
        # Distinct follow-up: apply the same story's values to new situations.
        r["criteria"]="Menyatakan dua nilai daripada cerita berserta bukti serta memberikan dua contoh amalan nilai dalam situasi baharu."
        obj="Pada akhir PdP, murid dapat menyatakan dua nilai dan bukti daripada cerita serta dua contoh amalan nilai."
        r["activities"]=[
          {"title":"Imbas nilai cerita","steps":["Murid membaca semula cerita BT1 m/s 76.","Murid memilih dua nilai berdasarkan tindakan watak.","Murid menandakan satu bukti bagi setiap nilai."]},
          {"title":"Aplikasi nilai","steps":["Guru memberikan dua kad situasi rekaan guru.","Murid memadankan nilai dengan situasi yang sesuai.","Murid menjelaskan satu amalan bagi setiap situasi."]},
          {"title":"Semak pemahaman","steps":["Murid menyatakan dua nilai berserta dua bukti daripada cerita.","Murid menerangkan dua amalan dalam situasi tambahan.","Guru menilai padanan nilai, bukti dan amalan serta membimbing pembetulan."]}]
        r["remedial"]="Padankan kad nilai dengan dua tindakan watak menggunakan bimbingan guru."
        r["extension"]="Murid mencadangkan satu amalan nilai lain di rumah."
    if n == 111:
        r["criteria"]="Melengkapkan enam ruang pilihan daripada petikan dan mengelaskan empat contoh bentuk kata dengan tepat."
        r["activities"][1]["steps"][1]="Murid melengkapkan enam ruang pilihan daripada petikan."
    if n == 149:
        r["criteria"]="Membina enam ayat mengikut urutan gambar, termasuk sekurang-kurangnya dua ayat tunggal dan dua ayat majmuk."
        obj="Pada akhir PdP, murid dapat " + r["criteria"][0].lower() + r["criteria"][1:]
        r["activities"][1]["steps"][2]="Murid memastikan sekurang-kurangnya dua ayat tunggal dan dua ayat majmuk."
        r["activities"][2]["steps"][1]="Pasangan menyemak urutan serta kedua-dua jenis ayat."
    return r, ref, (obj, induction, closure, emk, pak, bbm)

def draft_word(n, teacher_payload=None, ordinary_release=False):
    # Accept only the existing validated Web form fields. Blank by default.
    fields=parse_teacher_fields({} if teacher_payload is None else teacher_payload)
    if type(n) is not int or n not in render_numbers():raise ValueError("Only reviewed draft metadata may be rendered")
    r=print_record(n); ref=print_reference(n)
    if norm(r["title"])!=ref["title"]:raise ValueError("RPT title mismatch")
    if r["unit"].replace("Unit ","U",1) not in ref["theme_unit"]:raise ValueError("Unit mismatch")
    detail=(tuple(r[k] for k in ("objective","induction","closure","emk","pak21","bbm")) if n in early_records() else DETAIL[n])
    if ordinary_release and n in ORDINARY_SUPPLEMENT:
        r, ref, detail = ordinary_adjustments(n, r, ref, detail)
    obj,induction,closure,emk,pak,bbm=detail
    d=Document();sec=d.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.25)
    sec.top_margin=Cm(1.2);sec.bottom_margin=Cm(1.15)
    sec.footer_distance=Cm(.45)
    ft=sec.footer.paragraphs[0];ft.alignment=1
    run=ft.add_run("DRAF SEMAKAN — BUKAN UNTUK EDARAN"+(" | Komponen BM sahaja; PKJR belum disahkan" if "+ PKJR" in r["title"] else "")+(" | Melodi belum disahkan" if n in (75,80,103,107,112,153,158) else "")+(" | Sesi susulan belum disahkan" if n in FOLLOWUP_DRAFTS or n in (2,7,13,17,22,34,35,36,43,44) else "")+(" | Padanan akhir belum diluluskan" if n in last_six_overlay() or n in early_records() else ""));run.font.size=Pt(8)
    normal=d.styles["Normal"];normal.font.name="Arial";normal.font.size=Pt(9)
    normal.paragraph_format.space_after=Pt(0)
    title=d.add_paragraph();title.alignment=1;title.paragraph_format.space_after=Pt(8)
    run=title.add_run("RANCANGAN PENGAJARAN HARIAN");run.bold=True;run.font.size=Pt(14)
    head=_table(d,1,(11.6,6.9));left,right=head.rows[0].cells
    _xml(right._tc.get_or_add_tcPr(),"shd",{"fill":COLOR})
    for i,(label,value) in enumerate((("Subjek","Bahasa Melayu SK"),("Tahun","2"),("Tema",r["theme"]),("Unit",r["unit"]),("Tajuk",r["title"]),("Kemahiran",("Pentaksiran / Pengukuhan" if n in (23,47) else last_six_overlay()[n]["skill"] if n in last_six_overlay() else SKILLS[r["sp"][0]])))):
        p=_p(left,label,bold=True,size=11,before=0,after=1,line=1,first=i==0)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(75.1))
        run=p.add_run("\t: "+value);run.bold=False;run.font.size=Pt(11)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    for label in ("Kelas:","Tarikh:","Masa:","Bil. Murid:"):
        value=fields[label]
        _p(right,label+(" "+value if value else ""),before=0,after=1)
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
    reflection=fields["_reflection"] if fields["_reflection_mode"]=="manual" else reflection_text(r["criteria"])
    _p(footer.cell(1,1),reflection,first=True)
    b=BytesIO();d.save(b);return b.getvalue()
