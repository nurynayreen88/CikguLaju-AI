# SYARAT TETAP — Format RPH Premium CikguLaju

**Diluluskan oleh pemilik: 21 November 2026.**
**Status: WAJIB untuk semua RPH sedia ada yang disentuh dan setiap subjek/tahun/program baharu.**

Dokumen ini ialah kontrak reka bentuk dan penerimaan RPH Word/PDF CikguLaju, **bukan** arahan mengubah secara pukal atau menulis semula kandungan yang telah sah. Gunakan bersama `AGENTS.md`, fail konfigurasi `docs/rph_premium_contract_20261121.json`, dan ujian CI. Sebarang penyimpangan memerlukan keputusan pemilik serta rekod audit.

## 1. Ukuran dan susun atur yang mesti kekal

1. **SATU REKA BENTUK KOTAK UNTUK SEMUA SUBJEK:** RPH setiap subjek/tahun/program mempunyai susunan bahagian, bingkai, gaya dan penjajaran luar yang sama: kepala/identiti dan maklumat guru, maklumat PdP dan SK/SP, aktiviti, pemulihan/pengayaan serta refleksi. **Semua kotak utama dalam SATU RPH mesti mempunyai tepi luar kiri/kanan yang sejajar tepat dan lebar keseluruhan yang sama.** Hanya kandungan, bahasa, warna lembut mengikut subjek dan bilangan baris mengikut keperluan PdP boleh berubah. Pembahagian lajur dalaman mengikut fungsi boleh berbeza tanpa mengubah bingkai luar. **Tiada subjek dikecualikan daripada kesamaan bentuk dan lebar kotak.**
2. Dokumen **A4**, margin profesional dan jadual formal dengan garisan kemas. Jangan potong isi untuk memaksa satu halaman; jika isi pelajaran yang sah memerlukan halaman tambahan, pastikan tiada teks terpotong, jadual tidak keluar margin dan sambungan kemas. Saiz fizikal Word dan PDF boleh berbeza kerana margin: wajib **sama lebar di dalam dokumen masing-masing**, bukan semestinya sama bilangan mm antara Word dan PDF.
3. **SATU-SATUNYA PERBEZAAN ARAH:** RPH semua subjek menggunakan arah biasa kiri-ke-kanan (**LTR**), **kecuali Pendidikan Islam (Jawi) dan Bahasa Arab (Arab) menggunakan kanan-ke-kiri (RTL)**. Ini ialah **pencerminan arah susunan teks, label, penjajaran dan urutan kolum yang perlu**, **bukan kebenaran menggunakan lebar, gaya kotak, hierarki atau reka bentuk berlainan**. Kotak kepala/identiti dan maklumat guru (Kelas, Tarikh, Hari jika wujud, Masa dan Bilangan Murid), maklumat PdP, aktiviti dan refleksi mesti mempunyai struktur dan garis luar yang setara. **Susunan kepala wajib dicerminkan:** Untuk semua subjek biasa/LTR, **kotak kecil maklumat guru di sebelah KANAN** dan **kotak besar identiti pelajaran di sebelah KIRI**; untuk **Pendidikan Islam (Jawi) dan Bahasa Arab (Arab)**, **kotak kecil maklumat guru di sebelah KIRI** dan **kotak besar identiti pelajaran di sebelah KANAN**. Kedua-dua susunan mesti membentuk satu bingkai atas yang sama lebar dengan jadual di bawah, bukan dua kotak yang berlainan tepi. Gunakan label Jawi/Arab yang betul dan uji Word/PDF dengan arah RTL sebenar. Jangan paksa adapter LTR kepada tulisan RTL.
4. **Medan maklumat guru yang tidak diisi mesti kosong betul-betul**: tiada `____`, `—`, tarikh rekaan atau placeholder dalam medan Kelas/Tarikh/Hari/Masa/Bilangan Murid. Jangan kosongkan data yang memang pengguna sudah isi.
5. Pastel **lembut mengikut subjek**, tidak terlalu terang. Kotak, font, spacing, label, pemisahan aktiviti, dan warna kekal profesional. Aktiviti 1/2/3 berjudul **bold pada baris baharu**, diikuti ayat lengkap yang menerangkan tindakan guru dan murid.
6. Pastikan bahagian penting yang berkenaan tidak hilang: deskripsi **SK/SP** daripada sumber disahkan, objektif, kriteria kejayaan, pengetahuan sedia ada, BBM, EMK/Nilai, KBAT, PAK21, PBD/pentaksiran, set induksi, aktiviti, penutup, pemulihan/pengayaan dan refleksi **auto/manual**. Tiada label dalaman `draf`, `produksi` atau `RPT` yang tersalah dimasukkan dalam RPH pengguna.
7. **Word dan PDF mesti setara dari segi kandungan dan struktur utama**, walaupun kaedah pembinaan fail berbeza. Jangan mengubah arahan buku teks, SK/SP, susunan Lesson/PdP, pautan audio, atau kandungan asal hanya untuk membaiki bentuk.


### Peraturan paparan refleksi (22 November 2026)

- **Label yang dicetak pada RPH hanyalah `Refleksi`** (atau padanan bahasa tulisan RPH). Jangan cetak `(Auto / Manual)`, `(Automatik / Manual)`, `mod automatik` atau nama kawalan UI pada dokumen Word/PDF. Pilihan Auto/Manual tetap boleh muncul pada halaman Web untuk memilih cara mengisi refleksi.
- Gunakan fon, saiz, jarak baris dan penjajaran yang **sama seperti kandungan jadual**. Tinggi kotak refleksi mengikut bilangan baris sebenar, tanpa menetapkan ruang kosong besar untuk refleksi automatik; refleksi manual yang panjang mesti mengembang dengan selamat tanpa memotong teks.
- **Kandungan refleksi dan aktiviti asal tidak diubah**, termasuk teks refleksi manual guru. Laksanakan ujian Word/PDF bagi setiap penjana berasingan; adapter label pada baris native tidak membuktikan semua penjana khusus atau Web sudah memenuhi syarat.

### Peraturan paparan nama mata pelajaran (21 November 2026)

**Nama mata pelajaran, tahun dan identiti pelajaran dipaparkan di bahagian kepala RPH sahaja.** Jangan ulang baris `Mata Pelajaran` / `Subject` / `مات ڤلاجرن` / `المادة` dalam jadual maklumat PdP/SK/SP di bawah. Buang baris pendua sahaja; **jangan** buang nilai subjek/tahun/tajuk pada kepala atau mengubah SK/SP, objektif, aktiviti dan refleksi. Kekalkan susunan awal yang diluluskan: kotak kecil guru di **kanan** untuk LTR dan di **kiri** untuk Pendidikan Islam/Jawi serta Bahasa Arab/Arab RTL; lebar keseluruhan kotak atas dan bawah mesti kekal sejajar, dengan garisan penuh dan tiada teks terpotong. Periksa Word **dan** PDF untuk setiap laluan muat turun sebelum menandakan `LIVE DISAHKAN`.

## 2. Kontrak teknikal semasa (bukan pembenaran untuk override semua subjek)

- **Word native LTR yang diaudit (kotak kanan pendek):** sembilan subjek dalam `docs/rph_premium_contract_20261121.json`. Adapter yang sedia ada menyusun semula 3 jadual lama kepada **4 kotak**: kepala, maklumat PdP, aktiviti, refleksi. Lebar keempat-empat jadual disamakan berdasarkan kawasan cetak A4, maksimum `10630` twips untuk template tersebut. Tetapkan `tblW`, `tblGrid`, `tcW`, indent sifar dan penjajaran yang seragam. Simpan semua teks sumber.
- **PDF native LTR yang diaudit (kotak kanan pendek):** sembilan subjek yang sama. Bina kepala dua lajur dengan **objek Paragraph asal**. Lebar luar kepala, maklumat PdP, aktiviti dan refleksi ialah **172 mm** untuk template ini; sahkan koordinat garis yang betul pada PDF hasil render. **Jangan** padam/raster/overlay teks lama. Jika struktur sumber bukan 7 flowable dengan saiz jadual yang disahkan, pulangkan reka bentuk asal (fail-closed).
- **Pelaksanaan berasingan, bukan reka bentuk berasingan:** Sains, DLP dan PPKI kekal **LTR** dan **mesti mematuhi reka bentuk kotak sama**; penjana sedia ada boleh berbeza secara teknikal, dan hanya dibetulkan jika hasil sebenar tidak sejajar. Pendidikan Islam/Jawi dan Bahasa Arab/Arab sahaja menggunakan **RTL**, tetapi **bingkai/kotak luar tetap sama**. Jangan timpa penjana format khusus dengan adapter LTR kerana boleh merosakkan teks, SK/SP atau fon. Audit Word dan PDF setiap laluan, dan betulkan jurang secara selamat.
- **Pengembangan:** Untuk subjek baharu, cabang KSSR/KP2027, SJKC/SJKT, bahan PPKI/DLP dan mana-mana penjana Web/Telegram yang berbeza, syarat visual yang sama terpakai. **Jangan anggap lulus** semata-mata kerana subjek mempunyai warna pastel atau penjana umum telah LIVE. Daftarkan laluan dan keputusan audit, kemudian lakukan pembetulan yang khusus untuk penjana itu sahaja.

## 3. Pintu kelulusan sebelum sesuatu subjek/tahun/penjana ditandakan SIAP

- [ ] Kenal pasti penjana serta sumber kurikulum sebenar (Tahun/Subjek/Lesson/PdP/SK/SP dan buku/DSKP/RPT/SOW bila berkaitan).
- [ ] Jana **Word dan PDF sebenar daripada penjana berkenaan** atau ujian setara yang jelas dilabel sebagai ujian, termasuk satu contoh medan maklumat guru kosong. Jangan gunakan kuota pengguna untuk QA tanpa kebenaran.
- [ ] Sahkan **kotak pendek di KANAN untuk LTR, kotak pendek di KIRI untuk PI/BA RTL**, dengan kotak besar di sebelahnya; periksa **kesamaan susun atur semua kotak untuk semua subjek**: A4, garis kiri/kanan, lebar kepala/aktiviti/refleksi, kedudukan kepala guru, panjang aktiviti dan warna. Untuk Pendidikan Islam dan Bahasa Arab, semak **hanya perbezaan arah RTL** serta label/tulisan; jangan terima reka bentuk kotak lain. Contoh sukar/panjang mesti tidak terpotong.
- [ ] Bandingkan teks sebelum/selepas termasuk SK/SP, aktiviti, refleksi dan bilangan halaman yang wajar. Pastikan tiada penggantian kandungan atau pautan.
- [ ] Ujian automatik khusus lulus **dan** audit visual Word/PDF lulus. Kemas kini matriks audit/isu dengan bukti, lalu gabung PR.
- [ ] Sahkan Render deploy dan janaan/muat turun laluan pengguna yang berkaitan sebelum menulis **LIVE DISAHKAN**. Kod digabung ke `main` tidak sama dengan bukti semua laluan Web sudah LIVE.

## 4. Status pada tarikh syarat disimpan

- **Penjana native sembilan subjek LTR:** penambahbaikan kepala dua kolum (kotak guru kecil kanan) dan kotak sejajar telah di-merge serta disahkan LIVE pada servis Telegram Render. Ujian automatik lulus. **Bukan** pengesahan untuk setiap laluan Web atau setiap Tahun/Lesson.
- **Sains, DLP, PPKI, Pendidikan Islam, Bahasa Arab:** format asal dilindungi; audit keseragaman Word/PDF dan contoh subjek masih **BELUM LENGKAP**.
- **Laluan Web alternatif:** berbeza mengikut `selected.source` (BM native, verified RPT master, Sejarah/RBT, sequence, English integrated, PPKI, SJKC/SJKT, provisional). Audit per-laluan **BELUM LENGKAP**; jangan guna label SIAP berdasarkan ujian penjana umum.
- Pusat penjejakan baki: GitHub issue **#1182**. Rekod status selepas setiap fasa dalam `docs/LOG_KEMASKINI_BAHAN.md`.

## Keperluan pematuhan untuk setiap penjana baharu

1. Daftarkan laluan `Tahun → Subjek → Lesson/PdP → Word/PDF` termasuk bahasa/direction; identiti subjek sekali di kepala, guru di kanan bagi LTR dan kiri bagi PI/BA RTL.
2. Beri ujian fail sumber **dan** fail sebenar (bukan hanya menguji fail HTML contoh). Untuk DLP/PPKI bersama, gunakan `web/rph_premium_readback_20261121.py`; jika struktur empat kotak tidak dipenuhi, jadikan kegagalan ujian sebagai status HOLD, bukan membuat perubahan automatik membuta tuli.
3. Semak garis luar kiri/kanan pada A4, ketiadaan placeholder kelas/tarikh/masa, warna pastel, aktiviti lengkap dan teks SK/SP serta refleksi tanpa pengguguran.
4. Laluan lain seperti Sains native, RPH PI PDF, Bahasa Arab DRAF/PDF, PPKI komponen lain dan SJKC/SJKT mesti diuji secara berasingan. Jangan menandakan semua sebagai seragam berdasarkan pembina DLP atau sembilan subjek biasa sahaja.

## 5. Peraturan masa depan

**Tidak boleh merendahkan piawaian ini apabila menambah subjek/tahun baharu.** Jika subjek baharu menggunakan template lain, templat itu perlu memenuhi *hasil visual dan kandungan* yang sama dengan cara selamat untuk bahasa/formatnya sendiri. Simpan dalam PR + CI + matriks audit sebelum penerbitan; jangan buat full replace atau operasi pukal yang berisiko pada RPH sedia ada.

## Arahan pemilik — 1 Disember 2026: pemulihan format sebelum audit

- Rujukan asal: PR #1352 (merge 1bd2fcf317175c35f6981a612b00cd48a515f154, 23 November 2026) dan kontrak 21–22 November. Kekalkan empat kotak, lebar luar sejajar, warna pastel asal, tajuk tengah dan paksi label/nilai. Jangan rollback keseluruhan aplikasi atau membuang pembetulan isi.
- Audit kandungan tidak dibenarkan mengubah gaya. Audit gaya tidak dibenarkan mengubah kandungan. Kunci kandungan dan kelulusan lima padanan SK/SP Matematik Tahun 2; jangan ulang audit kandungan tanpa perubahan kandungan.
- Untuk SK LTR, kotak identiti besar di KIRI: Mata Pelajaran, Tahun/Tingkatan dan Tajuk, semuanya 11 pt; nilai subjek, tahun dan tajuk biasa (tidak bold). Kotak kecil guru di KANAN: Kelas, Tarikh, Hari, Masa, Bilangan Murid, semuanya 9 pt. Label dan nilai menggunakan paksi tetap masing-masing. Isi, label jadual dan refleksi 9 pt; label dan tajuk aktiviti boleh bold. Tajuk utama kekal mengikut template asal. PI/BA RTL kekalkan arah khusus yang diluluskan.
- Refleksi: label Refleksi sahaja; font, jarak dan tinggi mengikut isi sebenar seperti jadual asal. Refleksi automatik berkaitan kriteria sebenar; teks manual guru dipelihara; medan guru kosong tanpa garis isian. Jangan kecilkan font untuk memaksa satu halaman.
- Word merupakan dokumen induk. PDF pengguna hendaklah hasil penukaran Word yang sama, bukan penjana reka bentuk PDF berasingan. Uji perubahan reka bentuk/penukaran sahaja menggunakan bukti kandungan sedia ada. Penerbitan hanya selepas penukaran dan muat turun sebenar disahkan; jangan tandakan CI sebagai LIVE.
- Keutamaan: semua subjek SK dahulu, batch Tahun 2–6, RPH biasa dan 5P; terbitkan setiap batch yang lulus tanpa menunggu kerja subjek lain. Jangan ubah bahan produksi yang sudah baik.

Status: arahan pemilik direkodkan pada cabang calon, bukan bukti pelaksanaan atau deploy.

### Tiga jadual isi RPH — pembetulan arahan pemilik 1 Disember 2026

Kekalkan kotak maklumat atas dan TIGA jadual isi: (1) SK/SP hingga Pentaksiran; (2) Set Induksi, Aktiviti Utama dan Penutup atau fasa 5P; (3) Pemulihan / Pengayaan bersama dalam satu baris, diikuti baris Refleksi dalam jadual yang sama. Jarak antara jadual 1 dan 2 mesti sama dengan jarak antara jadual 2 dan 3. Semua bingkai sama lebar dan sejajar. Setiap SP bermula pada baris baharu, sejajar mengikut arah bahasa, dengan kod dan deskripsi penuh dipelihara. Kekalkan warna, font, penjarakan dan isi yang diluluskan. Jangan pecahkan Pemulihan/Pengayaan atau Refleksi menjadi jadual tambahan. Contoh `RPH_Matematik_T2_PdP001_Tiga_Jadual.docx` telah dirender satu halaman A4. PDF ditukar daripada Word. Pembetulan ini menggantikan arahan lima jadual sebelumnya; belum dilaksanakan dalam produksi.

### Format induk muktamad — diluluskan pemilik 1 Disember 2026

Rujukan visual muktamad: RPH_Matematik_T2_PdP001_Refleksi_Baris_Baharu.docx dan PDF hasil penukaran Word. Pemilik mengesahkan contoh ini dengan arahan “ok cun. teruskan ikut format ni”. Ketetapan ini menggantikan contoh pertengahan yang bercanggah.

- Kotak identiti dan maklumat guru menggunakan pastel sama mengikut subjek; label jadual sewarna, ruang isi putih. Kekalkan empat kotak keseluruhan (satu kepala dan tiga jadual isi), lebar sejajar dan jarak antara jadual seragam. Jangan pecahkan Pemulihan / Pengayaan dan Refleksi kepada jadual tambahan.
- Font panel identiti LTR 11 pt, nilai tidak bold; panel guru dan isi 9 pt; tajuk utama tengah; label fasa dan tajuk aktiviti bold. Kekalkan penjajaran label/nilai dan spacing contoh. PI/BA kekalkan arah tulisan yang telah diluluskan.
- SK dan SP lengkap mengikut sumber, setiap kod berlainan pada baris sendiri. Ayat induk SP yang mempunyai pecahan (i), (ii), (iii) dipaparkan sekali sahaja, kemudian setiap pecahan pada baris sendiri tanpa kehilangan deskripsi atau kod. Tiada pengulangan induk.
- Aktiviti khusus berdasarkan tajuk, SK/SP dan sumber buku. Tajuk Aktiviti 1, 2, 3 kekal bold; setiap tindakan guru/murid ialah langkah bernombor pada baris sendiri. Nombor bermula semula pada 1 bagi setiap aktiviti. Prinsip sama bagi fasa RPH 5P.
- Refleksi automatik menggunakan kriteria kejayaan sebenar; ayat murid belum/tidak menguasai bermula pada baris baharu, diikuti tindakan susulan khusus. Refleksi manual guru tidak diubah.
- Word ialah induk; PDF dihasilkan terus daripada Word. Pelihara isi yang sudah disahkan; jangan audit akademik semula semata-mata untuk pembetulan susun atur. Selesaikan secara batch besar KSSR SK Tahun 2–6, RPH biasa dan 5P. Jangan ubah lagi reka bentuk diluluskan tanpa arahan pemilik.

Status: contoh tempatan diluluskan; integrasi dan penerbitan sebenar masih memerlukan pengesahan. Tiada kelulusan produksi palsu.

### Penulisan standard dan kriteria kejayaan — arahan pemilik 1 Disember 2026

- Dalam sel berlabel Standard Kandungan dan Standard Pembelajaran, papar kod dan deskripsi penuh sahaja. Jangan ulang awalan `SK` atau `SP`; jangan buang kod, pecahan atau deskripsi.
- Kriteria kejayaan mestilah ayat jelas, boleh diukur dan berkaitan tugasan sebenar. Jangan papar `Sasaran 3/4` sahaja. Contoh PdP 001 Matematik Tahun 4: `Murid menjawab sekurang-kurangnya 3 daripada 4 soalan berkaitan nilai nombor dengan betul.` Pentaksiran menggunakan `Sekurang-kurangnya 3 daripada 4 jawapan betul.` Kekalkan sasaran asal yang disahkan; jika tiada, semak tugasan sebenar dan jangan reka bilangan. Terpakai pada RPH biasa dan 5P. Jangan ubah format lain.
- Contoh Tahun 4 PdP 001 telah dibetulkan secara tempatan dan dirender satu halaman; belum menjadi pengesahan produksi.

### Hierarki tema, unit dan tajuk — arahan pemilik 1 Disember 2026

- Jangan cetak nombor Lesson/PdP atau ID sesi dalam RPH biasa dan 5P. Nombor itu hanya untuk pemilihan bahan dan padanan sumber dalaman. Jangan buang ID daripada katalog atau mengubah tempoh sesi sebenar.
- Buang baris/kotak Unit/PdP daripada jadual isi. Jika tema/unit wujud dalam sumber, letak bersama tajuk dalam panel identiti atas, selepas Mata Pelajaran dan Tahun/Tingkatan. Susun daripada skop kurikulum paling umum kepada paling khusus berdasarkan hubungan sebenar tema, unit dan tajuk; jangan paksa susunan nama medan jika hierarki sumber berbeza. Jika tiada tema/unit, jangan tambah medan kosong atau reka maklumat. Elakkan pengulangan tajuk. Kekalkan nombor unit kurikulum yang sah, bukan nombor sesi.
- Kekalkan font 11 pt panel identiti, nilai biasa, label bold dan arah bahasa. Tiga jadual isi, warna, jarak dan semua kandungan akademik lain kekal. Contoh tempatan `RPH_Matematik_T4_Format_Tanpa_Nombor_PdP.docx` dan PDF daripada Word dirender satu halaman. Belum dilaksanakan pada semua penjana produksi.
