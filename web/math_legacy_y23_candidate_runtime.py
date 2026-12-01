"""Private Maths SK Y2/Y3 candidate runtime, never imported by production startup.

Extracted from the pinned native audit. No automatic activation, database
mutation, publishing or academic approval. All content remains QA_HOLD.
"""
import hashlib
import json
import re
from pathlib import Path

PIN="1ca403698362ceddc850b0ac8f0aab758920bd48"

Y2_NUMBER_SUPPORT = {
    "MT2-PDP-001": {
        "title": "Kenali Nombor",
        "emk": "Bahasa: sebutan nombor; yakin dan teliti.",
        "pak21": "Padanan kad berpasangan; semak sebutan rakan.",
        "pemulihan": "Baca kad 120 dan 205 dengan bimbingan.",
        "pengayaan": "Sebut 608 dan 860; jelaskan perbezaan."
    },
    "MT2-PDP-002": {
        "title": "Kenali Nombor",
        "emk": "Bahasa: nama nombor; kerjasama.",
        "pak21": "Padan angka-perkataan dan semak bersama.",
        "pemulihan": "Padankan 105 dan 150 dengan nama diberi.",
        "pengayaan": "Bina dua kad angka-nama yang mudah dikelirukan."
    },
    "MT2-PDP-003": {
        "title": "Tulis Nombor",
        "emk": "Bahasa: ejaan nama nombor; ketelitian.",
        "pak21": "Semak silang tulisan angka dan perkataan.",
        "pemulihan": "Tulis 120 dan 305 berpandukan kad nama.",
        "pengayaan": "Tulis 907 dan 970 dalam perkataan tanpa kad."
    },
    "MT2-PDP-004": {
        "title": "Nilai Nombor",
        "emk": "Nilai murni: cermat mengira blok.",
        "pak21": "Bina model nombor dan terangkan kuantiti.",
        "pemulihan": "Bina 125 dengan blok ratus, puluh dan sa.",
        "pengayaan": "Bina 704 dengan abakus dan blok; banding."
    },
    "MT2-PDP-005": {
        "title": "Nilai Nombor",
        "emk": "Nilai murni: jujur menyemak padanan.",
        "pak21": "Permainan memori kad model dan angka.",
        "pemulihan": "Padankan model 230 dan 203 dengan kad.",
        "pengayaan": "Lukis model 506 dan sediakan kad padanan."
    },
    "MT2-PDP-006": {
        "title": "Nilai Tempat dan Nilai Digit",
        "emk": "Nilai murni: ketelitian merekod nilai.",
        "pak21": "Banding nilai digit sama pada dua kad.",
        "pemulihan": "Label digit 4 dalam 245 dan 425 pada carta.",
        "pengayaan": "Bina dua nombor dengan digit 7 bernilai 70 dan 700."
    },
    "MT2-PDP-007": {
        "title": "Nilai Tempat dan Nilai Digit",
        "emk": "Nilai murni: sabar menyemak sifar.",
        "pak21": "Tukar kedudukan digit dan bincang nilainya.",
        "pemulihan": "Susun blok 203; label tempat puluh kosong.",
        "pengayaan": "Banding nilai digit 6 dalam 606 dan 660."
    },
    "MT2-PDP-008": {
        "title": "Cerakin Nombor",
        "emk": "Nilai murni: cermat menulis cerakin.",
        "pak21": "Bina model dan semak dua bentuk cerakin.",
        "pemulihan": "Cerakinkan 243 menggunakan blok asas.",
        "pengayaan": "Bina nombor daripada 800+5; tulis dua cerakin."
    },
    "MT2-PDP-009": {
        "title": "Banding Nombor",
        "emk": "Nilai murni: menghormati alasan rakan.",
        "pak21": "Banding kad nombor; jelaskan digit penentu.",
        "pemulihan": "Banding 120 dan 210 dengan carta nilai tempat.",
        "pengayaan": "Cipta pasangan nombor yang hanya berbeza pada sa."
    },
    "MT2-PDP-010": {
        "title": "Susun Nombor",
        "emk": "Nilai murni: kerjasama dan tertib.",
        "pak21": "Susun kad bersama; terangkan arah urutan.",
        "pemulihan": "Susun 210,120,201 dengan garis nombor.",
        "pengayaan": "Susun 509,590,905,950 dalam kedua-dua tertib."
    },
    "MT2-PDP-011": {
        "title": "Bilang Nombor",
        "emk": "Nilai murni: tekun melengkapkan urutan.",
        "pak21": "Rakan pilih sela dan semak turutan lisan.",
        "pemulihan": "Lengkapkan 100,110,120,___ dengan garis nombor.",
        "pengayaan": "Cipta urutan menurun bersela 8; rakan lengkapkan."
    },
    "MT2-PDP-012": {
        "title": "Anggar Nombor",
        "emk": "Nilai murni: jujur membuat anggaran.",
        "pak21": "Banding bekas rujukan; beri alasan anggaran.",
        "pemulihan": "Banding bekas hampir separuh daripada 100 pembilang.",
        "pengayaan": "Anggar set baharu dengan dua rujukan; beri alasan."
    },
    "MT2-PDP-013": {
        "title": "Bundar Nombor",
        "emk": "Nilai murni: teliti memilih nilai terdekat.",
        "pak21": "Think-Pair-Share: banding jarak pada garis nombor.",
        "pemulihan": "Bundarkan 232 dan 237 pada garis bernombor.",
        "pengayaan": "Bina tiga nombor yang dibundarkan kepada 600."
    },
    "MT2-PDP-014": {
        "title": "Bundar Nombor",
        "emk": "Nilai murni: yakin dan teliti memberi alasan.",
        "pak21": "Permainan kad: rakan menyemak sempadan.",
        "pemulihan": "Tandakan 649, 650 dan 651 pada garis ratus.",
        "pengayaan": "Cari semua nombor yang dibundarkan kepada 360."
    },
    "MT2-PDP-015": {
        "title": "Pola Nombor",
        "emk": "Nilai murni: tekun menyemak pola.",
        "pak21": "Padanan kad: jelaskan beza berturutan.",
        "pemulihan": "Guna petak nombor untuk sela dua dan lima.",
        "pengayaan": "Bina dua pola berbeza yang bermula dengan 500."
    },
    "MT2-PDP-016": {
        "title": "Pola Nombor",
        "emk": "Nilai murni: kreatif, tekun dan bekerjasama.",
        "pak21": "Cabaran pasangan: cipta pola untuk rakan.",
        "pemulihan": "Lengkapkan 216,219,__,225 dengan jalur nombor.",
        "pengayaan": "Bina pola menurun tujuh-tujuh dari 604."
    },
    "MT2-PDP-017": {
        "title": "Selesaikan",
        "emk": "Bahasa: fahami kehendak soalan; ketelitian.",
        "pak21": "Think-Pair-Share: bentang langkah penyelesaian.",
        "pemulihan": "Bina 704 dengan kad ratus, puluh dan sa.",
        "pengayaan": "Cipta masalah nombor terbesar dengan tiga digit."
    },
    "MT2-PDP-018": {
        "title": "Santai Minda",
        "emk": "Nilai murni: kerjasama dan yakin mencuba.",
        "pak21": "Jelajah stesen: semak hasil pasangan.",
        "pemulihan": "Ulang stesen bagi kemahiran yang belum tepat.",
        "pengayaan": "Bina kad cabaran yang menggabungkan dua kemahiran."
    },
    "MT2-PDP-019": {
        "title": "Tambah Dua Nombor",
        "emk": "Nilai murni: ketelitian memilih operasi.",
        "pak21": "Semak pasangan: buktikan jumlah dengan model.",
        "pemulihan": "Bina 120+6 menggunakan blok asas.",
        "pengayaan": "Cipta situasi bagi setiap simbol operasi."
    },
    "MT2-PDP-022": {
        "title": "Tolak",
        "emk": "Nilai murni: cermat menyusun digit.",
        "pak21": "Semakan rakan: tolak dan tambah semula.",
        "pemulihan": "Ulang 675 tolak 243.",
        "pengayaan": "Bina dua penolakan tiga digit tanpa pertukaran."
    },
    "MT2-PDP-023": {
        "title": "Tolak",
        "emk": "Nilai murni: sabar dan teliti.",
        "pak21": "Penerangan pasangan: tunjuk pertukaran blok.",
        "pemulihan": "Tukar satu puluh kepada sepuluh sa dengan blok.",
        "pengayaan": "Cipta penolakan yang memerlukan pertukaran sa."
    },
    "MT2-PDP-024": {
        "title": "Tolak Lagi",
        "emk": "Nilai murni: yakin menerangkan strategi.",
        "pak21": "Think-Pair-Share: banding strategi penolakan.",
        "pemulihan": "Cari anu dengan model bar dan tambah semula.",
        "pengayaan": "Bina dua ayat tolak dengan anu pada tempat berbeza."
    },
    "MT2-PDP-025": {
        "title": "Tolak Lagi",
        "emk": "Nilai murni: tekun menyemak pengiraan.",
        "pak21": "Semakan rakan: jejak pertukaran pada carta.",
        "pemulihan": "Modelkan pertukaran daripada ratus melalui puluh.",
        "pengayaan": "Cipta penolakan merentasi dua lajur sifar."
    },
    "MT2-PDP-026": {
        "title": "Tolak Berturut-turut",
        "emk": "Nilai murni: sistematik merekod langkah.",
        "pak21": "Semakan pasangan: semak setiap baki.",
        "pemulihan": "Ulang 289 tolak 60, kemudian tolak 105.",
        "pengayaan": "Cipta penolakan berturut-turut dengan baki akhir 200."
    },
    "MT2-PDP-027": {
        "title": "Tolak Berturut-turut",
        "emk": "Nilai murni: jujur menyemak jawapan.",
        "pak21": "Rakan penyemak: sahkan baki dengan tambah.",
        "pemulihan": "Guna carta bagi dua penolakan tanpa pertukaran.",
        "pengayaan": "Semak penolakan berturut-turut dengan tambah semula."
    },
    "MT2-PDP-028": {
        "title": "Reka Cerita",
        "emk": "Bahasa: bina cerita dengan unit konsisten.",
        "pak21": "Tukar cerita: rakan bina ayat matematik.",
        "pemulihan": "Lengkapkan rangka cerita tambah dan tolak.",
        "pengayaan": "Cipta dua cerita berbeza bagi ayat yang sama."
    },
    "MT2-PDP-029": {
        "title": "Selesaikan",
        "emk": "Bahasa: kenal maklumat dan kehendak soalan.",
        "pak21": "Think-Pair-Share: jelaskan pilihan operasi.",
        "pemulihan": "Guna model bar untuk satu masalah tambah.",
        "pengayaan": "Cipta situasi tolak dengan jawapan 250."
    },
    "MT2-PDP-030": {
        "title": "Selesaikan",
        "emk": "Nilai murni: tepat menafsir kuantiti.",
        "pak21": "Perbincangan pasangan: banding model bar.",
        "pemulihan": "Label rujukan dan beza pada model bar.",
        "pengayaan": "Cipta dua masalah lebih dan kurang daripada rujukan."
    },
    "MT2-PDP-031": {
        "title": "Darab",
        "emk": "Nilai murni: teliti mengira objek.",
        "pak21": "Model berpasangan: kaitkan tambah berulang dengan darab.",
        "pemulihan": "Bina 2 kumpulan 4 objek.",
        "pengayaan": "Cipta dua model darab dengan hasil 12."
    },
    "MT2-PDP-032": {
        "title": "Darab",
        "emk": "Nilai murni: terbuka kepada strategi rakan.",
        "pak21": "Putar model: jelaskan hasil yang sama.",
        "pemulihan": "Putarkan susunan 2×3.",
        "pengayaan": "Cari tiga tatasusunan bagi 24 objek."
    },
    "MT2-PDP-033": {
        "title": "Bina Sifir Darab",
        "emk": "Nilai murni: tekun mengenal pola.",
        "pak21": "Bina jadual bersama dan semak fakta.",
        "pemulihan": "Ulang lompatan dua dan tiga.",
        "pengayaan": "Terangkan kaitan sifir 2 dengan sifir 4."
    },
    "MT2-PDP-034": {
        "title": "Bina Sifir Darab",
        "emk": "Nilai murni: tekun membina pola.",
        "pak21": "Pasangan bina dan semak fakta sifir.",
        "pemulihan": "Bina kumpulan enam dan tujuh.",
        "pengayaan": "Cari dua cara memperoleh 8×6."
    },
    "MT2-PDP-035": {
        "title": "Bina Sifir Darab",
        "emk": "Nilai murni: sabar menguji strategi.",
        "pak21": "Pasangan lengkap dan semak jadual.",
        "pemulihan": "Ulang fakta sifir 8 dan 9 berpandu.",
        "pengayaan": "Buktikan 9×8 menggunakan dua strategi."
    },
    "MT2-PDP-036": {
        "title": "Bina Sifir Darab",
        "emk": "Nilai murni: jujur menyemak fakta.",
        "pak21": "Permainan kad ayat darab dan hasil.",
        "pemulihan": "Ulang kad sifir yang belum dikuasai.",
        "pengayaan": "Bina kuiz fakta songsang untuk rakan."
    },
    "MT2-PDP-037": {
        "title": "Bina Sifir Darab 1, 0 dan 10",
        "emk": "Nilai murni: teliti menafsir sifar.",
        "pak21": "Terangkan pola kepada pasangan.",
        "pemulihan": "Bina model 4×0 dan 4×1.",
        "pengayaan": "Cipta tiga soalan anu sifir 1, 0, 10."
    },
    "MT2-PDP-038": {
        "title": "Bina Sifir Darab 1, 0 dan 10",
        "emk": "Nilai murni: adil dan jujur mencatat skor.",
        "pak21": "Permainan kad skor berpasangan.",
        "pemulihan": "Ulang fakta sifir satu, sifar dan sepuluh.",
        "pengayaan": "Cari dua lagi ayat darab dengan hasil sama."
    },
    "MT2-PDP-039": {
        "title": "Bahagi",
        "emk": "Nilai murni: teliti menyusun objek.",
        "pak21": "Model berpasangan: semak saiz kumpulan.",
        "pemulihan": "Kumpulkan lapan pembilang dua-dua.",
        "pengayaan": "Cipta dua pembahagian bagi 24 objek."
    },
    "MT2-PDP-040": {
        "title": "Bahagi",
        "emk": "Nilai murni: adil semasa berkongsi.",
        "pak21": "Agihan berpasangan: semak sama rata.",
        "pemulihan": "Kongsi lapan objek kepada dua penerima.",
        "pengayaan": "Cipta situasi pengongsian 24 objek."
    },
    "MT2-PDP-041": {
        "title": "Bahagi",
        "emk": "Nilai murni: sistematik mengira langkah.",
        "pak21": "Rakan semak lompatan garis nombor.",
        "pemulihan": "Bina lompatan bagi 12÷3.",
        "pengayaan": "Tunjuk dua cara menyemak 24÷4."
    },
    "MT2-PDP-042": {
        "title": "Bahagi",
        "emk": "Nilai murni: teliti memilih fakta songsang.",
        "pak21": "Bina keluarga fakta bersama pasangan.",
        "pemulihan": "Padankan 18÷3 dengan 3×6.",
        "pengayaan": "Bina keluarga fakta bagi 7×8."
    },
    "MT2-PDP-043": {
        "title": "Bina Sifir Bahagi",
        "emk": "Nilai murni: tekun menyemak hasil.",
        "pak21": "Pasangan bina jadual bahagi.",
        "pemulihan": "Ulang fakta bahagi menggunakan pembilang.",
        "pengayaan": "Cipta kuiz bahagi dan fakta darab sepadan."
    },
    "MT2-PDP-044": {
        "title": "Bina Sifir Bahagi",
        "emk": "Nilai murni: tekun menyemak fakta.",
        "pak21": "Padanan kad: terangkan fakta songsang.",
        "pemulihan": "Ulang fakta bahagi enam dan tujuh.",
        "pengayaan": "Bina kuiz bahagi 8 dan 9."
    },
    "MT2-PDP-045": {
        "title": "Bina Sifir Bahagi",
        "emk": "Nilai murni: teliti mengenal anu.",
        "pak21": "Tukar kad anu dan semak jawapan.",
        "pemulihan": "Guna kad darab untuk 24÷?=4.",
        "pengayaan": "Bina tiga ayat bahagi beranu."
    },
    "MT2-PDP-046": {
        "title": "Bahagi Melibatkan 1,10 dan 0",
        "emk": "Nilai murni: teliti menafsir sifar.",
        "pak21": "Demonstrasi pasangan: banding kumpulan.",
        "pemulihan": "Modelkan 0÷4 dan 8÷1.",
        "pengayaan": "Jelaskan perbezaan 0÷4 dan 4÷0."
    },
    "MT2-PDP-047": {
        "title": "Bahagi Melibatkan 1,10 dan 0",
        "emk": "Nilai murni: yakin menerangkan strategi.",
        "pak21": "Kuiz pasangan: fakta berlainan, hasil sama.",
        "pemulihan": "Rujuk carta bagi fakta yang salah.",
        "pengayaan": "Cipta tiga ayat yang menghasilkan 6."
    },
    "MT2-PDP-048": {
        "title": "Bahagi Lagi",
        "emk": "Nilai murni: adil semasa mengagih.",
        "pak21": "Model pasangan: semak baki.",
        "pemulihan": "Kongsi 11 objek kepada tiga penerima.",
        "pengayaan": "Cipta situasi berbaki dengan pembahagi 5."
    },
    "MT2-PDP-049": {
        "title": "Bahagi Lagi",
        "emk": "Nilai murni: cermat menilai jawapan.",
        "pak21": "Think-Pair-Share: justifikasi baki.",
        "pemulihan": "Modelkan 19÷4 dengan pembilang.",
        "pengayaan": "Bina contoh jawapan baki salah untuk dibaiki."
    },
    "MT2-PDP-050": {
        "title": "Bahagi Lagi",
        "emk": "Nilai murni: tekun mengesan pola.",
        "pak21": "Jadual bersama: ramal baki berikutnya.",
        "pemulihan": "Guna sifir 9 bagi 17÷9.",
        "pengayaan": "Ramalkan baki bagi nombor selepas 98."
    },
    "MT2-PDP-051": {
        "title": "Bahagi Lagi",
        "emk": "Bahasa: tafsir hasil dan baki dalam cerita.",
        "pak21": "Tukar cerita dan semak ayat bahagi.",
        "pemulihan": "Modelkan 23÷4 dan semak jumlah.",
        "pengayaan": "Cipta cerita baki dua dengan pembahagi 6."
    },
    "MT2-PDP-052": {
        "title": "Reka Cerita",
        "emk": "Bahasa: gunakan unit yang konsisten.",
        "pak21": "Tukar cerita: rakan tulis ayat matematik.",
        "pemulihan": "Lengkapkan rangka cerita 3×5.",
        "pengayaan": "Bina cerita pengumpulan dan pengongsian."
    },
    "MT2-PDP-053": {
        "title": "Selesaikan",
        "emk": "Nilai murni: prihatin terhadap keperluan sebenar.",
        "pak21": "Perbincangan pasangan: tafsir baki.",
        "pemulihan": "Lukis model 48 gambar dalam 6 album.",
        "pengayaan": "Cipta masalah yang memerlukan van tambahan."
    },
    "MT2-PDP-054": {
        "title": "Selesaikan Santai Minda",
        "emk": "Nilai murni: adil dan bekerjasama.",
        "pak21": "Permainan kumpulan: semak strategi.",
        "pemulihan": "Ulang kad operasi yang belum tepat.",
        "pengayaan": "Cipta kad cabaran dua operasi."
    },
    "MT2-PDP-055": {
        "title": "Kenali Pecahan",
        "emk": "Nilai murni: cermat membahagi sama besar.",
        "pak21": "Model jalur: jelaskan pengangka dan penyebut.",
        "pemulihan": "Lipat dan lorek satu daripada empat bahagian.",
        "pengayaan": "Bina dua model berlainan bagi 1/3."
    },
    "MT2-PDP-056": {
        "title": "Kenali Pecahan",
        "emk": "Nilai murni: teliti mengira bahagian.",
        "pak21": "Padanan kad: terangkan model pecahan.",
        "pemulihan": "Warnakan dua daripada lima petak.",
        "pengayaan": "Bina dua pecahan dengan penyebut 9."
    },
    "MT2-PDP-057": {
        "title": "Tulis Pecahan",
        "emk": "Bahasa: eja nama pecahan.",
        "pak21": "Pasangan bertukar model berlorek.",
        "pemulihan": "Padankan satu perlima dengan 1/5.",
        "pengayaan": "Wakili 3/5 pada dua model."
    },
    "MT2-PDP-058": {
        "title": "Tulis Pecahan",
        "emk": "Bahasa: sebut pengangka dan penyebut.",
        "pak21": "Semak kad angka dan perkataan rakan.",
        "pemulihan": "Lorek 4/7 pada jalur tujuh petak.",
        "pengayaan": "Terangkan beza 2/6 dengan 6/2."
    },
    "MT2-PDP-059": {
        "title": "Banding Pecahan",
        "emk": "Nilai murni: gunakan model sama saiz.",
        "pak21": "Pasangan tindihkan jalur pecahan.",
        "pemulihan": "Banding 1/3 dengan 1/4.",
        "pengayaan": "Cari pecahan antara 2/7 dengan 5/7."
    },
    "MT2-PDP-060": {
        "title": "Banding Pecahan",
        "emk": "Nilai murni: semak sebelum memilih.",
        "pak21": "Pasangan pertahan satu perbandingan.",
        "pemulihan": "Banding 2/4 dengan 3/4 pada jalur.",
        "pengayaan": "Buktikan 2/3 kurang daripada 5/6."
    },
    "MT2-PDP-061": {
        "title": "Tukar Pecahan Kepada Perpuluhan",
        "emk": "Bahasa: sebut titik perpuluhan.",
        "pak21": "Rakan semak kedudukan pada garis nombor.",
        "pemulihan": "Lorek 3/10 dan padankan dengan 0.3.",
        "pengayaan": "Cipta tiga tanda antara sifar dengan satu."
    },
    "MT2-PDP-062": {
        "title": "Tukar Pecahan Kepada Perpuluhan",
        "emk": "Nilai murni: teliti menanda titik.",
        "pak21": "Padanan kad secara bergilir.",
        "pemulihan": "Padankan 7/10 dengan 0.7.",
        "pengayaan": "Lukis dua model bagi 0.8."
    },
    "MT2-PDP-063": {
        "title": "Banding Perpuluhan",
        "emk": "Nilai murni: semak kedudukan dengan teliti.",
        "pak21": "Pasangan terangkan susunan kad.",
        "pemulihan": "Letakkan 0.2 dan 0.6 pada garis nombor.",
        "pengayaan": "Cari semua nilai persepuluh antara 0.2 dan 0.8."
    },
    "MT2-PDP-064": {
        "title": "Banding Pecahan dan Perpuluhan",
        "emk": "Nilai murni: semak kedua-dua nilai dahulu.",
        "pak21": "Rakan semak penukaran sebelum simbol.",
        "pemulihan": "Padankan 4/10 dengan 0.4.",
        "pengayaan": "Bina pasangan dengan nilai sama dalam dua bentuk."
    },
    "MT2-PDP-065": {
        "title": "Selesaikan",
        "emk": "Bahasa: kenal kehendak soalan.",
        "pak21": "Tukar model dan jelaskan jawapan.",
        "pemulihan": "Lukis lima daripada lapan bahagian.",
        "pengayaan": "Tulis masalah reben dengan dua nilai persepuluh."
    },
    "MT2-PDP-066": {
        "title": "Selesaikan",
        "emk": "Nilai murni: gunakan alasan yang jelas.",
        "pak21": "Pasangan banding dua model jawapan.",
        "pemulihan": "Tukar enam daripada sepuluh petak kepada 0.6.",
        "pengayaan": "Lukis baki kek selepas dua bahagian 1/4 dimakan."
    },
    "MT2-PDP-067": {
        "title": "Kenali Wang",
        "emk": "Pendidikan kewangan: kenali denominasi.",
        "pak21": "Murid uji pasangan dengan kad replika.",
        "pemulihan": "Padankan replika RM20 dan RM50 dengan kad nilai.",
        "pengayaan": "Bezakan RM50 daripada RM100 menggunakan lebih daripada satu ciri."
    },
    "MT2-PDP-068": {
        "title": "Nilai Wang",
        "emk": "Pendidikan kewangan: catat ringgit dan sen.",
        "pak21": "Semak gabungan wang rakan.",
        "pemulihan": "Bina RM20.05 dengan replika.",
        "pengayaan": "Bina dua gabungan untuk RM20.90."
    },
    "MT2-PDP-069": {
        "title": "Tambah Wang",
        "emk": "Pendidikan kewangan: semak jumlah di kaunter.",
        "pak21": "Pasangan banding model dan bentuk lazim.",
        "pemulihan": "Gunakan replika untuk RM24 tambah RM35.",
        "pengayaan": "Cipta dua harga yang berjumlah RM90."
    },
    "MT2-PDP-070": {
        "title": "Tambah Wang",
        "emk": "Pendidikan kewangan: semak catatan jumlah harga.",
        "pak21": "Rakan semak kedudukan titik.",
        "pemulihan": "Modelkan pertukaran 100 sen kepada RM1.",
        "pengayaan": "Bina belian dua item yang berjumlah RM41.25."
    },
    "MT2-PDP-071": {
        "title": "Tolak Wang",
        "emk": "Pendidikan kewangan: semak baki belian.",
        "pak21": "Semak hasil rakan melalui tambah semula.",
        "pemulihan": "Gunakan replika untuk RM75 tolak RM28.",
        "pengayaan": "Bina dua harga dengan beza RM47."
    },
    "MT2-PDP-072": {
        "title": "Tolak Wang",
        "emk": "Pendidikan kewangan: semak baki dengan harga.",
        "pak21": "Pasangan banding bentuk lazim dan semakan tambah.",
        "pemulihan": "Modelkan RM1 menjadi 100 sen.",
        "pengayaan": "Bina situasi belian dengan baki RM54.45."
    },
    "MT2-PDP-073": {
        "title": "Darab Wang",
        "emk": "Pendidikan kewangan: kira kos berbilang unit.",
        "pak21": "Pasangan banding darab dan tambah berulang.",
        "pemulihan": "Susun empat kad bernilai RM12.",
        "pengayaan": "Bina dua cara memperoleh jumlah RM48."
    },
    "MT2-PDP-074": {
        "title": "Bahagi Wang",
        "emk": "Pendidikan kewangan: agih wang secara adil.",
        "pak21": "Pasangan uji hasil dengan darab.",
        "pemulihan": "Agih RM48 kepada empat kumpulan.",
        "pengayaan": "Bina cerita agihan dengan bahagian RM12."
    },
    "MT2-PDP-075": {
        "title": "Celik Wang Selesaikan",
        "emk": "Pendidikan kewangan: dahulukan simpanan.",
        "pak21": "Pasangan beri maklum balas belanjawan.",
        "pemulihan": "Asing RM60 kepada simpanan dan belanja.",
        "pengayaan": "Bina dua pelan dengan simpanan berbeza."
    },
    "MT2-PDP-076": {
        "title": "Selesaikan Santai Minda",
        "emk": "Pendidikan kewangan: banding harga sebelum membeli.",
        "pak21": "Kumpulan terangkan operasi pilihan.",
        "pemulihan": "Bina RM23 menggunakan wang mainan.",
        "pengayaan": "Tulis satu masalah harga yang melibatkan dua operasi."
    },
    "MT2-PDP-077": {
        "title": "Kenali Minit",
        "emk": "Nilai murni: teliti mengira senggatan.",
        "pak21": "Pasangan gerakkan dan baca jarum secara bergilir.",
        "pemulihan": "Kira lima senggatan dari angka dua belas.",
        "pengayaan": "Cari dua kedudukan yang berjarak sepuluh minit."
    },
    "MT2-PDP-078": {
        "title": "Sebut dan Tulis Waktu",
        "emk": "Bahasa: sebut suku dan setengah.",
        "pak21": "Rakan semak jarum dan angka.",
        "pemulihan": "Modelkan pukul lima suku.",
        "pengayaan": "Beza pukul dua suku dengan dua setengah pada model."
    },
    "MT2-PDP-079": {
        "title": "Sebut dan Tulis Waktu",
        "emk": "Bahasa: sebut minit dengan jelas.",
        "pak21": "Pasangan tukar dan semak kad waktu.",
        "pemulihan": "Padankan 10:05 dengan sebutannya.",
        "pengayaan": "Cipta tiga kad waktu yang menunjukkan minit berbeza."
    },
    "MT2-PDP-080": {
        "title": "Rekod Waktu",
        "emk": "Nilai murni: hargai ketepatan masa.",
        "pak21": "Pasangan semak turutan jadual.",
        "pemulihan": "Susun tiga kad waktu dan aktiviti.",
        "pengayaan": "Tambah dua aktiviti pada jadual tanpa menukar turutan."
    },
    "MT2-PDP-081": {
        "title": "Perkaitan Waktu",
        "emk": "Nilai murni: urus masa dengan teratur.",
        "pak21": "Rakan semak padanan unit dengan model jam.",
        "pemulihan": "Gerakkan jarum minit satu pusingan.",
        "pengayaan": "Terangkan jumlah jam dalam dua hari."
    },
    "MT2-PDP-082": {
        "title": "Selesaikan Santai Minda",
        "emk": "Nilai murni: rancang masa dengan cermat.",
        "pak21": "Pasangan semak waktu tamat pada jam.",
        "pemulihan": "Tambah 20 minit dari pukul tujuh.",
        "pengayaan": "Bina soalan waktu tamat yang melintasi angka 12."
    },
    "MT2-PDP-083": {
        "title": "Kenali Unit Sentimeter dan Meter",
        "emk": "Nilai murni: teliti menulis unit.",
        "pak21": "Rakan jelaskan pilihan cm atau m.",
        "pemulihan": "Kenal tanda satu sentimeter pada pembaris.",
        "pengayaan": "Pilih unit bagi tiga objek di bilik darjah."
    },
    "MT2-PDP-084": {
        "title": "Ukur Panjang Objek dan Lukis Garis Lurus",
        "emk": "Nilai murni: ukur dengan cermat.",
        "pak21": "Pasangan semak titik mula dan akhir.",
        "pemulihan": "Lukis garis 6 cm dari tanda sifar.",
        "pengayaan": "Lukis dua garis dengan beza 3 cm."
    },
    "MT2-PDP-085": {
        "title": "Ukur Panjang Objek dan Lukis Garis Lurus",
        "emk": "Nilai murni: catat unit bersama ukuran.",
        "pak21": "Pasangan tukar peranan pengukur dan pencatat.",
        "pemulihan": "Tanda dua titik untuk garis 8 cm.",
        "pengayaan": "Terangkan pemilihan pita ukur bagi objek panjang."
    },
    "MT2-PDP-086": {
        "title": "Anggar Panjang Objek",
        "emk": "Nilai murni: jujur merekod anggaran awal.",
        "pak21": "Pasangan semak anggaran dan ukuran sebenar.",
        "pemulihan": "Anggar panjang jalur dengan rujukan 10 cm.",
        "pengayaan": "Cari objek yang hampir satu meter."
    },
    "MT2-PDP-087": {
        "title": "Kenali Unit Gram dan Kilogram",
        "emk": "Nilai murni: teliti membaca label.",
        "pak21": "Rakan terangkan sela pada skala.",
        "pemulihan": "Baca skala bertanda setiap 50 g.",
        "pengayaan": "Pilih unit sesuai untuk dua bungkusan."
    },
    "MT2-PDP-088": {
        "title": "Timbang Jisim Objek",
        "emk": "Nilai murni: semak ketepatan alat.",
        "pak21": "Pasangan bertukar tugas timbang dan rekod.",
        "pemulihan": "Baca tanda 200 g pada penimbang.",
        "pengayaan": "Susun tiga objek mengikut jisim yang diukur."
    },
    "MT2-PDP-089": {
        "title": "Anggar Jisim Objek",
        "emk": "Nilai murni: jujur mencatat anggaran.",
        "pak21": "Rakan semak sifar dan unit penimbang.",
        "pemulihan": "Banding objek dengan rujukan 100 g.",
        "pengayaan": "Susun empat bungkusan mengikut jisim sebenar."
    },
    "MT2-PDP-090": {
        "title": "Kenali Unit Mililiter dan Liter",
        "emk": "Nilai murni: cermat menggunakan air.",
        "pak21": "Pasangan jelaskan perbezaan skala bekas.",
        "pemulihan": "Baca dua senggatan pada skala 10 mL.",
        "pengayaan": "Cadang unit untuk botol kecil dan jag besar."
    },
    "MT2-PDP-091": {
        "title": "Sukat Isi Padu Cecair",
        "emk": "Kelestarian alam: guna semula air sukatan.",
        "pak21": "Rakan semak bacaan pada aras mata.",
        "pemulihan": "Tuang air hingga tanda 200 mL.",
        "pengayaan": "Dapatkan satu sukatan melalui dua tuangan."
    },
    "MT2-PDP-092": {
        "title": "Sukat Isi Padu Cecair",
        "emk": "Kelestarian alam: elakkan pembaziran air.",
        "pak21": "Pasangan rekod setiap tuangan.",
        "pemulihan": "Bina 2 L dengan dua sukatan 1 L.",
        "pengayaan": "Terangkan cara menyukat 3 L dengan bekas 1 L."
    },
    "MT2-PDP-093": {
        "title": "Anggar Isi Padu Cecair",
        "emk": "Kelestarian alam: gunakan semula air.",
        "pak21": "Pasangan banding anggaran dan bacaan sebenar.",
        "pemulihan": "Anggar dengan rujukan 500 mL.",
        "pengayaan": "Terangkan mengapa bekas tinggi tidak semestinya berisi lebih."
    },
    "MT2-PDP-094": {
        "title": "Selesaikan",
        "emk": "Nilai murni: semak ukuran sebelum memilih.",
        "pak21": "Rakan jelaskan ukuran yang munasabah.",
        "pemulihan": "Banding jalur 12 cm dengan 18 cm.",
        "pengayaan": "Reka masalah panjang berdasarkan syarat kurang daripada 1 m."
    },
    "MT2-PDP-095": {
        "title": "Selesaikan",
        "emk": "Nilai murni: buat keputusan berdasarkan ukuran.",
        "pak21": "Pasangan semak bacaan dan alasan.",
        "pemulihan": "Pilih nilai jisim antara 15 kg dengan 18 kg.",
        "pengayaan": "Cipta situasi laluan yang memerlukan semakan ketinggian."
    },
    "MT2-PDP-096": {
        "title": "Santai Minda",
        "emk": "Nilai murni: gunakan dan simpan alat dengan cermat.",
        "pak21": "Kumpulan semak cantuman dan ukuran rakan.",
        "pemulihan": "Padankan pembaris, penimbang dan jag dengan unit.",
        "pengayaan": "Sediakan tiga stesen dengan ukuran sebenar untuk disemak."
    },
    "MT2-PDP-097": {
        "title": "Kenal Pasti Bentuk 3D",
        "emk": "Bahasa: gunakan nama bentuk yang tepat.",
        "pak21": "Pasangan beri petunjuk bentuk kepada rakan.",
        "pemulihan": "Padankan silinder dengan model yang sepadan.",
        "pengayaan": "Cari objek sekeliling yang menyerupai piramid atau kon."
    },
    "MT2-PDP-098": {
        "title": "Kenal Pasti Bentuk 3D",
        "emk": "Nilai murni: periksa semua permukaan dengan teliti.",
        "pak21": "Pasangan banding ciri dua model.",
        "pemulihan": "Banding permukaan kubus dan silinder.",
        "pengayaan": "Kelaskan model dengan dua cara menggunakan ciri berbeza."
    },
    "MT2-PDP-099": {
        "title": "Kenal Pasti Bentuk Asas",
        "emk": "Bahasa: namakan bentuk asas dengan tepat.",
        "pak21": "Tukar kad model dan padankan permukaannya.",
        "pemulihan": "Tekap tapak silinder untuk mendapatkan bulatan.",
        "pengayaan": "Kenal pasti bentuk asas pada model piramid."
    },
    "MT2-PDP-100": {
        "title": "Kenali Bentangan Bentuk 3D",
        "emk": "Kreativiti: uji susunan petak yang berbeza.",
        "pak21": "Pasangan ramal lipatan dan buktikan dengan model.",
        "pemulihan": "Lipat satu bentangan kubus yang ditandakan.",
        "pengayaan": "Ubah kedudukan satu petak dan uji semula."
    },
    "MT2-PDP-101": {
        "title": "Kenali Bentangan Bentuk 3D",
        "emk": "Kreativiti: bina model daripada bentuk asas.",
        "pak21": "Rakan semak padanan tapak dan permukaan sisi.",
        "pemulihan": "Padankan tapak piramid dengan segi empat sama.",
        "pengayaan": "Banding peranan sektor dan bulatan pada bentangan kon."
    },
    "MT2-PDP-102": {
        "title": "Kenali Bentangan Bentuk 3D",
        "emk": "Kreativiti: cantum bentuk asas dengan tepat.",
        "pak21": "Bincang bentangan yang sepadan sebelum mencantum.",
        "pemulihan": "Padankan dua bulatan dan satu segi empat tepat.",
        "pengayaan": "Lakar bentangan silinder dengan dua bulatan yang sepadan."
    },
    "MT2-PDP-103": {
        "title": "Kenal Pasti Bentuk 2D",
        "emk": "Bahasa: bezakan sisi lurus dengan sisi melengkung.",
        "pak21": "Pasangan beri petunjuk berdasarkan ciri.",
        "pemulihan": "Jejak sisi dan bucu pada segi tiga.",
        "pengayaan": "Bina teka bentuk menggunakan dua ciri."
    },
    "MT2-PDP-104": {
        "title": "Lukis Bentuk 2D",
        "emk": "Kreativiti: pilih alat mengikut bentuk.",
        "pak21": "Rakan semak sisi dan bucu pada lukisan.",
        "pemulihan": "Lukis segi empat sama pada petak.",
        "pengayaan": "Lukis dua segi empat tepat dengan saiz berbeza."
    },
    "MT2-PDP-105": {
        "title": "Selesaikan",
        "emk": "Bahasa: berikan alasan menggunakan ciri.",
        "pak21": "Tukar teka bentuk antara pasangan.",
        "pemulihan": "Padankan enam muka segi empat sama dengan kubus.",
        "pengayaan": "Tulis petunjuk yang membezakan bulatan dan silinder."
    },
    "MT2-PDP-106": {
        "title": "Santai Minda",
        "emk": "Kreativiti: bina model yang boleh berdiri.",
        "pak21": "Rakan semak lipatan sebelum dilekatkan.",
        "pemulihan": "Lipat bentangan bertanda dengan bantuan.",
        "pengayaan": "Bina model kedua dan bandingkan cirinya."
    },
    "MT2-PDP-107": {
        "title": "Cara Kumpul Data",
        "emk": "Nilai murni: rekod setiap respons secara jujur.",
        "pak21": "Rakan semak jumlah daripada senarai respons.",
        "pemulihan": "Kumpulkan lima gundal dengan betul.",
        "pengayaan": "Bina jadual kekerapan daripada data baharu."
    },
    "MT2-PDP-108": {
        "title": "Kenali Carta Palang",
        "emk": "Nilai murni: baca skala dengan teliti.",
        "pak21": "Pasangan semak bacaan palang antara orientasi.",
        "pemulihan": "Jejak palang ke tanda skala yang tepat.",
        "pengayaan": "Lakar carta mengufuk bagi data mencancang."
    },
    "MT2-PDP-109": {
        "title": "Kenali Carta Palang",
        "emk": "Nilai murni: gunakan data untuk menyokong jawapan.",
        "pak21": "Rakan semak kategori yang dipilih.",
        "pemulihan": "Jejak nilai palang B dan D pada skala.",
        "pengayaan": "Kira beza kategori tertinggi dengan terendah."
    },
    "MT2-PDP-110": {
        "title": "Selesaikan",
        "emk": "Nilai murni: terima keputusan seri apabila data sama.",
        "pak21": "Pasangan tunjuk dua palang sama tinggi.",
        "pemulihan": "Padankan dua kategori yang berkongsi nilai enam.",
        "pengayaan": "Bina soalan yang mempunyai dua kategori sebagai jawapan."
    },
    "MT2-PDP-111": {
        "title": "Santai Minda",
        "emk": "Nilai murni: rekod satu undi bagi setiap murid.",
        "pak21": "Kumpulan kongsi tugas mengumpul dan menyemak data.",
        "pemulihan": "Kira semula gundal menggunakan kad nama.",
        "pengayaan": "Paparkan hasil tinjauan sebagai carta palang."
    }
}


def revised_support(rows, edit):
    """Differentiate support using the selected lesson activities."""
    support=Y2_NUMBER_SUPPORT.get(edit['lesson_id'])
    if support is None:
        return {}
    assert support['title']==edit['title'], ('SUPPORT_TITLE_DRIFT',edit['lesson_id'])
    values={'EMK/NILAI':support['emk'],'KBAT/PAK21':support['pak21'],
        'PEMULIHAN/PENGAYAAN':'Pemulihan: '+support['pemulihan']+'\nPengayaan: '+support['pengayaan']}
    output={}
    for label,value in values.items():
        matches=[key for key in rows if re.sub(r'\s+','',str(key).upper())==label]
        assert len(matches)==1, ('SUPPORT_FIELD_DRIFT',label,list(rows))
        output[matches[0]]=value
    return output

def full_standard_rows(root, year, pairs):
    """Display selected DSKP descriptions; do not change the source codes."""
    register=json.loads((Path(root)/"audits/math_legacy_y23_dskp_descriptions_20261201.json").read_text(encoding="utf-8"))["years"][str(year)]
    result={}
    for kind,label in (("sk","STANDARD KANDUNGAN"),("sp","STANDARD PEMBELAJARAN")):
        codes=list(dict.fromkeys(c.strip() for pair in pairs for c in str(pair.get(kind+"_code") or "").split(";") if c.strip()))
        assert codes and all(c in register[kind] for c in codes), ("MISSING_DSKP_DESCRIPTION",year,kind,codes)
        result[label]="; ".join(c+" "+register[kind][c] for c in codes)
    return result

# Lesson-specific activities retain the selected objectives,
# task numbers, textbook references and the original premium layout.
Y2_DETAILED_ACTIVITIES = {
    "MT2-PDP-001": [
        "Membaca dan menyebut nombor",
        "Guru tunjuk 316, 807 dan 1 000 pada kad angka serta bentuk perkataan. Murid membaca kad perkataan dan menyebut angka mengikut ratus, puluh dan sa; guru membetulkan sebutan 807 tanpa menyebut sifar di tempat puluh.",
        "Latihan sebutan bergilir",
        "Pasangan bergilir mengambil kad angka 405 dan 540 serta kad perkataan yang sepadan. Seorang membaca atau menyebut nombor, seorang menyemak sebutan berpandukan carta nilai tempat. Tukar peranan dan ulang dengan kad lain.",
        "Semakan sebutan individu",
        "Murid baca 'dua ratus tujuh' dan 'enam ratus lima puluh', kemudian sebut 731, 902 dan 1 000. Guru menanda lima respons secara lisan, membetulkan sebutan yang salah dan mengenal pasti murid yang memerlukan bimbingan."
    ],
    "MT2-PDP-002": [
        "Memadankan angka dan nama",
        "Guru paparkan 407 bersama kad 'empat ratus tujuh' dan model blok asas. Murid menerangkan padanan ketiga-tiganya, kemudian memilih kad perkataan bagi 740. Guru menegaskan susunan nilai ratus, puluh dan sa.",
        "Permainan padanan kad",
        "Pasangan memadankan 158, 680 dan 902 dengan nama masing-masing. Murid membaca setiap padanan, bertukar peranan dan menyemak ejaan serta nilai angka. Guru meminta murid menjelaskan kesilapan jika dua kad mempunyai digit sama.",
        "Semak tiga kemahiran",
        "Murid baca 'dua ratus tiga puluh lima', sebut 706, padan 819 dengan namanya, padan 'lima ratus sembilan puluh' dengan 590 dan sebut 1000. Guru menyemak lima respons dan mengenal pasti kelemahan membaca, menyebut atau memadan."
    ],
    "MT2-PDP-003": [
        "Menulis dua bentuk nombor",
        "Guru modelkan 463 dan 709 dalam perkataan serta 'seratus lima puluh' dalam angka pada papan tulis. Murid menyalin, menyebut nilai setiap digit dan menjelaskan fungsi sifar. Guru semak ejaan nama nombor.",
        "Tukar angka kepada perkataan",
        "Pasangan memilih kad angka, menulis nama nombor pada papan mini, kemudian menukar kad perkataan kepada angka. Mereka menyemak hasil dengan carta nilai tempat dan membetulkan ejaan atau digit yang tertinggal sebelum bertukar peranan.",
        "Penulisan kendiri",
        "Murid tulis 543, 817 dan 902 dalam perkataan serta tiga ratus lima puluh dan enam ratus lapan dalam angka. Guru semak lima jawapan berdasarkan bentuk dan nilai yang betul, lalu tunjuk pembetulan bagi kesilapan sifar atau ejaan."
    ],
    "MT2-PDP-004": [
        "Membina kuantiti",
        "Guru bina 347 dengan tiga blok ratus, empat blok puluh dan tujuh blok sa. Murid mengira nilai kumpulan, menyatakan nombor dan membina model yang sama. Guru tunjuk kesan mengeluarkan satu blok ratus.",
        "Eksplorasi model nombor",
        "Pasangan membina 206 dan 580 menggunakan blok asas atau abakus. Seorang membina model, seorang membaca dan menyemak jumlahnya. Murid membanding kedudukan yang kosong dan menerangkan mengapa nilai sifar mesti dikekalkan.",
        "Mewakilkan lima kuantiti",
        "Murid bina 428, 705 dan 960; kemudian kenal nombor bagi model 6 ratus 3 puluh 2 sa dan 9 ratus 0 puluh 4 sa. Guru menyemak model dan jawapan 632 serta 904, dan memberi bimbingan jika nilai blok tertukar."
    ],
    "MT2-PDP-005": [
        "Padanan model dengan angka",
        "Guru paparkan model 4 ratus, 2 puluh dan 5 sa. Murid memilih kad 425 dan menerangkan mengapa 452 tidak tepat. Guru meminta murid mengira nilai setiap lajur sebelum mencantum digit.",
        "Memori kad nombor",
        "Pasangan bermain memori menggunakan kad model dan angka 160, 517, 739 dan 908. Setiap padanan perlu disahkan dengan menyebut bilangan ratus, puluh dan sa. Rakan membetulkan padanan melalui model blok.",
        "Padanan secara individu",
        "Murid padankan model 2r 4p 1s; 7r 0p 6s; 3r 8p 0s; 5r 1p 9s; 9r 9p 9s. Guru semak jawapan 241, 706, 380, 519 dan 999 serta mengenal pasti murid yang keliru dengan nilai kosong."
    ],
    "MT2-PDP-006": [
        "Memodelkan nilai tempat",
        "Guru bina 463 dengan blok asas sepuluh pada carta ratus, puluh dan sa. Murid menyebut kedudukan digit 6 dan nilai 60, kemudian membina 725 dan mengisi carta. Guru membimbing murid membezakan nilai tempat dan nilai digit.",
        "Membandingkan nilai digit",
        "Pasangan menyusun kad 352 dan 527, membulatkan digit 5 dan merekod tempat serta nilainya. Mereka bertukar jawapan dan menjelaskan mengapa digit yang sama mempunyai nilai berbeza. Guru menyemak alasan menggunakan blok.",
        "Pentaksiran nilai digit",
        "Murid tentukan tempat dan nilai digit 7 dalam 374, 2 dalam 208, 9 dalam 691 dan 4 dalam 845. Guru semak jawapan puluh/70, ratus/200, puluh/90, puluh/40 dan merekod murid yang memenuhi kriteria 3/4."
    ],
    "MT2-PDP-007": [
        "Sifar sebagai pemegang tempat",
        "Guru meminta murid membina 306 dan 630 dengan blok. Murid menunjukkan lajur yang tiada blok serta menyatakan nilai digit sifar. Guru membezakan tempat sa dan puluh walaupun nilainya sama-sama sifar.",
        "Tukar kedudukan digit",
        "Pasangan menyusun digit 2, 0 dan 5 menjadi 205, 520 dan 502. Mereka merekod kedudukan dan nilai digit 2, kemudian membandingkan digit sifar. Guru meminta murid membuktikan jawapan pada carta nilai tempat.",
        "Semak tempat dan nilai",
        "Murid tentukan tempat dan nilai digit 5 dan 0 dalam 503, 3 dalam 731 serta 6 dalam 176. Guru semak ratus/500, puluh/0, puluh/30 dan sa/6, kemudian merekod murid yang menguasai sekurang-kurangnya tiga item termasuk sifar."
    ],
    "MT2-PDP-008": [
        "Cerakin melalui model",
        "Guru tunjuk model 572 dan menulis 5 ratus + 7 puluh + 2 sa, kemudian 500 + 70 + 2 = 572. Murid menerangkan perbezaan cerakin nilai tempat dan nilai digit serta membina semula nombor daripada cerakinnya.",
        "Dua bentuk cerakin",
        "Pasangan membina 408 dan 630 pada carta nilai tempat. Mereka merekod kedua-dua bentuk cerakin dan membandingkan nilai sifar. Guru menyemak sama ada jumlah nilai digit membentuk nombor asal.",
        "Cerakin kendiri",
        "Murid cerakinkan 294, 705, 810 dan 963 mengikut kedua-dua bentuk. Guru semak nilai digit 200+90+4, 700+0+5, 800+10+0 dan 900+60+3 serta padanan tempat; murid membetulkan cerakin melalui model."
    ],
    "MT2-PDP-009": [
        "Banding dari nilai tertinggi",
        "Guru banding 254 dengan 354 menggunakan carta nilai tempat. Murid menyatakan digit ratus yang menentukan nilai lebih besar. Apabila membanding 623 dengan 643, murid menerangkan mengapa perbandingan diteruskan ke lajur puluh.",
        "Buktikan perbandingan",
        "Pasangan membanding 415/418 dan 97/457 menggunakan carta atau garis nombor. Murid menunjukkan kedudukan nombor, menyatakan lebih besar atau lebih kecil dan menjelaskan digit penentu. Guru membimbing pasangan yang hanya melihat digit sa.",
        "Pilih nombor tepat",
        "Murid pilih lebih besar bagi 268/286, 509/590, 88/101 serta lebih kecil bagi 715/712 dan 998/1 000. Guru semak 286, 590, 101, 712 dan 998 serta meminta alasan ringkas sebelum mencatat penguasaan."
    ],
    "MT2-PDP-010": [
        "Menyusun kad nombor",
        "Guru papar 215, 160, 206 dan 170 pada kad. Murid menyusun daripada kecil ke besar menggunakan nilai tempat, kemudian menyongsangkan urutan. Guru menegaskan istilah tertib menaik dan tertib menurun.",
        "Cabaran tertib",
        "Pasangan menyusun 120, 126, 122 dan 124 dalam kedua-dua tertib. Seorang memilih arah, seorang menyusun kad serta menerangkan kedudukan nombor. Rakan bertukar tugas dan menyemak susunan melalui garis nombor.",
        "Empat set susunan",
        "Murid susun menaik 809,920,909,816; menurun 461,416,641,614; menaik 99,109,90,100; menurun 705,750,507,570. Guru semak setiap urutan dengan nilai tempat dan meminta murid menerangkan pembetulan bagi set yang tersalah arah."
    ],
    "MT2-PDP-011": [
        "Mengenal arah dan sela",
        "Guru tunjuk 200,300,400 serta 630,620,610 pada garis nombor. Murid menentukan arah dan beza antara nombor berturutan. Guru meminta murid menyambung urutan secara lisan dan menunjukkan lompatan pada garis nombor.",
        "Bilang bersama rakan",
        "Pasangan memilih kad sela 3, 6, 8, 10 atau 100. Mereka menentukan nombor mula dan arah, membilang beberapa langkah, kemudian menukar peranan. Guru menyemak sela dan membimbing murid jika urutan berubah arah.",
        "Lengkapkan rangkaian",
        "Murid isi 157,156,__,154; 105,110,__,120; 400,406,__,418; 800,792,__,776; 718,618,__,418. Guru semak 155,115,412,784,518 dan meminta murid membuktikan sela setiap rangkaian."
    ],
    "MT2-PDP-012": [
        "Anggaran daripada rujukan",
        "Guru banding bekas rujukan 200 pembilang dengan bekas hampir separuh penuh. Murid menyatakan anggaran lebih kurang 100 dan kurang daripada 200. Guru membincangkan sebab anggaran tidak perlu sama dengan kiraan sebenar.",
        "Anggar dan beri alasan",
        "Pasangan membandingkan empat kumpulan objek dengan set rujukan tanpa mengira satu demi satu. Mereka mencatat anggaran dan menggunakan istilah lebih kurang, kurang daripada atau lebih daripada. Guru membimbing murid menyemak melalui kiraan berkumpulan.",
        "Anggaran munasabah",
        "Guru sediakan empat set gambar berskala sama: hampir separuh daripada 200, jelas kurang daripada 100, jelas lebih daripada 50 dan hampir sama dengan 400. Murid memberi anggaran dan alasan; guru menilai kewajaran berdasarkan gambar, bukan satu jawapan tetap."
    ],
    "MT2-PDP-013": [
        "Garis nombor dan sempadan",
        "Guru tandakan 230, 235 dan 240 pada garis nombor. Murid letak 232 dan 237, banding jarak ke puluh terdekat serta tentukan keputusan bagi 235. Guru kaitkan strategi yang sama dengan pembundaran kepada ratus.",
        "Padanan nombor dengan nilai bundar",
        "Pasangan lukis garis nombor bagi 465 dan 734, tandakan dua hujung serta titik tengah. Murid bundarkan 465 kepada puluh dan 734 kepada ratus. Rakan menyemak kedudukan dan menerangkan alasan; guru membimbing kes sempadan.",
        "Pentaksiran pembundaran",
        "Murid bundarkan 341, 485 dan 799 kepada puluh serta 734 dan 851 kepada ratus. Guru semak 340, 490, 800, 700 dan 900; murid betulkan jawapan menggunakan garis nombor sebelum merekod penguasaan 4/5."
    ],
    "MT2-PDP-014": [
        "Uji titik tengah",
        "Guru papar 859, 649 dan 650 pada garis nombor ratus. Murid membanding jarak ke dua ratus bersebelahan dan menyatakan sebab 859 menjadi 900, 649 menjadi 600 dan 650 menjadi 700. Guru semak alasan titik tengah.",
        "Cabaran kad dan syiling",
        "Pasangan ambil kad nombor tiga digit; lambungan syiling menentukan puluh atau ratus terdekat. Seorang membundarkan, seorang menyemak pada garis nombor; kemudian tukar peranan. Guru pilih jawapan bercanggah untuk dibincangkan.",
        "Pentaksiran nilai bundar",
        "Murid bundarkan 421, 655, 907 kepada ratus; 257 kepada puluh; pilih nombor yang menjadi 360 daripada 354, 355, 364, 365. Guru semak 400, 700, 900, 260 serta 355 dan 364; rekod 4/5 tugasan tepat."
    ],
    "MT2-PDP-015": [
        "Jejak perubahan tetap",
        "Guru paparkan 118, 120, 122, 124 dan 635, 535, 435. Murid menulis beza antara dua nombor berturutan pada petak nombor, menyatakan arah dan sela. Guru menerangkan mengapa sela tetap perlu diperiksa pada setiap pasangan.",
        "Detektif pola",
        "Pasangan menerima kad pola menaik dan menurun. Mereka padankan kad dengan arah serta sela, kemudian buktikan pilihan dengan dua beza berturutan. Guru meminta murid membanding pola yang mempunyai arah sama tetapi sela berlainan.",
        "Kenal arah dan sela",
        "Murid nyatakan arah dan sela bagi 231,234,237; 928,938,948; 795,790,785; 516,512,508; 700,600,500. Guru semak naik 3, naik 10, turun 5, turun 4, turun 100 serta rekod penguasaan 4/5."
    ],
    "MT2-PDP-016": [
        "Sambung pola berpandu",
        "Guru tunjuk 216, 219, 222 pada jalur nombor; murid menentukan sela 3 dan menambah nombor seterusnya. Guru tunjuk cara menyemak nombor sebelum dan selepas ruang kosong agar semua beza tetap.",
        "Bina pola rakan",
        "Pasangan susun 645,650,655,660,665, nyatakan aturan dan bina pola menurun tujuh-tujuh daripada nombor pilihan. Rakan melengkapkan pola yang mempunyai ruang kosong dan menjelaskan cara menyemaknya.",
        "Lengkap dan bina pola",
        "Murid lengkapkan 783,789,795,__,807; 103,106,109,__; 465,365,__,165; 320,316,__,308; bina lima nombor menaik lapan-lapan dari 200. Guru semak 801,112,265,312; 200,208,216,224,232 serta sasaran 4/5 termasuk pola binaan."
    ],
    "MT2-PDP-017": [
        "Tafsir petunjuk nombor",
        "Guru paparkan petunjuk tujuh ratus, sifar puluh dan empat sa. Murid membina 704 dengan kad digit dan menulis namanya dalam perkataan. Guru membimbing murid menanda maklumat penting dan mengenal kehendak masalah.",
        "Selesaikan situasi harian",
        "Pasangan banding rekod bacaan 248, 268 dan 246 menggunakan jadual. Mereka lukis garis nombor untuk mencari 10 kurang daripada 458, kemudian terangkan mengapa jawapan memenuhi kehendak soalan. Guru menyemak strategi dan alasan.",
        "Empat masalah kendiri",
        "Murid tulis nombor enam ratus, sifar puluh, sembilan sa dalam perkataan; bina nombor terbesar daripada 3,8,1; pilih pemenang kuiz 780,810,800; cari 10 kurang daripada 458. Guru semak enam ratus sembilan, 831, 810, 448 dan alasan 3/4."
    ],
    "MT2-PDP-018": [
        "Imbas kembali konsep nombor",
        "Guru edar kad nilai tempat dan pimpin murid menyebut nilai ratus, puluh dan sa. Murid menyusun kad sambil mengulang aturan pembundaran. Guru soal cara memilih nombor terbesar dan membetulkan kesilapan konsep.",
        "Jelajah stesen nombor",
        "Pasangan bergerak antara stesen: susun 315,351,153; tulis 507 dalam perkataan; tentukan nilai digit 4 dalam 742. Murid catat hasil dan menyemak dengan pasangan berikutnya; guru memantau kemahiran yang belum dikuasai.",
        "Pentaksiran gabungan",
        "Murid susun menaik 218,281,128; tulis 609 dalam perkataan; nyatakan nilai digit 5 dalam 352; bundarkan 685 kepada ratus; pilih kutipan tertinggi daripada 403,430,340. Guru semak 128,218,281; enam ratus sembilan; 50; 700; 430 dan rekod 4/5."
    ],
    "MT2-PDP-019": [
        "Pilih operasi dan model tambah",
        "Guru tunjuk kad situasi 20+30, 20−5, 3×4 dan 12÷3. Murid pilih simbol dan menerangkan tindakannya. Guru modelkan 120+6 dan 120+50 dengan blok asas; murid merekod nilai mengikut lajur.",
        "Tambah bersama pasangan",
        "Pasangan jumlahkan 231+62 dan 142+205 melalui garis nombor dan carta nilai tempat. Seorang mengira dan seorang menyemak dengan model. Mereka menerangkan mengapa digit mesti disusun mengikut nilai tempat.",
        "Pentaksiran pengiraan dan simbol",
        "Murid kira 310+4, 210+60, 312+125, 504+202, 145+230; padankan empat kad situasi dengan +, −, ×, ÷. Guru semak 314, 270, 437, 706, 375 dan ketepatan simbol; rekod sasaran 4/5 tambah serta empat padanan."
    ],
    "MT2-PDP-022": [
        "Penolakan tanpa pertukaran",
        "Guru bina 675 pada carta ratus, puluh dan sa, kemudian keluarkan 243 blok mengikut nilai tempat. Murid menyatakan baki 432 dan menulis bentuk lazim. Guru menegaskan penolakan bermula pada lajur sa.",
        "Semak lajur bersama",
        "Pasangan selesaikan 586−254 dan 798−365 dengan carta nilai tempat. Seorang menunjukkan pengeluaran blok, seorang mencatat bentuk lazim dan menyemak melalui tambah. Guru membimbing murid yang tersalah susun digit.",
        "Empat penolakan kendiri",
        "Murid jawab 468−125, 759−236, 987−654 dan 647−313. Guru semak 343, 523, 333 dan 334, meminta murid menyemak satu jawapan dengan tambah serta merekod 3/4 tepat."
    ],
    "MT2-PDP-023": [
        "Pertukaran puluh kepada sa",
        "Guru bina 352 dan tunjuk mengapa dua sa tidak cukup untuk menolak enam sa. Murid menukar satu puluh kepada sepuluh sa, mengeluarkan 126 dan merekod baki 226. Guru kaitkan pertukaran dengan bentuk lazim.",
        "Demonstrasi pertukaran",
        "Pasangan selesaikan 463−217 dan 574−238 menggunakan carta nilai tempat. Murid bergilir menunjukkan pertukaran satu puluh, menulis digit baharu serta menerangkan sebab baki berubah. Guru semak model sebelum jawapan.",
        "Pentaksiran pengumpulan semula",
        "Murid jawab 241−116, 563−247, 785−369 dan 692−418. Guru semak 125, 316, 416 dan 274 termasuk langkah pertukaran. Murid membetulkan satu kesilapan menggunakan blok; guru merekod 3/4 tepat."
    ],
    "MT2-PDP-024": [
        "Strategi imbangan beza",
        "Guru tunjuk kesamaan beza pada garis nombor: (452−198) = (454−200) = 254. Murid menerangkan mengapa menambah dua kepada kedua-dua nombor mengekalkan beza. Guru banding strategi itu dengan cerakin 536−214.",
        "Cari nombor tersembunyi",
        "Pasangan cari anu dalam 735−?=412 melalui tolak dan semak 412+323=735. Mereka terangkan nombor yang diketahui serta yang perlu dicari. Guru membimbing murid membezakan anu pada nombor awal dan nombor yang ditolak.",
        "Uji strategi dan anu",
        "Murid jawab 643−298, 821−399, 654−?=321 dan ?−247=352. Guru semak jawapan (345, 422, 333, 599) dan operasi songsang bagi anu. Rekod 3/4 termasuk satu anu."
    ],
    "MT2-PDP-025": [
        "Penolakan melibatkan sifar",
        "Guru modelkan 910−584 menggunakan abakus jika ada atau blok asas. Murid mengikuti pertukaran antara ratus, puluh dan sa lalu menulis bentuk lazim. Guru membanding model dengan pengiraan dan mengesan kesilapan pada lajur sifar.",
        "Buktikan pengiraan",
        "Pasangan selesaikan (704−389) dan (509−?=72). Seorang menunjukkan pertukaran dengan model dan seorang menulis bentuk lazim atau operasi songsang. Murid menyemak nilai yang dipindahkan sebelum bertukar peranan.",
        "Penolakan dan anu kendiri",
        "Murid jawab 500−236, 900−457, 631−284 dan 609−?=172. Guru semak jawapan (264, 443, 347, 437) melalui tambah semula. Rekod 3/4 termasuk satu anu."
    ],
    "MT2-PDP-026": [
        "Dua langkah penolakan",
        "Guru modelkan 289−60−105; murid merekod baki pertama 229 dan baki akhir 124. Guru tunjuk 325−81−33, dan murid merekod 244 sebelum 211. Guru tekankan urutan kiri ke kanan dan catatan baki.",
        "Baki perantaraan",
        "Pasangan selesaikan 600−95−400 dan 463−128−35 pada carta nilai tempat. Seorang merekod baki pertama dan seorang menolak nombor berikutnya. Murid menerangkan mengapa baki pertama digunakan pada langkah kedua; guru menyemak.",
        "Pentaksiran dua langkah",
        "Murid kira 376−24−30, 547−82−165, 800−200−75, 925−321−45 dan 418−139−26. Guru semak 322, 300, 525, 559, 253 serta baki perantaraan; rekod sasaran 4/5."
    ],
    "MT2-PDP-027": [
        "Jejak baki menggunakan model",
        "Guru tunjuk 498−32−21 menggunakan abakus atau blok. Murid merekod baki 466 dan 445, kemudian semak dengan tambah 445+21+32. Guru menerangkan kepentingan menyemak setiap peringkat.",
        "Penyemak baki",
        "Pasangan bergilir mengira dan menyemak 820−123−167 serta 537−86−371. Murid tulis baki pertama sebelum meneruskan pengiraan dan sahkan jawapan menggunakan tambah. Guru bincang kesilapan susunan lajur.",
        "Dua langkah secara individu",
        "Murid kira 665−43−28, 721−132−69, 900−427−83, 456−98−117 dan 810−215−104. Guru semak 594, 520, 390, 241, 491 dan dua langkah bagi setiap tugasan; rekod 4/5."
    ],
    "MT2-PDP-028": [
        "Tukar ayat kepada cerita",
        "Guru bina cerita untuk 342+269 dan 295−188 dengan gambar buku atau buah. Murid menyebut kuantiti awal, tindakan tambah atau tolak dan kehendak soalan. Guru menegaskan unit yang konsisten serta nilai yang sepadan.",
        "Bengkel cerita matematik",
        "Pasangan pilih gambar buku, buah atau baju dan bina cerita untuk 104+120+135 serta 518−246−137. Mereka bertukar cerita; rakan menulis semula ayat matematik untuk menguji padanan. Guru membimbing urutan tindakan.",
        "Reka empat cerita kendiri",
        "Murid reka cerita bagi 152+236=388, 420−115=305, 120+210+35=365 dan 650−180−70=400. Guru menilai kuantiti, tindakan, soalan dan jawapan yang sepadan; rekod 3/4 cerita munasabah."
    ],
    "MT2-PDP-029": [
        "Tafsir dan modelkan masalah",
        "Guru modelkan 126+279 melalui jadual dan 374−96 melalui model bar. Murid menanda kuantiti diketahui, kehendak masalah dan operasi. Guru meminta murid menyemak sama ada unit serta jawapan munasabah.",
        "Bincang dua situasi",
        "Pasangan analisis 218 buku cerita dan 157 buku fakta serta 465 mangga yang dijual 128. Murid lukis model, tulis ayat matematik, kira dan nyatakan unit. Rakan menerangkan sebab memilih tambah atau tolak.",
        "Masalah kendiri",
        "Murid selesaikan 246+135 tin, 528−163 batang pensel, 307+196 buah buku dan 630−248 biji buah. Guru semak 381 tin, 365 batang, 503 buah, 382 biji serta ayat matematik; rekod 3/4."
    ],
    "MT2-PDP-030": [
        "Tentukan kuantiti rujukan",
        "Guru tunjuk model bar bagi situasi lebih 54 dan kurang 136. Murid label kuantiti rujukan, beza dan kuantiti yang dicari. Guru membimbing murid memilih operasi daripada hubungan kuantiti, bukan kata kunci sahaja.",
        "Analisis jadual peserta",
        "Pasangan gunakan jadual 306 peserta dewasa dan 129 kanak-kanak. Mereka kira jumlah dan beza, kemudian tulis dua ayat jawapan dengan unit. Guru meminta pasangan menerangkan perbezaan kehendak kedua-dua soalan.",
        "Pentaksiran lima situasi",
        "Murid selesaikan 245 buku dan 38 lebih; 316 biji dan 97 kurang; jumlah 187+246 peserta; beza 405−189 peserta; tinggi 128 cm dan 3 cm lebih. Guru semak 283, 219, 433, 216, 131 cm serta strategi dan unit; rekod 4/5."
    ],
    "MT2-PDP-031": [
        "Darab melalui kumpulan sama banyak",
        "Guru susun empat dulang dengan tiga pembilang setiap satu. Murid mengira jumlah melalui 3+3+3+3=12 dan memadankan 4×3=12. Guru menerangkan maksud bilangan kumpulan dan bilangan objek setiap kumpulan.",
        "Bina model dan ayat darab",
        "Pasangan membina dua kumpulan lima objek dan tiga kumpulan empat objek. Seorang menyusun pembilang, seorang merekod ayat tambah berulang dan darab. Mereka bertukar peranan dan menyemak bilangan kumpulan.",
        "Pentaksiran ayat darab",
        "Murid bina ayat darab bagi dua kumpulan 4, lima kumpulan 2, tiga kumpulan 3 dan empat kumpulan lima objek. Guru semak 2×4=8, 5×2=10, 3×3=9, 4×5=20; rekod 3/4 tepat."
    ],
    "MT2-PDP-032": [
        "Putar tatasusunan",
        "Guru susun dua baris lima pembilang dan putarkan susunan. Murid mengira jumlah yang tidak berubah serta menulis 2×5=5×2=10. Guru menjelaskan hubungan bilangan baris dan lajur dengan ayat darab.",
        "Banding dua susunan",
        "Pasangan bina tatasusunan 3×4 dan 2×6, putarkan setiap susunan dan tulis kedua-dua ayat darab. Murid menerangkan mengapa hasil darab sama walaupun baris dan lajur bertukar.",
        "Pentaksiran pasangan fakta",
        "Murid bina pasangan ayat bagi 2×3, 3×4, 4×5 dan 2×7. Guru semak 2×3=3×2=6; 3×4=4×3=12; 4×5=5×4=20; 2×7=7×2=14. Rekod 3/4 tepat."
    ],
    "MT2-PDP-033": [
        "Bina sifir daripada pola",
        "Guru tunjuk lompatan dua-dua dan tiga-tiga pada garis nombor. Murid membina jadual sifir 2 dan 3, kemudian menggunakan dua kali hasil sifir 2 untuk memperoleh sifir 4 daripada pola. Guru semak perkaitan setiap kumpulan.",
        "Lengkap jadual sifir",
        "Pasangan gunakan kad kumpulan sama banyak untuk membina pola sifir 4 dan 5 menggunakan kad. Seorang melengkapkan jadual, seorang menyemak melalui tambah berulang. Murid menerangkan perubahan hasil apabila bilangan kumpulan bertambah.",
        "Semak empat sifir",
        "Murid jawab 7×2, 6×3, 8×4 dan 9×5. Guru semak hasil 14, 18, 32 dan 45, minta murid tunjuk strategi bagi satu fakta serta merekod 3/4 tepat."
    ],
    "MT2-PDP-034": [
        "Hubungkan sifir 3 dan 6",
        "Guru bina tiga kumpulan enam objek sebagai dua set tiga bagi setiap kumpulan. Murid menggunakan dua kali hasil sifir 3 untuk membina sifir 6 dan meneruskan pola enam-enam. Guru semak pengiraan melalui garis nombor.",
        "Bina sifir 7",
        "Pasangan menyusun kumpulan tujuh objek, merekod hasil bagi bilangan kumpulan berbeza dan melengkapkan garis nombor. Mereka menukar kad soalan serta menyemak jawapan berdasarkan pola tambah tujuh.",
        "Uji sifir 6 dan 7",
        "Murid jawab 4×6, 8×6, 3×7 dan 9×7. Guru semak 24, 48, 21 dan 63 serta meminta penerangan satu strategi pengiraan. Rekod 3/4 tepat."
    ],
    "MT2-PDP-035": [
        "Pola sifir 8 dan 9",
        "Guru modelkan sifir 8 melalui dua kali hasil sifir 4 dan sifir 9 melalui kumpulan sembilan. Murid memerhatikan beza hasil berturutan serta menyemak dengan pembilang. Guru menerangkan strategi mendapatkan fakta yang belum dihafal.",
        "Jadual sifir berlubang",
        "Pasangan melengkapkan jadual sifir 8 dan 9 pada kad. Seorang menggunakan pola, seorang menyemak melalui tambah berulang. Mereka menerangkan jawapan yang bercanggah sebelum guru mengesahkan hasil.",
        "Pentaksiran fakta darab",
        "Murid jawab 3×8, 7×8, 4×9 dan 8×9. Guru semak 24, 56, 36, 72 dan meminta murid membuktikan satu jawapan melalui pola. Rekod 3/4 tepat."
    ],
    "MT2-PDP-036": [
        "Imbas kembali fakta",
        "Guru menggunakan kad sifir 2 hingga 9 untuk ulang kaji. Murid pilih strategi kumpulan sama banyak, pola atau fakta yang diketahui untuk mendapatkan hasil. Guru membincangkan fakta yang kerap dikelirukan tanpa bergantung pada hafalan sahaja.",
        "Padanan pantas dengan alasan",
        "Pasangan memadankan kad ayat darab dengan kad hasil pada papan putih mini. Mereka bergilir sebagai penjawab dan penyemak, menerangkan strategi jika tersalah, lalu mengulang kad yang belum dikuasai.",
        "Pentaksiran lapan fakta",
        "Murid jawab 7×2, 6×3, 8×4, 9×5, 4×6, 3×7, 7×8 dan 8×9. Guru semak 14, 18, 32, 45, 24, 21, 56, 72 dan merekod penguasaan 6/8."
    ],
    "MT2-PDP-037": [
        "Kumpulan satu, kosong dan sepuluh",
        "Guru sediakan empat piring dan modelkan empat kumpulan satu, kosong dan sepuluh manik. Murid menulis 4×1=4, 4×0=0, 4×10=40 dan menjelaskan maksud kumpulan kosong. Guru menghubungkan model dengan jadual sifir.",
        "Banding pola hasil",
        "Pasangan lengkapkan jadual sifir 1, 0 dan 10 hingga sembilan. Murid menerangkan hasil sifir 1, hasil sifir 0 serta pertambahan sepuluh bagi sifir 10 pada jadual. Guru menyemak kefahaman dengan pertukaran bilangan kumpulan.",
        "Pentaksiran tiga sifir",
        "Murid jawab 7×1; 6×0; 8×10; 4×?=40; ?×1=9; 5×?=0. Guru semak 7, 0, 80, 10, 9, 0 dan rekod 5/6 termasuk satu fakta setiap sifir."
    ],
    "MT2-PDP-038": [
        "Kira skor sasaran",
        "Guru tunjuk jadual skor bagi enam sasaran bernilai 1, tiga sasaran bernilai 5 dan sifar sasaran bernilai 10 mata. Murid tulis 6×1, 3×5 dan 0×10, kemudian terangkan makna setiap hasil. Guru kaitkan skor dengan pola sifir.",
        "Cabaran kad skor",
        "Pasangan bermain kad soalan dan jawapan secara bergilir menggunakan penutup botol berlabel. Mereka menyemak sifir yang belum dikuasai dan mencari dua ayat darab yang memberikan hasil sama. Guru meminta alasan melalui model.",
        "Pentaksiran fakta campuran",
        "Murid kira 7×10; 9×0; 8×1; 6×4; 3×8; ?×5=35. Guru semak 70, 0, 8, 24, 24, 7 serta padanan 6×4 dan 3×8. Rekod 5/6 dan satu pasangan hasil sama."
    ],
    "MT2-PDP-039": [
        "Kumpulkan objek mengikut saiz",
        "Guru agihkan sepuluh pembilang ke dalam bekas, dua objek setiap bekas. Murid mengira lima kumpulan dan menulis 10÷2=5. Guru membezakan jumlah objek, saiz kumpulan dan bilangan kumpulan.",
        "Bina kumpulan sama banyak",
        "Pasangan kumpulkan 16 objek empat-empat dan 18 objek tiga-tiga. Seorang menyusun, seorang mencatat ayat bahagi dan menyemak tiada objek tertinggal. Mereka bertukar peranan sebelum menerangkan hasil.",
        "Pentaksiran pengumpulan",
        "Murid kumpulkan lapan objek dua-dua, 12 empat-empat, 15 lima-lima dan 20 empat-empat. Guru semak bilangan kumpulan 4, 3, 3, 5 serta model yang betul; rekod 3/4."
    ],
    "MT2-PDP-040": [
        "Kongsi sama rata",
        "Guru mengagihkan 12 pembilang satu demi satu kepada tiga penerima. Murid menyemak setiap penerima mendapat empat objek dan menulis 12÷3=4. Guru membincangkan perbezaan pengongsian dengan pengumpulan mengikut saiz.",
        "Agih dan semak",
        "Pasangan kongsi 16 objek kepada empat penerima dan 18 objek kepada tiga penerima. Seorang mengagih, seorang memastikan setiap penerima mendapat bilangan sama, kemudian mereka menulis ayat bahagi dan bertukar peranan.",
        "Pentaksiran pengongsian",
        "Murid kongsi sepuluh objek kepada dua penerima, 16 kepada empat, 25 kepada lima dan 21 kepada tiga. Guru semak 5, 4, 5, 7 objek setiap penerima serta agihan sama rata; rekod 3/4."
    ],
    "MT2-PDP-041": [
        "Bahagi melalui tolak berulang",
        "Guru modelkan 16−4−4−4−4=0 pada garis nombor. Murid mengira empat lompatan dan menulis 16÷4=4. Guru menerangkan bahawa bilangan lompatan, bukan saiz lompatan, ialah hasil bagi.",
        "Lompatan menurun",
        "Pasangan gunakan garis nombor untuk 18÷3 dan 30÷5. Mereka mula daripada jumlah objek, menolak kuantiti sama hingga sifar dan mengira bilangan langkah. Guru menyemak arah serta saiz lompatan.",
        "Pentaksiran tolak berulang",
        "Murid jawab 12÷3, 20÷5, 24÷4 dan 28÷4 serta tunjuk satu tolak berulang. Guru semak 4, 4, 6, 7 dan langkah yang berakhir pada sifar; rekod 3/4."
    ],
    "MT2-PDP-042": [
        "Hubungkan darab dengan bahagi",
        "Guru papar tatasusunan 3×6=18. Murid membina 18÷3=6 dan 18÷6=3 daripada baris dan lajur yang sama. Guru menerangkan bagaimana fakta darab membantu mendapatkan dan menyemak hasil bahagi.",
        "Bina keluarga fakta",
        "Pasangan membina model untuk 4×6=24 dan 5×7=35. Mereka menulis fakta darab serta dua fakta bahagi bagi setiap model, bertukar kad dan menyemak sama ada ketiga-tiga nombor digunakan dengan betul.",
        "Pentaksiran fakta songsang",
        "Murid jawab 18÷2, 24÷3, 32÷4 dan 40÷5 serta semak satu jawapan menggunakan darab. Guru semak 9, 8, 8, 8 dan operasi songsang; rekod 3/4."
    ],
    "MT2-PDP-043": [
        "Bina fakta bahagi daripada pola",
        "Guru modelkan sifir bahagi 2 dan 4 melalui lompatan menurun pada garis nombor. Murid menghubungkan bilangan lompatan dengan hasil bahagi dan fakta darab. Guru menunjukkan cara menyemak jika hasil belum dihafal.",
        "Lengkap jadual bahagi",
        "Pasangan bina sifir bahagi 3 dan 5 menggunakan pembilang serta fakta darab. Mereka melengkapkan jadual, bergilir menyoal dan menjelaskan hasil melalui operasi songsang. Guru membimbing fakta yang masih mengelirukan.",
        "Pentaksiran empat sifir",
        "Murid jawab 18÷2, 21÷3, 32÷4 dan 35÷5. Guru semak 9, 7, 8, 7 dan minta murid membuktikan satu hasil dengan darab. Rekod 3/4 tepat."
    ],
    "MT2-PDP-044": [
        "Bina fakta daripada darab",
        "Guru papar kad 6×8=48 dan 7×8=56. Murid membina ayat bahagi yang sepadan serta menunjukkan bilangan kumpulan dengan pembilang. Guru membimbing murid menggunakan fakta darab yang diketahui untuk mendapatkan hasil bahagi.",
        "Jadual sifir 8 dan 9",
        "Pasangan bina jadual bahagi 8 dan 9 melalui tolak berulang dan kad fakta. Seorang memilih gandaan, seorang menentukan hasil bahagi dan menyemak melalui darab. Mereka bertukar peranan selepas setiap kad.",
        "Semakan empat sifir",
        "Murid jawab 48÷6, 56÷7, 72÷8 dan 63÷9. Guru semak hasil (8, 8, 9, 7), minta murid menerangkan satu fakta songsang serta merekod penguasaan 3/4."
    ],
    "MT2-PDP-045": [
        "Hubungan keluarga fakta",
        "Guru gunakan kad 45÷5=9 dan 45÷9=5. Murid membina fakta darab yang berkaitan dan mengenal pasti kedudukan anu. Guru menerangkan cara mencari pembahagi atau nombor yang dibahagi.",
        "Cari anu secara berpasangan",
        "Pasangan menerima kad ayat bahagi dengan anu pada kedudukan berlainan. Murid memilih fakta darab, melengkapkan ayat dan menguji jawapan dengan menggantikan anu. Guru membimbing murid membezakan pembahagi dengan hasil bahagi.",
        "Pentaksiran fakta campuran",
        "Murid lengkapkan 24÷?=4, ?÷7=8, 72÷9=? dan 40÷?=5. Guru semak jawapan (6, 56, 8, 8) serta langkah semakan melalui darab; rekod 3/4 tepat."
    ],
    "MT2-PDP-046": [
        "Teroka pembahagian khas",
        "Guru tunjuk lapan pembilang dibahagi dengan satu, 30 dikumpul sepuluh-sepuluh dan sifar objek dikongsi kepada empat penerima. Murid merekod 8÷1=8, 30÷10=3 dan 0÷4=0. Guru bezakan sifar sebagai nombor dibahagi daripada pembahagi sifar yang tidak ditakrifkan.",
        "Kumpul sepuluh-sepuluh",
        "Pasangan membentuk kumpulan sepuluh daripada 40 dan 70 pembilang. Seorang merekod hasil, seorang menyemak dengan fakta darab. Guru menguji kefahaman murid dengan menukar bilangan objek atau penerima.",
        "Semakan enam fakta",
        "Murid jawab 9÷1; 60÷10; 0÷7; 80÷10; 10÷10; 4÷0. Guru semak (9; 6; 0; 8; 1; tidak ditakrifkan) dan rekod 5/6 termasuk pembahagi sifar."
    ],
    "MT2-PDP-047": [
        "Bina jadual daripada darab",
        "Guru papar carta sifir darab 1 hingga 10 dan tunjuk cara mendapatkan fakta bahagi. Murid menghubungkan gandaan dengan hasil bahagi serta menerangkan cara menyemak menggunakan darab.",
        "Cari hasil bahagi yang sama",
        "Pasangan mencari tiga ayat yang menghasilkan 8, seperti 8÷1, 16÷2 dan 80÷10. Murid mencatat persamaan hasil pada papan mini, menerangkan pilihan dan menukar kad kuiz dengan rakan.",
        "Pentaksiran fakta bahagi",
        "Murid jawab 54÷6; 72÷8; 35÷7; 40÷10; 0÷3; ?÷7=5. Guru semak (9; 9; 5; 4; 0; 35) dan satu semakan darab; rekod 5/6."
    ],
    "MT2-PDP-048": [
        "Kongsi objek berbaki",
        "Guru agihkan 11 pembilang kepada tiga penerima secara sama rata. Murid kenal pasti tiga objek setiap penerima dan baki dua, lalu menulis 11÷3=3 baki dua. Guru menerangkan mengapa baki mesti kurang daripada pembahagi.",
        "Model kumpulan dan baki",
        "Pasangan kumpulkan 23 objek enam-enam. Mereka mencatat tiga kumpulan lengkap dan baki lima, kemudian menyemak jumlah melalui darab tambah baki. Guru membimbing murid yang memasukkan baki sebagai kumpulan lengkap.",
        "Pentaksiran situasi berbaki",
        "Murid kongsi 15 pelekat kepada 2 murid, 29 kad kepada 3 murid, kumpul 37 pensel empat-empat dan 47 buku lima-lima. Guru semak (7 b1; 9 b2; 9 b1; 9 b2), dengan b bermaksud baki. Rekod 3/4."
    ],
    "MT2-PDP-049": [
        "Semak hasil dan baki",
        "Guru modelkan 43÷5=8 baki 3 dengan fakta 8×5=40. Murid menyemak bahawa 8×5+3=43 dan baki lebih kecil daripada lima. Guru tunjuk cara memilih gandaan terdekat yang tidak melebihi nombor asal.",
        "Banding jawapan",
        "Pasangan menilai dua cadangan jawapan untuk 30÷8, iaitu 3 baki 6 dan 2 baki 14 objek. Mereka membuktikan kedua-dua jumlah dengan darab tambah baki, lalu menjelaskan mengapa hanya baki enam memenuhi syarat.",
        "Pentaksiran empat operasi",
        "Murid jawab 19÷4, 26÷5, 47÷7 dan 38÷8. Guru semak (4 baki 3; 5 baki 1; 6 baki 5; 4 baki 6), minta satu semakan songsang dan rekod 3/4."
    ],
    "MT2-PDP-050": [
        "Gandaan terdekat",
        "Guru gunakan jadual sifir 9 untuk memilih 36 sebagai gandaan terdekat di bawah 40. Murid memperoleh 40÷9=4 baki 4 dan menyemak dengan darab tambah baki. Guru membandingkan keadaan apabila nombor asal ialah gandaan tepat.",
        "Teroka pola baki",
        "Pasangan bina jadual bagi nombor berturutan dengan pembahagi 9 atau 10 pada jadual. Mereka mencatat hasil dan baki, mengesan bila baki kembali kepada sifar serta menerangkan perubahan hasil bahagi. Guru menyemak pola.",
        "Uji pengiraan berbaki",
        "Murid jawab 17÷9, 40÷9, 56÷10 dan 98÷10. Guru semak (1 baki 8; 4 baki 4; 5 baki 6; 9 baki 8), minta murid nyatakan gandaan yang digunakan serta rekod 3/4."
    ],
    "MT2-PDP-051": [
        "Buktikan pembahagian berbaki",
        "Guru modelkan 23÷4=5 baki 3 dengan pembilang. Murid menyemak 5×4+3=23 dan menerangkan sebab baki tiga bukan kumpulan lengkap. Guru mengaitkan pengiraan dengan cerita pengumpulan objek.",
        "Banding dua cerita",
        "Pasangan bina cerita bagi 38÷6=6 baki 2 dan satu situasi tanpa baki. Mereka melukis kumpulan, menulis ayat bahagi dan menerangkan maksud baki dalam cerita. Guru menyemak unit dan makna hasil.",
        "Pentaksiran empat situasi",
        "Murid bahagi 17 objek kepada 2, 31 kepada 3, kumpul 43 empat-empat dan 58 sepuluh-sepuluh. Guru semak (8 baki 1; 10 baki 1; 10 baki 3; 5 baki 8) serta satu semakan darab tambah baki. Rekod 3/4."
    ],
    "MT2-PDP-052": [
        "Tukar ayat kepada cerita",
        "Guru modelkan cerita bagi 3×5=15, 18÷9=2 dan 22÷3=7 baki 1 dengan pembilang. Murid mengenal pasti kumpulan, bilangan objek dan baki; guru menegaskan operasi serta unit yang mesti dikekalkan.",
        "Bengkel cerita matematik",
        "Pasangan memilih kad gambar bakul dan objek untuk membina cerita darab atau bahagi. Mereka bertukar cerita, menulis ayat matematik daripada cerita rakan dan menyemak ketepatan kuantiti serta tindakan.",
        "Reka empat cerita",
        "Murid bina cerita bagi 6×4=24; 35÷5=7; 43÷6=7 baki 1; 82÷10=8 baki dua. Guru menilai padanan operasi, kuantiti, unit, soalan dan baki; rekod 3/4 cerita tepat."
    ],
    "MT2-PDP-053": [
        "Pilih operasi melalui rajah",
        "Guru modelkan 4×8 melalui kumpulan sama banyak dan 12÷4 melalui rajah pengongsian. Murid menanda kuantiti yang diketahui, kehendak soalan dan unit jawapan. Guru membezakan pengumpulan daripada pengongsian.",
        "Masalah pengangkutan",
        "Pasangan tentukan bilangan van untuk 50 murid dengan kapasiti 10 dan 9 orang. Mereka melukis kumpulan, membandingkan lima van dengan enam van dan menerangkan mengapa van tambahan diperlukan apabila berbaki.",
        "Pentaksiran lima masalah",
        "Murid jawab 7 kotak×6 pensel, 48 gambar dalam 6 album, 63 buah dalam 9 bakul, 41 murid dengan van 8 tempat dan 29 gula-gula untuk 4 murid. Guru semak (42; 8; 7; 6 van; 7 setiap murid baki 1). Rekod 4/5."
    ],
    "MT2-PDP-054": [
        "Imbas empat operasi",
        "Guru papar contoh tambah dua atau tiga nombor, tolak satu atau dua nombor dan fakta darab serta bahagi. Murid memilih operasi berdasarkan kehendak soalan dan menunjukkan strategi pada papan mini. Guru membetulkan kesilapan sebelum permainan.",
        "Permainan papan dadu",
        "Kumpulan jawab kad 308+142, 100+54+200, 637−52, 900−150−50, 6×8, 7×?=70, 56÷8, 29÷4. Guru semak (450; 354; 585; 700; 48; 10; 7; 7 baki 1). Setiap murid merekod jawapan sendiri.",
        "Dua cabaran akhir",
        "Murid selesaikan sembilan kereta dengan lima penumpang setiap satu dan reka cerita bagi 28÷7=4. Guru semak 45 orang dan cerita munasabah; gabungkan lapan kad permainan dengan dua tugasan akhir untuk merekod 8/10."
    ],
    "MT2-PDP-055": [
        "Satu bahagian daripada keseluruhan",
        "Guru lipat jalur sama panjang kepada dua, tiga dan lima bahagian sama besar. Murid melorek satu bahagian, menyebut pecahan dan menunjukkan pengangka serta penyebut. Guru bandingkan bahagian sama besar dengan bahagian tidak sama besar.",
        "Bina model pecahan",
        "Pasangan melipat jalur kepada empat dan enam bahagian sama besar untuk mewakili 1/4 dan 1/6. Murid label pengangka dan penyebut, menerangkan maksud setiap angka dan menyemak ukuran bahagian bersama rakan.",
        "Pentaksiran lima respons",
        "Murid lorek satu daripada 2, 3 dan 5 petak sama besar, kemudian sebut pecahan. Pada kad 1/4 dan 1/6, murid nyatakan pengangka dan penyebut. Guru semak model, sebutan dan label; rekod 4/5."
    ],
    "MT2-PDP-056": [
        "Pecahan lebih daripada satu bahagian",
        "Guru papar model 3/10 dan 5/8. Murid mengira semua bahagian sama besar dan bahagian berwarna, menulis pecahan serta menyebutnya. Guru menjelaskan pengangka menunjukkan bahagian yang dipilih, bukan jumlah keseluruhan.",
        "Padankan gambar dan simbol",
        "Pasangan bermain padanan kad model dan kad pecahan menggunakan cakera serta jalur petak. Mereka banding 1/7 dan 4/7, menerangkan persamaan penyebut serta perbezaan pengangka. Guru membimbing murid membaca pecahan.",
        "Pentaksiran lima model",
        "Murid sebut pecahan bagi model satu daripada tiga, satu daripada lapan, dua daripada lima, lima daripada sembilan dan tujuh daripada sepuluh. Guru semak (1/3; 1/8; 2/5; 5/9; 7/10) serta sebutan; rekod 4/5."
    ],
    "MT2-PDP-057": [
        "Tulis simbol dan perkataan",
        "Guru modelkan satu pertiga dan dua perempat, tulis angka serta perkataan; murid namakan pengangka dan penyebut.",
        "Padankan angka dengan lorekan",
        "Pasangan pilih kad 3/5 dan dua pertujuh, tulis bentuk sepadan serta lorek pada jalur sama besar.",
        "Tulis dan lorek lima pecahan",
        "Murid tulis pecahan bagi 1 daripada 6 dan 4 daripada 9 petak, tulis dua perlapan dalam angka dan 5/7 dalam perkataan, lorek (3/10). Guru semak 1/6; 4/9; 2/8;lima pertujuh;lorekan."
    ],
    "MT2-PDP-058": [
        "Eja pecahan daripada simbol",
        "Guru bimbing murid menulis 2/3 sebagai dua pertiga dan empat perlima sebagai 4/5; semak ejaan.",
        "Bina kad pecahan dua hala",
        "Pasangan bina dua model pecahan daripada petak sama besar dan bertukar kad soalan.",
        "Tukar enam perwakilan pecahan",
        "Murid tulis 1/5 dan 7/10 dalam perkataan; tiga perlapan dan lima persembilan dalam angka; lorek 4/7 dan tulis pecahan bagi 2 daripada 6 petak. Kunci: satu perlima;tujuh persepuluh;3/8; 5/9; 4/7; 2/6."
    ],
    "MT2-PDP-059": [
        "Banding jalur sama penyebut",
        "Guru banding 2/5 dengan 4/5 dan 3/6 dengan 5/6 melalui jalur sama panjang.",
        "Uji saiz pecahan unit",
        "Pasangan lipat dua jalur kepada 3 dan 4 bahagian sama besar; banding 1/3 dengan 1/4 dan bincang sebab.",
        "Buktikan lima perbandingan",
        "Murid pilih pecahan lebih besar: 2/7 atau 5/7; 4/9 atau 3/9; 1/2 atau 1/6; 1/5 atau 1/8; 6/10 atau (7/10). Kunci: 5/7; 4/9; 1/2; 1/5; 7/10."
    ],
    "MT2-PDP-060": [
        "Tindihkan jalur pecahan",
        "Guru tindihkan jalur 1/2 dan 1/10, kemudian banding 2/3 dengan 5/6.",
        "Banding model berlainan penyebut",
        "Pasangan bina dan banding model 3/8 dengan 3/4 dan 2/6 dengan 4/6.",
        "Pilih dan jelaskan pecahan lebih besar",
        "Murid pilih nilai lebih besar: 1/8 atau 1/3; 2/4 atau 3/4; 2/5 atau 4/5; 1/2 atau 3/8; 2/3 atau (5/6). Kunci: 1/3; 3/4; 4/5; 1/2; 5/6."
    ],
    "MT2-PDP-061": [
        "Dari satu persepuluh ke perpuluhan",
        "Guru padankan 1/10 dengan 0.1; murid baca sifar perpuluhan satu dan kenal titik perpuluhan.",
        "Lorek dan tanda pada garis nombor",
        "Pasangan lorek 4/10 dan 9/10, tulis 0.4 dan 0.9 serta tandakan kedua-dua nilai pada garis nombor dari sifar hingga satu.",
        "Semak enam perwakilan persepuluh",
        "Murid tukar 3/10 dan 7/10; sebut 0.5; tulis sifar perpuluhan dua; lorek 0.6; tanda 0.8 pada garis nombor. Kunci: 0.3; 0.7;sifar perpuluhan lima;0.2; 6 petak;0.8."
    ],
    "MT2-PDP-062": [
        "Baca nilai daripada petak",
        "Guru modelkan cara memperoleh 0.7 daripada tujuh petak daripada sepuluh; murid sebut nilai.",
        "Padankan model dengan kad nilai",
        "Pasangan pilih model yang sepadan dengan 0.3 dan 0.8; tukar kepada kad pecahan persepuluh.",
        "Tukar pecahan persepuluh",
        "Murid tukar 2/10 dan 9/10 kepada perpuluhan; tulis sifar perpuluhan empat; sebut 0.6; pilih model 5/10 bagi 0.5; lorek (0.1). Kunci: 0.2; 0.9; 0.4;sifar perpuluhan enam;5 petak;1 petak."
    ],
    "MT2-PDP-063": [
        "Banding kedudukan perpuluhan",
        "Guru banding 0.5 dan 0.8 menggunakan jalur sama panjang dan garis nombor.",
        "Susun kad nilai pada garis",
        "Pasangan susun kad 0.3, 0.7, 0.1, 0.9 mengikut tertib; sebut lebih besar atau lebih kecil.",
        "Cari nilai antara dua nombor",
        "Murid banding 0.2 dengan 0.6; 0.9 dengan 0.4; 0.3 dengan 0.5; 0.8 dengan 0.7; nyatakan satu nombor di antara 0.4 dan (0.7). Kunci: kurang;lebih;kurang;lebih;0.5 atau 0.6."
    ],
    "MT2-PDP-064": [
        "Samakan bentuk nilai",
        "Murid padankan 4/10 dengan 0.4 menggunakan jalur sepuluh petak; guru banding 4/10 dengan 0.7.",
        "Banding pasangan kad campuran",
        "Pasangan lorek dua jalur untuk membanding 6/10 dengan 0.2 dan 2/10 dengan 0.2.",
        "Pilih simbol kurang, lebih atau sama",
        "Murid banding 3/10 dengan 0.8, 9/10 dengan 0.4, 5/10 dengan 0.5, 1/10 dengan (0.2). Kunci: <, >, =, <."
    ],
    "MT2-PDP-065": [
        "Lukis model masalah",
        "Guru modelkan empat daripada lapan bahagian kek dan banding 1/4 dengan 1/6 menggunakan jalur.",
        "Buktikan pecahan dengan jalur",
        "Pasangan tentukan perpuluhan bagi enam daripada sepuluh petak berwarna dan banding panjang reben 0.4 m dengan 0.7 m.",
        "Selesaikan empat situasi",
        "Murid jawab: 5 daripada 8 keping coklat dimakan; banding 1/3 dengan 1/5 daripada kek sama saiz; 9 daripada 10 petak dicat; pilih reben 0.3 m atau 0.8 m yang lebih panjang. Kunci: 5/8; 1/3; 0.9; 0.8 m."
    ],
    "MT2-PDP-066": [
        "Cari bahagian dan keseluruhan",
        "Guru bimbing murid lukis model bagi 5 daripada 8 bahagian coklat dan bahagian yang belum dimakan.",
        "Pilih perwakilan bagi cerita",
        "Kumpulan tiga orang bermain memori dengan kad 1/10 hingga 9/10 dan perpuluhan sepadan; setiap padanan perlu diterangkan.",
        "Selesaikan lima masalah bergambar",
        "Murid selesaikan: 3 daripada 7 bahagian dicat; 6 daripada 10 petak biru dalam perpuluhan; pilih 0.7 atau 0.4 yang lebih besar; padankan 8/10; bagi dua orang yang masing-masing makan 1/4 kek sama, adakah kek habis? Kunci: 3/7; 0.6; 0.7; 0.8;tidak, separuh masih ada melalui model."
    ],
    "MT2-PDP-067": [
        "Kenali ciri wang kertas",
        "Guru tunjuk replika RM20, RM50 dan RM100; murid perhatikan angka nilai, warna dan saiz.",
        "Asing dan namakan denominasi",
        "Pasangan padankan tiga replika dengan kad nilai dan terangkan satu persamaan serta perbezaan.",
        "Cam tiga nilai wang kertas",
        "Murid padankan tiga replika RM20, RM50 dan RM100 yang disusun rawak dengan kad nilai. Nyatakan satu ciri yang membezakan dua replika. Guru semak tiga padanan dan satu ciri berdasarkan replika."
    ],
    "MT2-PDP-068": [
        "Gabungkan ringgit dan sen",
        "Guru modelkan RM20 bersama 90 sen sebagai RM20.90; tegaskan 5 sen ditulis RM0.05.",
        "Bina nilai wang setara",
        "Pasangan bentuk RM36.50 dan RM80.05 dengan wang mainan; tukar satu gabungan kepada gabungan setara.",
        "Rekod empat set wang",
        "Murid kira RM20+RM10+50 sen; RM50+RM20+20 sen+5 sen; RM10+RM5+5 sen; RM50+(RM50). Kunci: RM30.50, RM70.25, RM15.05, (RM100.00). Tunjuk satu gabungan lain."
    ],
    "MT2-PDP-069": [
        "Tambah nilai wang bulat",
        "Guru modelkan RM24+RM35=RM59 menggunakan replika dan bentuk lazim.",
        "Kira jumlah belian",
        "Pasangan selesaikan RM18+RM26 dan RM37+RM42; semak jumlah melalui replika.",
        "Semak empat hasil tambah wang",
        "Murid jawab RM15+RM23, RM28+RM34, RM46+RM27, RM55+(RM45). Kunci: RM38, RM62, RM73, RM100."
    ],
    "MT2-PDP-070": [
        "Susun titik dan kumpul semula sen",
        "Guru modelkan RM16.75+RM24.50=RM41.25; murid susun titik perpuluhan dan kumpul 100 sen menjadi RM1.",
        "Kira jumlah dua kad harga",
        "Pasangan kira RM25.40+RM14.85 dan RM32.60+RM18.75; semak dengan replika wang.",
        "Tambah wang dengan ringgit dan sen",
        "Murid jawab RM10.50+RM15.25, RM28.75+RM12.40, RM35.90+RM20.15, RM45.50+(RM54.50). Kunci: RM25.75, RM41.15, RM56.05, RM100."
    ],
    "MT2-PDP-071": [
        "Tukar wang untuk menolak",
        "Guru modelkan RM75−RM28=RM47 dengan pertukaran dan bentuk lazim.",
        "Kira beza harga dan baki",
        "Pasangan kira RM60−RM24 dan RM85−RM37; semak melalui tambah.",
        "Semak empat penolakan wang",
        "Murid jawab RM40−RM15, RM65−RM29, RM90−RM48, RM100−(RM57). Kunci: RM25, RM36, RM42, RM43."
    ],
    "MT2-PDP-072": [
        "Tukar satu ringgit kepada sen",
        "Guru modelkan RM80.20−RM25.75=RM54.45 dengan pertukaran RM1 kepada 100 sen.",
        "Buktikan baki melalui operasi songsang",
        "Pasangan kira baki RM70−RM18.65 dan RM90.50−RM35.80; semak melalui tambah.",
        "Tolak wang hingga nilai sen",
        "Murid jawab RM60−RM12.35, RM75.50−RM20.85, RM100−RM36.75, RM95.20−(RM28.45). Kunci: RM47.65, RM54.65, RM63.25, RM66.75."
    ],
    "MT2-PDP-073": [
        "Darab harga barang yang sama",
        "Guru modelkan 4×RM12=RM48 melalui tambah berulang.",
        "Bina kumpulan harga seragam",
        "Pasangan kira harga 3 buku RM15 setiap satu dan 10 pen RM8 setiap satu.",
        "Semak empat hasil darab wang",
        "Murid jawab 4×RM7, 6×RM9, 5×RM12, 10×(RM9). Kunci: RM28,RM54,RM60,RM90."
    ],
    "MT2-PDP-074": [
        "Agihkan wang sama rata",
        "Guru modelkan RM48÷4=RM12 dengan replika; semak dengan darab.",
        "Semak bahagian dengan darab",
        "Pasangan agihkan RM35 kepada 5 murid dan RM80 kepada 10 murid.",
        "Semak empat hasil bahagi wang",
        "Murid jawab RM24÷3,RM40÷5,RM56÷7,RM90÷(10). Kunci: RM8,RM8,RM8,RM9."
    ],
    "MT2-PDP-075": [
        "Asingkan simpanan dan belanja",
        "Guru modelkan pelan RM100: simpan RM50, buku RM30, makanan (RM20). Murid semak jumlah.",
        "Uji pelan kewangan mudah",
        "Pasangan kira simpanan RM24.50+RM35.70 dan baki RM80 selepas membeli barang RM32.50 dan RM15.",
        "Nilai pelan dan baki wang",
        "Murid rancang penggunaan RM60 dengan simpanan sekurang-kurangnya RM20; kira RM12.50+RM23.80, RM90−RM27.50 dan RM100−RM45−(RM18). Kunci: RM36.30; RM62.50; RM37."
    ],
    "MT2-PDP-076": [
        "Pilih operasi mengikut belian",
        "Guru modelkan 5×RM8 dan RM36÷4 dengan wang mainan; semak operasi songsang.",
        "Baca brosur dan bandingkan harga",
        "Kumpulan pilih barang daripada brosur: buku RM7, pensel RM2, beg RM25; cari jumlah kurang RM10 dan beza melebihi RM12.",
        "Selesaikan lima tugasan wang",
        "Murid jawab RM18.50+RM32; RM50−RM16.80; 4×RM9; RM42÷6; gabungan wang tepat (RM23). Kunci: RM50.50; RM33.20; RM36; RM7;contoh RM20+RM2+RM1."
    ],
    "MT2-PDP-077": [
        "Baca senggatan minit",
        "Guru tunjuk cara mengira satu minit bagi setiap tanda kecil dan lima minit antara dua angka berturutan. Murid gerakkan jarum minit dari angka 12 pada jam model.",
        "Gerakkan jarum pada model",
        "Pasangan tunjuk suku jam, setengah jam dan satu pusingan penuh dengan model jam.",
        "Kenal dan kira lima kedudukan jarum",
        "Murid nyatakan tempoh bagi 7 senggatan, jarum bergerak dari 12 ke 8, suku jam, setengah jam dan satu pusingan penuh. Kunci: 7, 40, 15, 30, 60 minit."
    ],
    "MT2-PDP-078": [
        "Sebut waktu daripada jam analog",
        "Guru modelkan 8:05, 5:15 dan 2:30, termasuk sebutan suku dan setengah.",
        "Padankan jarum dengan angka",
        "Pasangan bergilir menyebut waktu model dan menulis bentuk angka; semak kedudukan kedua-dua jarum.",
        "Baca dan tulis lima waktu",
        "Murid sebut waktu pada model 7:10 dan 4:45; tulis pukul enam dua puluh, pukul sembilan suku dan pukul tiga setengah. Kunci: 7:10; 4:45; 6:20; 9:15; 3:30."
    ],
    "MT2-PDP-079": [
        "Tukar paparan jam kepada perkataan",
        "Guru padankan jam analog 11:20, 2:15 dan 6:50 dengan kad digital serta perkataan.",
        "Bina padanan tiga bentuk waktu",
        "Pasangan bermain kad padanan, bergilir menetapkan model dan menyebut waktu.",
        "Tukar enam waktu secara individu",
        "Murid tulis 8:35, 10:05 dan 3:30 dalam perkataan; tulis pukul empat suku, tujuh lima puluh dan dua dua puluh lima dalam angka. Kunci: 4:15; 7:50; 2:25 bagi tiga terakhir."
    ],
    "MT2-PDP-080": [
        "Rekod waktu dalam jadual",
        "Guru modelkan jadual hari sukan: 8:00 pagi senaman, 9:15 pagi larian, 12:00 tengah hari makan.",
        "Susun kad mengikut turutan",
        "Pasangan susun kad aktiviti hari keluarga mengikut masa dan lengkapkan jadual dua lajur.",
        "Bina jadual lima peristiwa",
        "Murid rekod lima kad: 7:30 pagi sarapan;8:45 pagi permainan;10:10 pagi rehat;12:15 tengah hari makan;3:20 petang melukis. Semak waktu, aktiviti dan urutan."
    ],
    "MT2-PDP-081": [
        "Hubungkan minit, jam dan hari",
        "Guru gerakkan jarum minit satu pusingan untuk menunjukkan 60 minit bersamaan satu jam. Pada jam 12 jam, guru tunjuk dua pusingan jarum jam untuk mewakili 24 jam, iaitu satu hari.",
        "Padan satu hari dengan dua pusingan",
        "Pasangan padankan kad 1 hari, 24 jam, 1 jam dan 60 minit serta jelaskan padanan.",
        "Uji empat hubungan masa",
        "Murid lengkapkan 1 hari=__ jam, 1 jam=__ minit, 24 jam=__ hari, 60 minit=__ jam. Kunci: 24, 60, 1, 1."
    ],
    "MT2-PDP-082": [
        "Gerakkan jarum mengikut tempoh",
        "Guru modelkan 8:00+25 minit dan 2:00+1 jam menggunakan gerakan jarum.",
        "Tentukan waktu tamat secara berpasangan",
        "Pasangan bergilir membaca kad waktu mula serta menggerakkan jarum mengikut tempoh diberikan.",
        "Selesaikan masalah waktu dan tempoh",
        "Murid jawab: mula 7:00, selepas 20 minit; mula 3:00, selepas 1 jam; 1 jam berapa minit; pukul lima suku dalam angka; 9:30 pagi dalam perkataan. Kunci: 7:20; 4:00; 60; 5:15;pukul sembilan setengah pagi."
    ],
    "MT2-PDP-083": [
        "Baca simbol dan skala panjang",
        "Guru tunjuk tanda sentimeter pada pembaris dan pita ukur. Murid ukur jarak antara dua tanda sentimeter berturutan dan padankan tanda 100 cm dengan satu meter.",
        "Pilih unit untuk objek",
        "Pasangan pilih cm atau m untuk panjang objek dan padankan kad perkataan dengan simbol.",
        "Semak simbol, unit dan senggatan",
        "Murid tulis simbol bagi 12 sentimeter dan 3 meter, nyatakan panjang antara senggatan 0 dan 1 pada pembaris, pilih unit panjang pensel dan panjang padang. Kunci: 12 cm,3 m,1 cm,cm,m."
    ],
    "MT2-PDP-084": [
        "Mula mengukur pada sifar",
        "Guru modelkan mengukur jalur 8 cm bermula pada sifar dan melukis garis 6 cm.",
        "Ukur jalur dan lukis garis",
        "Pasangan ukur dua jalur tanpa label yang guru sediakan sepanjang 5 cm dan 12 cm; semak bacaan.",
        "Semak empat ukuran dan lukisan",
        "Murid ukur jalur 7 cm dan 10 cm yang disediakan tanpa label, kemudian lukis garis 4 cm dan 9 cm. Guru semak empat panjang."
    ],
    "MT2-PDP-085": [
        "Pilih alat untuk panjang berbeza",
        "Guru ukur meja dalam cm dan tali dalam m; tunjuk cara menanda dua titik dari sifar lalu menyambungnya.",
        "Uji ukuran dalam cm dan m",
        "Pasangan ukur tali tanpa label dan lukis garis 1 m pada kertas gulung dengan pembaris meter.",
        "Ukur dan lukis empat panjang",
        "Murid ukur dua jalur tanpa label sepanjang 25 cm dan 2 m; lukis garis 15 cm pada kertas dan 1 m pada kertas gulung. Guru semak empat hasil."
    ],
    "MT2-PDP-086": [
        "Anggar melalui objek rujukan",
        "Guru ukur pensel rujukan 10 cm dan pembaris 1 m; murid anggar panjang jalur dan tali tanpa label.",
        "Ukur untuk menyemak anggaran",
        "Pasangan anggar panjang buku dan jarak dua tanda berpandukan rujukan; ukur dan bincangkan perbezaan.",
        "Banding empat anggaran dan ukuran",
        "Guru sediakan jalur 8 cm dan 16 cm serta tali 2 m dan 3 m tanpa label. Murid catat anggaran sebelum mengukur, rekod bacaan sebenar dan bandingkan. Guru semak anggaran berpandukan rujukan dan bacaan tepat."
    ],
    "MT2-PDP-087": [
        "Kenali gram dan kilogram",
        "Guru perkenal g dan kg menggunakan label bungkusan; tunjuk penimbang dengan senggatan 50 g dan 100 g.",
        "Baca beza antara senggatan",
        "Pasangan baca nilai setiap senggatan pada dua skala yang disediakan dan padankan unit dengan objek.",
        "Semak lima nilai dan unit jisim",
        "Murid tulis 120 gram dan 3 kilogram menggunakan simbol; pilih unit bagi klip kertas dan beg beras; baca nilai satu senggatan pada skala 0, 50, 100, 150 g. Kunci: 120 g,3 kg,g,kg,50 g."
    ],
    "MT2-PDP-088": [
        "Sifar dan baca penimbang",
        "Guru modelkan menimbang bungkusan dan membaca jisim 200 g; murid menyebut unit.",
        "Timbang bungkusan bergilir",
        "Pasangan timbang dua bungkusan tanpa label yang disediakan seberat 300 g dan 1 kg.",
        "Rekod empat bacaan jisim",
        "Guru sediakan bungkusan tanpa label 100 g, 500 g, 1 kg dan 2 kg. Murid timbang, catat bacaan dan unit; guru semak menggunakan jisim rujukan."
    ],
    "MT2-PDP-089": [
        "Guna objek rujukan jisim",
        "Guru tunjuk cara menimbang objek rujukan 100 g dan 1 kg; murid anggar jisim objek lain sebelum menimbang.",
        "Anggar dahulu, timbang kemudian",
        "Pasangan anggar jisim dua objek menggunakan rujukan, timbang selepas memastikan penimbang pada sifar, rekod anggaran dan bacaan sebenar.",
        "Banding anggaran dan jisim sebenar",
        "Murid anggar dan timbang empat bungkusan tanpa label (200 g, 450 g, 1 kg dan 2 kg). Catat anggaran dan bacaan, kemudian bandingkan kedua-duanya. Guru semak bacaan, unit dan perbandingan bagi empat bungkusan."
    ],
    "MT2-PDP-090": [
        "Kenal simbol mL dan L",
        "Guru tunjuk bikar bertanda 20 mL setiap senggatan dan silinder bertanda 10 mL setiap senggatan; murid kenal pasti simbol mL dan L.",
        "Banding senggatan pada dua bekas",
        "Pasangan baca nilai senggatan dan padankan unit dengan bekas dalam kehidupan harian.",
        "Semak unit dan nilai skala",
        "Murid tulis 200 mililiter dan 4 liter menggunakan simbol, pilih unit untuk ubat cecair dan baldi air, nyatakan nilai satu senggatan pada skala 0, 20, 40, 60 mL. Kunci: 200 mL,4 L,mL,L,20 mL."
    ],
    "MT2-PDP-091": [
        "Baca paras air pada aras mata",
        "Guru modelkan menuang air hingga tanda 200 mL; murid baca pada aras mata.",
        "Sukat air mengikut tanda mL",
        "Pasangan sukat 100 mL dan 300 mL menggunakan jag bertanda.",
        "Semak empat sukatan dalam mL",
        "Murid sukat 50 mL, 150 mL, 250 mL dan 400 mL menggunakan alat yang mempunyai tanda sepadan. Guru semak setiap bacaan."
    ],
    "MT2-PDP-092": [
        "Bina sukatan liter daripada unit 1 L",
        "Guru modelkan sukatan 2 L dengan dua tuangan 1 L ke dalam bekas bertanda.",
        "Tuang dan rekod sukatan liter",
        "Pasangan sukat 1 L dan 3 L dengan jag; seorang menyukat, seorang merekod.",
        "Semak empat bacaan dalam liter",
        "Murid sukat 1 L dan 2 L; kemudian baca dua bekas bertanda yang guru sediakan berisi 3 L dan 4 L tanpa memberitahu bacaan. Kunci: 1, 2, 3, 4 L."
    ],
    "MT2-PDP-093": [
        "Banding bekas dengan sukatan rujukan",
        "Guru banding bekas dengan rujukan 1 L dan 500 mL; murid beri anggaran sebelum menyukat.",
        "Anggar sebelum membaca jag",
        "Pasangan anggar dan sukat dua bekas air menggunakan jag bersenggat; catat kedua-dua nilai.",
        "Semak empat anggaran isi padu",
        "Murid anggar empat bekas, kemudian ukur dan catat unit sebenar. Guru sediakan aras berbeza dalam julat senggat alat dan semak bacaan serta alasan anggaran."
    ],
    "MT2-PDP-094": [
        "Pilih model dan unit",
        "Guru modelkan perbandingan panjang serta bacaan aras 15 mL pada bekas bersenggat.",
        "Banding ukuran dengan syarat masalah",
        "Pasangan pilih ukuran munasabah untuk kanak-kanak yang tingginya kurang daripada 90 cm dan banding dengan 1 m.",
        "Selesaikan lima masalah ukuran",
        "Murid pilih jalur lebih panjang antara 12 dan 18 cm; tanda 20 mL pada gambar; pilih 75 atau 95 cm bagi syarat kurang 90 cm; nyatakan 1 m dalam cm; lukis garis 7 cm. Kunci: 18 cm;20 mL;75 cm;100 cm;garis tepat."
    ],
    "MT2-PDP-095": [
        "Anggar nilai antara dua ukuran",
        "Guru modelkan jisim antara 22 kg dan 25 kg; murid cadangkan 23 atau 24 kg.",
        "Padankan kuantiti dengan alat",
        "Pasangan pilih bekas bagi 350 mL atau 2 L serta banding tinggi kenderaan dengan terowong.",
        "Selesaikan lima situasi ukuran",
        "Murid lukis garis 9 cm; pilih jisim antara 15 dan 18 kg; baca penimbang gambar 400 g; pilih bekas 1 L atau 100 mL untuk 1 L air; tentukan lori 3 m boleh melalui terowong 2 m. Kunci: 9 cm;16/17 kg;400 g;1 L;tidak."
    ],
    "MT2-PDP-096": [
        "Padankan unit dengan alat",
        "Guru modelkan cm dan m, g dan kg, mL dan L dengan pembaris, penimbang dan jag bersenggat.",
        "Cantum kad dan semak sukatan",
        "Pasangan cantum sembilan keping kad segi tiga mengikut ukuran dan sukatan sepadan. Ukur jalur 4 cm, timbang objek dan sukat 400 mL air.",
        "Uji enam padanan dan ukuran",
        "Murid padankan cm dengan sentimeter, kg dengan kilogram dan mL dengan mililiter. Ukur satu jalur, timbang satu objek dan sukat satu bekas cecair. Guru semak enam respons termasuk unit."
    ],
    "MT2-PDP-097": [
        "Kenali bentuk melalui objek",
        "Guru perkenal kubus, kuboid, piramid tapak segi empat sama, silinder dan kon dengan model sebenar serta huraian ciri.",
        "Padan model dengan ciri",
        "Pasangan padankan kad huraian muka, tapak dan bucu dengan lima model serta beri satu alasan.",
        "Namakan bentuk daripada petunjuk",
        "Murid namakan bentuk berdasarkan ciri: enam muka segi empat sama; enam muka segi empat tepat pada model kotak kasut; tapak segi empat sama dan empat muka segi tiga; dua tapak bulat; satu tapak bulat dan satu puncak. Kunci: kubus, kuboid, piramid tapak segi empat sama, silinder, kon."
    ],
    "MT2-PDP-098": [
        "Bezakan permukaan rata dan melengkung",
        "Guru tunjuk muka rata pada kubus, kuboid dan piramid tapak segi empat sama serta permukaan rata dan melengkung pada silinder dan kon.",
        "Periksa serta kelaskan model",
        "Pasangan kelaskan model berdasarkan permukaan rata sahaja atau gabungan rata dan melengkung; huraikan ciri tapak.",
        "Kenal bentuk melalui ciri permukaan",
        "Murid namakan bentuk bagi ciri: enam muka segi empat sama; dua muka bulat dan permukaan melengkung; satu tapak segi empat sama dan empat muka segi tiga; satu tapak bulat dan satu puncak; model kotak kasut. Kunci: kubus, silinder, piramid tapak segi empat sama, kon, kuboid."
    ],
    "MT2-PDP-099": [
        "Jejak bentuk asas pada permukaan",
        "Guru tunjuk bentuk segi empat sama pada kubus, segi empat tepat pada kuboid, segi tiga pada piramid dan bulatan pada tapak silinder.",
        "Padankan model dengan kad bentuk",
        "Pasangan tekap permukaan rata model dan padankan bentuk jejak.",
        "Kenal pasti lima bentuk asas",
        "Murid kenal bentuk pada muka kubus, muka panjang kuboid, tapak silinder, tapak kon dan muka segi tiga piramid tapak segi empat sama. Kunci: segi empat sama, segi empat tepat, bulatan, bulatan, segi tiga."
    ],
    "MT2-PDP-100": [
        "Lipat enam petak menjadi kubus",
        "Guru tunjuk bentangan enam petak: empat petak sebaris, satu di atas petak kedua dan satu di bawah petak kedua; murid lipat salinan.",
        "Uji bentangan yang bertindih",
        "Pasangan cuba melipat bentangan lain dan banding dengan enam petak sebaris.",
        "Bezakan empat bentangan kubus",
        "Murid lipat empat pola. A: empat sebaris dengan satu petak di atas dan di bawah petak kedua. B: enam sebaris. C: tiga sebaris dengan satu di atas petak pertama dan satu di bawah setiap petak kedua dan ketiga. D: blok 2×(3). Guru semak sama ada muka bertindih."
    ],
    "MT2-PDP-101": [
        "Buka bentangan piramid dan kon",
        "Guru buka piramid bertapak segi empat sama dan kon; murid kenal empat segi tiga dan satu segi empat sama, serta sektor bulatan dan satu bulatan.",
        "Label bentuk asas bentangan",
        "Pasangan gunting dan cantumkan dua bentangan yang disediakan; bandingkan dengan model sebenar.",
        "Padankan empat bentangan dengan model",
        "Guru sediakan dua bentangan piramid dan dua bentangan kon yang sah. Murid namakan bentuk bagi setiap bentangan dan sahkan melalui lipatan. Kunci: untuk kad yang guru labelkan: A dan B ialah piramid, C dan D ialah kon."
    ],
    "MT2-PDP-102": [
        "Buka dua tapak dan permukaan silinder",
        "Guru buka silinder kepada satu segi empat tepat dan dua bulatan sepadan; murid cantumkan semula.",
        "Cantum semula bentangan daripada kad",
        "Pasangan padankan lima kad bentangan sah kepada model dan semak bentuk asas.",
        "Padankan lima bentangan bentuk",
        "Murid padankan lima bentangan berlabel dengan model dan nyatakan bentuk asas silinder. Kunci: A kubus, B kuboid, C piramid tapak segi empat sama, D kon dan E silinder. Silinder mempunyai dua bulatan dan satu segi empat tepat dalam bentangannya."
    ],
    "MT2-PDP-103": [
        "Kira sisi dan bucu",
        "Guru kenalkan segi tiga, segi empat sama, segi empat tepat dan bulatan melalui kad serta bilangan sisi lurus dan bucu.",
        "Asing kad mengikut ciri",
        "Pasangan asingkan kad bentuk yang diputar; murid terangkan ciri yang kekal.",
        "Namakan bentuk daripada lima kad",
        "Murid namakan bentuk berdasarkan lima huraian: tiga sisi lurus; tiada sisi lurus atau bucu; empat sisi sama panjang dan empat sudut siku-siku; empat sudut siku-siku dengan dua pasang sisi bertentangan sama panjang tetapi bukan semua sama panjang; tiga bucu. Kunci: segi tiga, bulatan, segi empat sama, segi empat tepat, segi tiga."
    ],
    "MT2-PDP-104": [
        "Pilih pembaris atau acuan",
        "Guru modelkan segi empat sama dan segi empat tepat menggunakan pembaris serta bulatan menggunakan acuan.",
        "Lukis bentuk mengikut ciri",
        "Pasangan lukis segi tiga dan segi empat sama pada kertas petak; rakan semak ciri.",
        "Semak empat lukisan bentuk",
        "Murid lukis segi tiga, segi empat sama, segi empat tepat bukan segi empat sama dan bulatan. Guru semak bentuk tertutup, sisi dan bucu yang sesuai."
    ],
    "MT2-PDP-105": [
        "Teka bentuk daripada ciri",
        "Guru modelkan teka dan uji: enam permukaan rata sama besar ialah kubus; satu sisi melengkung ialah bulatan.",
        "Uji petunjuk dengan model",
        "Pasangan padankan model dan bentuk asas, termasuk dua bulatan dan satu segi empat tepat untuk silinder.",
        "Jawab lima teka bentuk",
        "Murid namakan bentuk bagi lima petunjuk: enam muka segi empat sama, dua tapak bulat dan permukaan melengkung, tiga sisi lurus, bentuk bulat tanpa bucu, serta bentangan dua bulatan dan satu segi empat tepat. Kunci: kubus, silinder, segi tiga, bulatan, silinder."
    ],
    "MT2-PDP-106": [
        "Kenal model dan ciri permukaan",
        "Guru tunjuk tabung silinder atau kuboid dan minta murid mengenal bentuk serta ciri permukaan.",
        "Lipat dan lekatkan bentangan",
        "Pasangan gunting, lipat dan cantumkan kad bentangan yang guru sediakan; hias tabung dengan pelekat.",
        "Bentang model serta dua ciri",
        "Murid pamer tabung dan namakan bentuk, kemudian nyatakan dua cirinya. Kunci: mengikut model: silinder mempunyai dua permukaan rata berbentuk bulatan dan satu permukaan melengkung; kuboid mempunyai enam permukaan rata dan lapan bucu."
    ],
    "MT2-PDP-107": [
        "Tanda satu gundal bagi satu respons",
        "Guru modelkan merekod satu tanda gundal bagi setiap respons, mengumpulkan lima tanda.",
        "Kumpul dan semak data pasangan",
        "Pasangan rekod pilihan daripada 10 kad warna yang guru sediakan; banding jumlah kad dengan jumlah gundal.",
        "Kira empat kekerapan",
        "Murid rekod urutan kad merah, biru, hijau, merah, kuning, biru, merah, hijau, kuning, merah, biru, merah. Kunci: merah 5, biru 3, hijau 2, kuning 2; jumlah 12."
    ],
    "MT2-PDP-108": [
        "Baca carta mencancang dan mengufuk",
        "Guru tunjuk tajuk, paksi dan skala carta palang mencancang dan mengufuk; murid banding cara membaca kedua-duanya.",
        "Padankan kategori dan nilai palang",
        "Pasangan baca carta mencancang buah pilihan: epal 4,pisang 6,oren 3; kemudian baca carta mengufuk yang mewakili data sama.",
        "Tafsir empat soalan dua orientasi",
        "Guru sediakan carta mencancang buku 7,pen 5 dan carta mengufuk pemadam 3,pembaris 4; kedua-duanya berskala satu dan berlabel. Murid nyatakan bilangan buku,beza buku dengan pen,bilangan pemadam dan jumlah pembaris dengan pemadam. Kunci: 7, 2, 3, 7."
    ],
    "MT2-PDP-109": [
        "Baca tinggi palang mengikut skala",
        "Guru tunjuk cara membaca tinggi palang bagi roti (6), biskut (3), nasi lemak (8) dan mi (5).",
        "Banding kekerapan mengikut kategori",
        "Pasangan bina jadual gundal bagi data permainan: wau 4, congkak 7, gasing 5; tafsir kategori.",
        "Tafsir lima soalan carta palang",
        "Murid baca carta rekaan buku A=4,B=7,C=2,D=(6). Jawab nilai B, nilai D, paling banyak, paling sedikit, kategori kedua tertinggi. Kunci: 7; 6; B;C;D."
    ],
    "MT2-PDP-110": [
        "Baca nilai dan kesamaan palang",
        "Guru modelkan bacaan nilai dan kategori sama banyak: Ali (5), Siti (7), Mei (5) dan Ravi (3).",
        "Buktikan perbandingan kategori",
        "Pasangan baca jadual gundal saiz kasut dengan data 28=3, 29=5, 30=7, 31=4.",
        "Jawab lima soalan data carta",
        "Murid jawab carta cita-cita doktor 8, polis 6, jururawat 4, tukang masak 6: nilai polis; paling diminati; paling kurang; dua kategori sama banyak; bilangan tukang masak. Kunci: 6;doktor;jururawat;polis dan tukang masak;6."
    ],
    "MT2-PDP-111": [
        "Pilih satu kategori bagi setiap murid",
        "Murid pilih satu kategori: bas, kereta, basikal atau berjalan kaki; guru modelkan gundal.",
        "Gundal dan semak senarai respons",
        "Kumpulan tampal satu kad nama setiap murid dan bina jadual bilangan mengikut kategori.",
        "Tafsir empat soalan tinjauan",
        "Murid jawab empat soalan daripada data sebenar: bilangan pengguna bas, kategori paling banyak, kategori paling sedikit dan jumlah responden. Guru semak dengan kad nama; terima kategori seri jika ada."
    ]
}

Y2_REFLECTION_TARGETS = {
    "MT2-PDP-001": "membaca dan menyebut nombor (4/5)",
    "MT2-PDP-002": "membaca, menyebut dan memadan nombor (4/5)",
    "MT2-PDP-003": "menulis angka dan perkataan (4/5)",
    "MT2-PDP-004": "membina atau mengenal kuantiti (4/5)",
    "MT2-PDP-005": "memadan kuantiti dengan angka (4/5)",
    "MT2-PDP-006": "menentukan nilai tempat dan nilai digit (3/4)",
    "MT2-PDP-007": "menentukan nilai tempat dan digit termasuk sifar (3/4)",
    "MT2-PDP-008": "mencerakin nombor dalam dua bentuk (3/4)",
    "MT2-PDP-009": "membandingkan nilai nombor (4/5)",
    "MT2-PDP-010": "menyusun nombor mengikut tertib (3/4)",
    "MT2-PDP-011": "membilang dan melengkapkan rangkaian (4/5)",
    "MT2-PDP-012": "memberi anggaran munasabah (3/4)",
    "MT2-PDP-013": "membundarkan nombor (4/5)",
    "MT2-PDP-014": "membundarkan nombor (4/5)",
    "MT2-PDP-015": "mengenal arah dan sela pola (4/5)",
    "MT2-PDP-016": "melengkap dan membina pola (4/5)",
    "MT2-PDP-017": "menyelesaikan masalah nombor (3/4)",
    "MT2-PDP-018": "menguasai tugasan nombor gabungan (4/5)",
    "MT2-PDP-019": "menambah dua nombor (4/5) dan memadan empat simbol",
    "MT2-PDP-022": "menolak tanpa kumpul semula (3/4)",
    "MT2-PDP-023": "menolak dengan pengumpulan semula sa (3/4)",
    "MT2-PDP-024": "menolak termasuk satu anu (3/4)",
    "MT2-PDP-025": "menolak termasuk satu anu (3/4)",
    "MT2-PDP-026": "menolak berturut-turut (4/5)",
    "MT2-PDP-027": "menolak berturut-turut dalam dua langkah (4/5)",
    "MT2-PDP-028": "mereka cerita bagi ayat matematik (3/4)",
    "MT2-PDP-029": "menyelesaikan masalah tambah dan tolak (3/4)",
    "MT2-PDP-030": "menyelesaikan masalah perbandingan (4/5)",
    "MT2-PDP-031": "menulis ayat darab (3/4)",
    "MT2-PDP-032": "membina pasangan fakta darab (3/4)",
    "MT2-PDP-033": "menguasai sifir 2 hingga 5 (3/4)",
    "MT2-PDP-034": "menguasai sifir 6 dan 7 (3/4)",
    "MT2-PDP-035": "menguasai sifir 8 dan 9 (3/4)",
    "MT2-PDP-036": "menguasai fakta darab (6/8)",
    "MT2-PDP-037": "menguasai sifir 1, 0 dan 10 (5/6)",
    "MT2-PDP-038": "menguasai fakta darab (5/6) dan hasil sama",
    "MT2-PDP-039": "membahagi melalui pengumpulan (3/4)",
    "MT2-PDP-040": "membahagi melalui pengongsian (3/4)",
    "MT2-PDP-041": "membahagi melalui tolak berulang (3/4)",
    "MT2-PDP-042": "membahagi dan menyemak dengan darab (3/4)",
    "MT2-PDP-043": "menguasai sifir bahagi 2 hingga 5 (3/4)",
    "MT2-PDP-044": "menguasai sifir bahagi 6–9 (3/4)",
    "MT2-PDP-045": "melengkapkan ayat bahagi (3/4)",
    "MT2-PDP-046": "menguasai bahagi 1, 10 dan 0 (5/6)",
    "MT2-PDP-047": "menguasai fakta bahagi (5/6)",
    "MT2-PDP-048": "menentukan hasil bahagi dan baki (3/4)",
    "MT2-PDP-049": "membahagi dengan baki tepat (3/4)",
    "MT2-PDP-050": "membahagi berbaki (3/4)",
    "MT2-PDP-051": "menyelesaikan bahagi berbaki (3/4)",
    "MT2-PDP-052": "mereka cerita darab dan bahagi (3/4)",
    "MT2-PDP-053": "menyelesaikan masalah darab bahagi (4/5)",
    "MT2-PDP-054": "menguasai empat operasi (8/10)",
    "MT2-PDP-055": "mengenal pecahan unit (4/5)",
    "MT2-PDP-056": "menyebut pecahan wajar (4/5)",
    "MT2-PDP-057": "menulis dan melorek pecahan (4/5)",
    "MT2-PDP-058": "menukar bentuk pecahan (5/6)",
    "MT2-PDP-059": "membanding pecahan dengan model (4/5)",
    "MT2-PDP-060": "membanding lima pasangan pecahan (4/5)",
    "MT2-PDP-061": "mewakili nilai persepuluh (5/6)",
    "MT2-PDP-062": "memadankan pecahan dan perpuluhan (5/6)",
    "MT2-PDP-063": "membanding perpuluhan (4/5)",
    "MT2-PDP-064": "membanding pecahan dan perpuluhan (3/4)",
    "MT2-PDP-065": "menyelesaikan masalah pecahan dan perpuluhan (3/4)",
    "MT2-PDP-066": "menyelesaikan masalah dengan model (4/5)",
    "MT2-PDP-067": "mengenal ketiga-tiga nilai wang",
    "MT2-PDP-068": "menulis nilai gabungan wang (3/4)",
    "MT2-PDP-069": "menambah nilai wang bulat (3/4)",
    "MT2-PDP-070": "menambah wang melibatkan sen (3/4)",
    "MT2-PDP-071": "menolak nilai wang bulat (3/4)",
    "MT2-PDP-072": "menolak wang melibatkan sen (3/4)",
    "MT2-PDP-073": "mendarab nilai wang (3/4)",
    "MT2-PDP-074": "membahagi wang sama rata (3/4)",
    "MT2-PDP-075": "merancang belanja dan mengira baki (3/4)",
    "MT2-PDP-076": "menyelesaikan masalah wang (4/5)",
    "MT2-PDP-077": "membaca senggatan minit (4/5)",
    "MT2-PDP-078": "menyebut dan menulis waktu (4/5)",
    "MT2-PDP-079": "menukar antara angka dan perkataan waktu (5/6)",
    "MT2-PDP-080": "merekod waktu dan aktiviti (4/5)",
    "MT2-PDP-081": "memadankan hubungan unit masa (3/4)",
    "MT2-PDP-082": "menyelesaikan masalah waktu (4/5)",
    "MT2-PDP-083": "mengenal unit panjang dan senggatan (4/5)",
    "MT2-PDP-084": "mengukur dan melukis garis (3/4)",
    "MT2-PDP-085": "mengukur dan merekod panjang (3/4)",
    "MT2-PDP-086": "menganggar dan menyemak panjang (3/4)",
    "MT2-PDP-087": "mengenal unit dan skala jisim (4/5)",
    "MT2-PDP-088": "menimbang dengan unit tepat (3/4)",
    "MT2-PDP-089": "menganggar dan membanding jisim (3/4)",
    "MT2-PDP-090": "mengenal unit dan skala isi padu (4/5)",
    "MT2-PDP-091": "menyukat isi padu dalam mL (3/4)",
    "MT2-PDP-092": "menyukat isi padu dalam liter (3/4)",
    "MT2-PDP-093": "menganggar dan menyukat isi padu (3/4)",
    "MT2-PDP-094": "menyelesaikan masalah ukuran (4/5)",
    "MT2-PDP-095": "menyelesaikan masalah panjang, jisim dan isi padu (4/5)",
    "MT2-PDP-096": "memadankan unit dan mengukur (5/6)",
    "MT2-PDP-097": "mengenal bentuk tiga dimensi (4/5)",
    "MT2-PDP-098": "mengecam bentuk melalui permukaan (4/5)",
    "MT2-PDP-099": "memadankan permukaan dan bentuk asas (4/5)",
    "MT2-PDP-100": "mengecam bentangan kubus (3/4)",
    "MT2-PDP-101": "memadankan bentangan dengan model (3/4)",
    "MT2-PDP-102": "mengenal bentangan tiga dimensi (4/5)",
    "MT2-PDP-103": "menamakan bentuk dua dimensi (4/5)",
    "MT2-PDP-104": "melukis bentuk dua dimensi (3/4)",
    "MT2-PDP-105": "menyelesaikan teka bentuk (4/5)",
    "MT2-PDP-106": "membina model dan menyebut dua ciri",
    "MT2-PDP-107": "merekod kekerapan data (3/4)",
    "MT2-PDP-108": "membaca dua orientasi carta (3/4)",
    "MT2-PDP-109": "mentafsir nilai carta palang (4/5)",
    "MT2-PDP-110": "mentafsir perbandingan data (4/5)",
    "MT2-PDP-111": "mengumpul dan mentafsir data (3/4)"
}

def reflection_for(state, edit, rows):
    """Teacher input wins, including explicit manual mode; no invented counts."""
    if str(state.get("rph_teacher_reflection") or "").strip() or str(state.get("rph_reflection_mode") or "").casefold()=="manual":
        return {}
    if "REFLEKSI" not in rows:
        return {}
    target=Y2_REFLECTION_TARGETS.get(edit["lesson_id"])
    if target:
        action=Y2_NUMBER_SUPPORT[edit["lesson_id"]]["pemulihan"].rstrip(".")
        return {"REFLEKSI":"____ orang murid dapat "+target+".\n____ orang murid belum menguasai; "+action+"."}
    criterion=" ".join(edit["criteria"].split()).rstrip(".")
    support=Y2_NUMBER_SUPPORT.get(edit["lesson_id"])
    followup=(support["pemulihan"].rstrip(".") if support else "Bimbing semula item kriteria yang belum tepat")
    return {"REFLEKSI":"____ murid mencapai kriteria: "+criterion+".\n____ murid belum menguasai. Susulan: "+followup+"."}

def parse_standard_codes(value):
    return {c.strip() for c in str(value or "").split(";") if c.strip()}

def rehearse_source_mapping(path, runtime, records, target_year):
    """Apply checked mappings in memory without altering the source database."""
    import copy
    original_reader=runtime._sm2542_rows
    scope=(f"Tahun {target_year}","Matematik")
    def db_digest():
        h=hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda:f.read(1024*1024),b""):
                h.update(block)
        return h.hexdigest()
    original_db_hash=db_digest()
    before=copy.deepcopy(original_reader(*scope))
    units_before=copy.deepcopy(runtime._sm2542_unique_units(before))
    ids={r["lesson_id"] for r in records}
    expected={2:{"MT2-PDP-003","MT2-PDP-012","MT2-PDP-088","MT2-PDP-089","MT2-PDP-096"},3:{"MT3-PDP-001","MT3-PDP-002","MT3-PDP-009","MT3-PDP-025","MT3-PDP-043"}}[target_year]
    assert ids==expected and len(records)==len(expected)
    changes={r["lesson_id"]:r for r in records}
    def selected(rows,key):
        found=[r for r in rows if r.get("pdp_sequence_code")==key]
        assert len(found)==1, ("SOURCE_ROW_COUNT",key,len(found))
        return found[0]
    def check(row,record,corrected=False):
        assert row.get("sk_code")==record.get("proposed_sk" if corrected else "original_sk",record.get("sk"))
        assert row.get("pdp_title")==record["proposed_title" if corrected else "original_title"]
        assert row.get("sp_code")==record["proposed_sp" if corrected else "original_sp"]
        assert str(row.get("textbook_ref") or "").replace("–","-")==record["original_tb"]
    for record in records:
        check(selected(before,record["lesson_id"]),record)
    # Actual pinned runtime generates these IDs from its catalogue. Raw DB
    # rows did not match the proposed identities, so do not write SQL or
    # imply that a persistent correction has been made.
    def reader(year,subject,*args,**kwargs):
        original=original_reader(year,subject,*args,**kwargs)
        if (year,subject)!=(f"Tahun {target_year}","Matematik"):
            return original
        assert original==before, "NATIVE_CATALOGUE_DRIFT"
        result=[]
        for row in original:
            record=changes.get(row.get("pdp_sequence_code"))
            if record is None:
                result.append(row.copy())
                continue
            check(row,record)
            revised={**row,"pdp_title":record["proposed_title"],"sp_code":record["proposed_sp"],
                "sp_text":record.get("proposed_sp_description") or "; ".join(record["proposed_sp_descriptions"])}
            if "proposed_sk" in record:
                revised["sk_code"]=record["proposed_sk"]
                revised["sk_text"]=record["proposed_sk_label"].split(" ",1)[1]
            check(revised,record,True)
            assert {k for k in set(row)|set(revised) if row.get(k)!=revised.get(k)}<={"pdp_title","sp_code","sp_text","sk_code","sk_text"}
            result.append(revised)
        return result
    after=reader(*scope)
    units_after=runtime._sm2542_unique_units(after)
    assert units_after==units_before and len(after)==len(before)
    assert [r.get("pdp_sequence_code") for r in before]==[r.get("pdp_sequence_code") for r in after]
    assert [r for r in before if r.get("pdp_sequence_code") not in ids]==[r for r in after if r.get("pdp_sequence_code") not in ids]
    for record in records:
        check(selected(after,record["lesson_id"]),record,True)
    assert original_reader(f"Tahun {target_year}","Matematik")==before
    assert db_digest()==original_db_hash, "SOURCE_DB_CHANGED"
    print("SOURCE_MAPPING_QA_READER_OVERLAY_VERIFIED",target_year,json.dumps(sorted(ids)),flush=True)
    runtime._math_sk_y2_rph_rows=reader
    return sorted(ids)


def prepare_private_candidate(runtime, year, root, *, private_qa=False):
    """Explicit private QA only. Never call from production startup."""
    if private_qa is not True or year not in (2,3):
        raise ValueError("Private candidate not enabled")
    root=Path(root)
    # Local QA process only. Exact source identity and generic original
    # objective required; this does not install anything in production.
    revisions={}
    applied=set()
    batches=((1,12,"20261130"),(2,11,"20261130"),(3,11,"20261130"),(4,20,"20261201")) if year==2 else ((1,8,"20261201"),(2,22,"20261201"))
    for batch,count,stamp in batches:
        proposal_path=root/f"audits/math_legacy_y{year}_ordinary_batch{batch:02d}_{stamp}.json"
        proposal=json.loads(proposal_path.read_text(encoding="utf-8"))
        assert proposal["source_commit"]==PIN and proposal["status"]=="QA_HOLD"
        assert len(proposal["records"])==count
        for record in proposal["records"]:
            assert record["ready"] is False and record["lesson_id"] not in revisions
            revisions[record["lesson_id"]]=record
    assert len(revisions)==(54 if year==2 else 30)
    followup_path=root/"audits/math_legacy_y23_pdf_subclause_content_followup_20261201.json"
    followup=json.loads(followup_path.read_text(encoding="utf-8"))
    assert followup["source_commit"]==PIN and followup["status"]=="QA_HOLD" and len(followup["records"])==4
    exact_original={
        "MT2-PDP-002":"Pada akhir pembelajaran, murid dapat menunjukkan penguasaan berkaitan Kenali Nombor berdasarkan Standard Pembelajaran yang dipilih.",
        "MT3-PDP-009":"Pada akhir PdP, murid dapat membilang nombor hingga 10 000, menyusun sekurang-kurangnya lima nombor mengikut tertib menaik atau menurun, dan melengkapkan urutan nombor yang diberi dengan betul.",
        "MT3-PDP-041":"Pada akhir pembelajaran, murid dapat menunjukkan penguasaan berkaitan Tambah Pecahan berdasarkan Standard Pembelajaran yang dipilih.",
        "MT3-PDP-043":"Pada akhir pembelajaran, murid dapat menunjukkan penguasaan berkaitan Tolak Pecahan berdasarkan Standard Pembelajaran yang dipilih.",
    }
    assert {r["lesson_id"] for r in followup["records"]}==set(exact_original)
    for record in followup["records"]:
        assert record["ready"] is False
        if record["lesson_id"].startswith(f"MT{year}-PDP-"):
            assert record["lesson_id"] not in revisions
            revisions[record["lesson_id"]]=record
    assert len(revisions)==(55 if year==2 else 33)
    mass_records=[]
    if year==2:
        mass_path=root/"audits/math_legacy_y2_jisim_source_mapping_20261201.json"
        mass=json.loads(mass_path.read_text(encoding="utf-8"))
        assert mass["source_commit"]==PIN and mass["status"]=="QA_HOLD" and mass["ready"] is False
        mass_records=mass["records"]
        assert len(mass_records)==2 and all(m["ready"] is False for m in mass_records)
        first,second=mass_records
        assert first["lesson_id"]=="MT2-PDP-088" and second["lesson_id"]=="MT2-PDP-089"
        assert revisions[first["lesson_id"]]["sp"]==first["original_sp"]
        revisions[first["lesson_id"]]={**revisions[first["lesson_id"]],"sp":first["proposed_sp"],"mapping_rehearsal":True}
        assert second["lesson_id"] not in revisions
        revisions[second["lesson_id"]]={"lesson_id":second["lesson_id"],"title":second["proposed_title"],"sk":second["sk"],"sp":second["proposed_sp"],"objective":second["proposed_objective"],"criteria":second["criteria"],"activities":second["activities"],"induction":"Guru bandingkan dua bungkusan berlainan saiz; murid ramal jisim dengan objek rujukan.","closure":"Murid nyatakan sebab anggaran boleh berbeza daripada timbangan sebenar.","materials":"Penimbang, bungkusan tanpa label, objek rujukan, jadual rekod","ready":False,"mapping_rehearsal":True}
        assert len(revisions)==56
    else:
        original=revisions["MT3-PDP-025"]
        blocker=original["academic_blocker"]
        assert original["title"]=="Projek Ria" and original["sk"]=="2.2" and original["sp"]=="2.2.1"
        assert blocker["catalogue_sp"]=="2.2.1" and blocker["textbook_sp"]=="2.2.2" and blocker["textbook_page"]==50
        mass_records=[{"lesson_id":"MT3-PDP-025","sk":"2.2","original_title":"Projek Ria","original_sp":"2.2.1","original_tb":"50","proposed_title":"Projek Ria","proposed_sp":"2.2.2","proposed_sp_description":"Menolak dua nombor daripada satu nombor dalam lingkungan 10 000.","ready":False}]
        revisions["MT3-PDP-025"]={**original,"sp":"2.2.2","objective":blocker["proposed_objective"],"criteria":blocker["proposed_criteria"],"activities":blocker["proposed_activities"],"induction":"Guru tunjuk kad ayat tolak tiga nombor dan minta murid anggar baki.","closure":"Murid semak satu hasil dengan tambah semula kedua-dua nombor yang ditolak.","materials":"Kad ayat matematik, pen papan putih, kalkulator untuk semakan","mapping_rehearsal":True}
        # Printed textbook p14 and DSKP p36: comparison, not matching.
        original=revisions["MT3-PDP-009"]
        blocker=original["academic_blocker"]
        assert original["title"]=="Projek Ria" and original["sk"]=="1.1;1.4"
        assert original["sp"]==blocker["original_sp"]=="1.1.1(i);1.1.1(ii);1.1.1(iii);1.4.1"
        assert blocker["textbook_sp"]=="1.1.1(i);1.1.1(ii);1.1.2(iii);1.4.1"
        mass_records.append({"lesson_id":"MT3-PDP-009","sk":original["sk"],"original_title":original["title"],"original_sp":original["sp"],"original_tb":"14","proposed_title":original["title"],"proposed_sp":blocker["textbook_sp"],"proposed_sp_description":"1.1.1(i) Membaca nombor dalam perkataan; 1.1.1(ii) Menyebut nombor dalam angka; 1.1.2(iii) Membandingkan nilai dua nombor; 1.4.1 Menyatakan nilai tempat dan nilai digit.","ready":False})
        revisions["MT3-PDP-009"]={**original,"sp":blocker["textbook_sp"],"objective":blocker["proposed_objective"],"criteria":blocker["proposed_criteria"],"activities":blocker["proposed_activities"],"induction":"Guru papar dua kad nombor 4 052 dan 4 025; murid sebut dan bandingkan.","closure":"Murid bentang kad nombor serta terangkan nilai digit dan perbandingan.","materials":"Kad angka, carta nilai tempat, kertas warna, gam","mapping_rehearsal":True}
        # Printed p93–94 explicitly selects i, ii, iii and v. Page 95
        # retains the parent SP 3.1.6 in the following PdP, including iv.
        original=revisions["MT3-PDP-043"]
        blocker=original["academic_blocker"]
        assert original["title"]=="Tolak Pecahan" and original["sk"]=="3.1"
        assert original["sp"]==blocker["original_sp"]=="3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(iv)"
        assert blocker["textbook_sp_on_pages"]=="3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(v)"
        mass_records.append({"lesson_id":"MT3-PDP-043","sk":original["sk"],"original_title":original["title"],"original_sp":original["sp"],"original_tb":"93-94","proposed_title":original["title"],"proposed_sp":blocker["textbook_sp_on_pages"],"proposed_sp_description":"Menolak dua pecahan wajar: 3.1.6(i) penyebut sama; 3.1.6(ii) penyebut 2 dengan 4, 6, 8 dan 10; 3.1.6(iii) penyebut 3 dengan 6 dan 9; 3.1.6(v) penyebut 4 dengan 8.","ready":False})
        revisions["MT3-PDP-043"]={**original,"sp":blocker["textbook_sp_on_pages"],"objective":"Pada akhir PdP, murid dapat menolak dua pecahan wajar dengan penyebut sama atau berkaitan (2 dengan 4, 6, 8 atau 10; 3 dengan 6 atau 9; 4 dengan 8).","criteria":"Jawab sekurang-kurangnya tiga daripada empat soalan meliputi empat kumpulan penyebut, dalam bentuk termudah.","activities":["Guru modelkan 7/9−4/9=1/3 dan 7/8−1/2=3/8 melalui jalur pecahan.","Pasangan selesaikan 5/6−1/3 dan 3/4−1/8; murid jelaskan penyebut sepunya.","Murid jawab 7/10−3/10, 5/8−1/2, 7/9−1/3 dan 5/8−1/4. Kunci: 2/5, 1/8, 4/9, 3/8."],"mapping_rehearsal":True}
        assert len(revisions)==33
    if year==2:
        followup5=json.loads((root/"audits/math_legacy_y2_content_followup_batch05_20261201.json").read_text(encoding="utf-8"))
        assert followup5["source_commit"]==PIN and followup5["status"]=="QA_HOLD" and followup5["ready"] is False
        expected5={f"MT2-PDP-{n:03d}" for n in (1,4,5,8,9,10,11,13,14,15,16,17,18)}
        assert {r["lesson_id"] for r in followup5["records"]}==expected5 and len(followup5["records"])==13
        assert set(revisions).isdisjoint(expected5)
        for record in followup5["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==69
        followup6=json.loads((root/"audits/math_legacy_y2_content_followup_batch06_20261201.json").read_text(encoding="utf-8"))
        assert followup6["source_commit"]==PIN and followup6["status"]=="QA_HOLD" and followup6["ready"] is False
        expected6={f"MT2-PDP-{n:03d}" for n in (19,26,27,28,29,30,37,38,46,47,52,53,54)}
        assert {r["lesson_id"] for r in followup6["records"]}==expected6 and len(followup6["records"])==13
        assert set(revisions).isdisjoint(expected6)
        for record in followup6["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==82
        followup7=json.loads((root/"audits/math_legacy_y2_content_followup_batch07_20261201.json").read_text(encoding="utf-8"))
        assert followup7["source_commit"]==PIN and followup7["status"]=="QA_HOLD" and followup7["ready"] is False
        expected7={f"MT2-PDP-{n:03d}" for n in (55,56,57,58,59,60,61,62,63,65,66)}
        assert {r["lesson_id"] for r in followup7["records"]}==expected7 and len(followup7["records"])==11
        assert set(revisions).isdisjoint(expected7)
        for record in followup7["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==93
        followup8=json.loads((root/"audits/math_legacy_y2_content_followup_batch08_20261201.json").read_text(encoding="utf-8"))
        assert followup8["source_commit"]==PIN and followup8["status"]=="QA_HOLD" and followup8["ready"] is False
        expected8={f"MT2-PDP-{n:03d}" for n in (75,76,78,79,80,82,93,94,95,96,105,109,110,111)}
        assert {r["lesson_id"] for r in followup8["records"]}==expected8 and len(followup8["records"])==14
        assert set(revisions).isdisjoint(expected8)
        for record in followup8["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        # Textbook Jilid 2 printed p76 (PDF index80) and DSKP pp54–55:
        # 6.3.2 is measurement, 6.3.3 is estimation. Only this QA reader
        # rehearses the correction; the original source remains unchanged.
        original=revisions["MT2-PDP-096"]
        blocker=original["academic_blocker"]
        assert blocker["status"]=="SOURCE_MAPPING_REVIEW_REQUIRED"
        assert original["sp"]==blocker["catalogue_sp"]=="6.1.1;6.1.2;6.2.1;6.2.2;6.3.1;6.3.3"
        assert blocker["textbook_sp"]=="6.1.1;6.1.2;6.2.1;6.2.2;6.3.1;6.3.2"
        mapping096={"lesson_id":"MT2-PDP-096","sk":"6.1;6.2;6.3","original_title":"Santai Minda","original_sp":original["sp"],"original_tb":"76","proposed_title":"Santai Minda","proposed_sp":blocker["textbook_sp"],"proposed_sp_description":"6.1.1 Mengenal unit panjang; 6.1.2 Mengukur panjang; 6.2.1 Mengenal unit jisim; 6.2.2 Menimbang objek; 6.3.1 Mengenal unit isi padu cecair; 6.3.2 Menyukat isi padu cecair.","ready":False}
        mass_records.append(mapping096)
        revisions["MT2-PDP-096"]={**original,"sp":mapping096["proposed_sp"],"objective":"Pada akhir PdP, murid dapat mengenal unit panjang, jisim dan isi padu cecair serta mengukur, menimbang dan menyukat menggunakan alat yang sesuai.","criteria":"Betul 5 daripada 6 tugasan padanan unit dan pengukuran; catat nilai berserta unit.","activities":["Guru modelkan cm dan m, g dan kg, mL dan L dengan pembaris, penimbang dan jag bersenggat.","Pasangan cantum sembilan keping kad segi tiga mengikut ukuran dan sukatan sepadan; ukur jalur 4 cm, timbang objek dan sukat 400 mL air.","Murid padankan cm dengan sentimeter, kg dengan kilogram dan mL dengan mililiter; ukur satu jalur, timbang satu objek dan sukat satu bekas cecair dengan alat bersenggat. Guru semak enam respons termasuk bacaan dan unit."],"closure":"Murid nyatakan alat bagi setiap kuantiti dan cara membaca senggatan.","materials":"Kad cantum, gunting, gam, kertas A4, pembaris, penimbang, jag bersenggat, air","mapping_rehearsal":True}
        assert len(revisions)==107
    else:
        followup3=json.loads((root/"audits/math_legacy_y3_content_followup_batch03_20261201.json").read_text(encoding="utf-8"))
        assert followup3["source_commit"]==PIN and followup3["status"]=="QA_HOLD" and followup3["ready"] is False
        expected3={f"MT3-PDP-{n:03d}" for n in (3,4,5,6,7,10,11,12,13,14,15)}
        assert {r["lesson_id"] for r in followup3["records"]}==expected3 and len(followup3["records"])==11
        assert set(revisions).isdisjoint(expected3)
        for record in followup3["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==44
        followup4=json.loads((root/"audits/math_legacy_y3_content_followup_batch04_20261201.json").read_text(encoding="utf-8"))
        assert followup4["source_commit"]==PIN and followup4["status"]=="QA_HOLD" and followup4["ready"] is False
        expected4={f"MT3-PDP-{n:03d}" for n in (16,24,26,27,28,29,30,31,32,33,34,35,36)}
        assert {r["lesson_id"] for r in followup4["records"]}==expected4 and len(followup4["records"])==13
        assert set(revisions).isdisjoint(expected4)
        for record in followup4["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==57
        followup5=json.loads((root/"audits/math_legacy_y3_content_followup_batch05_20261201.json").read_text(encoding="utf-8"))
        assert followup5["source_commit"]==PIN and followup5["status"]=="QA_HOLD" and followup5["ready"] is False
        expected5={f"MT3-PDP-{n:03d}" for n in (71,72,73,74,75,94,102,106)}
        assert {r["lesson_id"] for r in followup5["records"]}==expected5 and len(followup5["records"])==8
        assert set(revisions).isdisjoint(expected5)
        for record in followup5["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==65
        followup6=json.loads((root/"audits/math_legacy_y3_content_followup_batch06_20261201.json").read_text(encoding="utf-8"))
        assert followup6["source_commit"]==PIN and followup6["status"]=="QA_HOLD" and followup6["ready"] is False
        expected6={f"MT3-PDP-{n:03d}" for n in (8,40,44,45,46,47,48,49,50,51,52,53,54)}
        assert {r["lesson_id"] for r in followup6["records"]}==expected6 and len(followup6["records"])==13
        assert set(revisions).isdisjoint(expected6)
        for record in followup6["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==78
        followup7=json.loads((root/"audits/math_legacy_y3_content_followup_batch07_20261201.json").read_text(encoding="utf-8"))
        assert followup7["source_commit"]==PIN and followup7["status"]=="QA_HOLD" and followup7["ready"] is False
        expected7={f"MT3-PDP-{n:03d}" for n in (55,56,57,58,61,62,63,64,65,66)}
        assert {r["lesson_id"] for r in followup7["records"]}==expected7 and len(followup7["records"])==10
        assert set(revisions).isdisjoint(expected7)
        for record in followup7["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==88
        followup8=json.loads((root/"audits/math_legacy_y3_content_followup_batch08_20261201.json").read_text(encoding="utf-8"))
        assert followup8["source_commit"]==PIN and followup8["status"]=="QA_HOLD" and followup8["ready"] is False
        expected8={f"MT3-PDP-{n:03d}" for n in (67,68,69,70,76,77,78,79,83,84,88,89,93,95,96,97,100,101,103,110,111)}
        assert {r["lesson_id"] for r in followup8["records"]}==expected8 and len(followup8["records"])==21
        assert set(revisions).isdisjoint(expected8)
        for record in followup8["records"]:
            assert record["ready"] is False
            assert record["expected_original_objective"] and len(record["activities"])==3
            revisions[record["lesson_id"]]=record
            exact_original[record["lesson_id"]]=record["expected_original_objective"]
        assert len(revisions)==109
    number_mapping=json.loads((root/"audits/math_legacy_y23_number_mapping_followup_20261201.json").read_text(encoding="utf-8"))
    assert number_mapping["source_commit"]==PIN and number_mapping["status"]=="QA_HOLD" and number_mapping["ready"] is False
    number_records=[r for r in number_mapping["records"] if r["year"]==year]
    expected_number={2:{"MT2-PDP-003","MT2-PDP-012"},3:{"MT3-PDP-001","MT3-PDP-002"}}[year]
    assert {r["lesson_id"] for r in number_records}==expected_number and len(number_records)==2
    assert set(revisions).isdisjoint(expected_number)
    for record in number_records:
        assert record["ready"] is False and len(record["activities"])==3
        mass_records.append(record)
        revisions[record["lesson_id"]]={**record,"title":record["proposed_title"],"sk":record["proposed_sk"],"sp":record["proposed_sp"],"mapping_rehearsal":True}
    assert len(revisions)==(109 if year==2 else 111)
    # Full descriptive compounds for exact reviewed mapping identities.
    # The source identity guard below must succeed before replacing the field.
    compound_display={
        "MT3-PDP-009":"1.1.1(i) Membaca nombor dalam perkataan; 1.1.1(ii) Menyebut nombor dalam angka; 1.1.2(iii) Membandingkan nilai dua nombor; 1.4.1 Menyatakan nilai tempat dan nilai digit.",
        "MT3-PDP-043":"3.1.6(i) Menolak pecahan wajar berpenyebut sama; 3.1.6(ii) Penyebut 2 dengan 4/6/8/10; 3.1.6(iii) Penyebut 3 dengan 6/9; 3.1.6(v) Penyebut 4 dengan 8."
    } if year==3 else {
        "MT2-PDP-089":"6.2.2 Menimbang objek; 6.2.3 Menganggar jisim.",
        "MT2-PDP-096":mapping096["proposed_sp_description"]
    }
    # DSKP KSSR (Semakan 2017), Y2 p54; Y3 pp34,38,42.
    # Only the five rehearsed mapping identities may receive these labels.
    sk_display={
        "MT2-PDP-088":"6.2 Jisim",
        "MT2-PDP-089":"6.2 Jisim",
    } if year==2 else {
        "MT3-PDP-009":"1.1 Nilai nombor; 1.4 Nilai tempat",
        "MT3-PDP-025":"2.2 Tolak dalam lingkungan 10 000",
        "MT3-PDP-043":"3.1 Pecahan",
    }
    for record in number_records:
        key=record["lesson_id"]
        sk_display[key]=record["proposed_sk_label"]
        desc=record["proposed_sp_description"]
        compound_display[key]=desc if ";" in record["proposed_sp"] else record["proposed_sp"]+" "+desc
    original_rows=runtime._rph_rows
    def proposed_rows(state,*args,**kwargs):
        rows=original_rows(state,*args,**kwargs)
        edit=revisions.get(state.get("pdp_sequence_code"))
        if state.get("subject")!="Matematik" or state.get("year")!=f"Tahun {year}":
            return rows
        code=state.get("pdp_sequence_code")
        if code not in {f"MT{year}-PDP-{n:03d}" for n in range(1,112)}:
            return rows
        pairs=state.get("_rph_verified_display_standard_pairs") or []
        if not pairs:
            # Telegram's PdP picker stores grouped codes instead of Web's
            # display pairs. Match those selections to the current catalogue
            # so a stale bot menu cannot silently override reviewed mappings.
            if not state.get("quick_material_flow"):
                return rows
            pairs=[
                row for row in runtime._math_sk_y2_rph_rows(state["year"],state["subject"])
                if row.get("pdp_sequence_code")==code and row.get("pdp_title")==state.get("pdp_title")
            ]
            for kind in ("sk","sp"):
                selected=set().union(*(parse_standard_codes(value)
                    for value in state.get("grouped_"+kind+"_codes",[])))
                expected=set().union(*(parse_standard_codes(pair.get(kind+"_code"))
                    for pair in pairs))
                if not selected or selected!=expected:
                    return rows
        full=full_standard_rows(root,year,pairs)
        full_standard_values.update(" ".join(v.split()) for v in full.values())
        if not edit:
            return {**rows,**full}
        if state.get("pdp_title")!=edit["title"]:
            return rows
        for key in ("sk","sp"):
            actual=set().union(*(parse_standard_codes(pair.get(key+"_code")) for pair in pairs))
            if actual!=parse_standard_codes(edit[key]):
                return rows
        original_objective=str(rows.get("OBJEKTIF PEMBELAJARAN",""))
        if edit.get("mapping_rehearsal"):
            pass  # Exact original catalogue identity already verified by the reader overlay.
        elif edit["lesson_id"] in exact_original:
            if original_objective!=exact_original[edit["lesson_id"]]:
                return rows
        elif not edit.get("mapping_rehearsal") and "menunjukkan pengetahuan atau kemahiran berdasarkan" not in original_objective:
            return rows
        if edit["lesson_id"] in sk_display:
            assert edit.get("mapping_rehearsal"), "SK_LABEL_OUTSIDE_MAPPING"
            rows={**rows,"STANDARD KANDUNGAN":sk_display[edit["lesson_id"]]}
        if edit["lesson_id"] in compound_display:
            rows={**rows,"STANDARD PEMBELAJARAN":compound_display[edit["lesson_id"]]}
        applied.add(edit["lesson_id"])
        detail=Y2_DETAILED_ACTIVITIES.get(edit["lesson_id"])
        labels=detail[::2] if detail else ("Penerangan berpandu","Latihan pasangan","Pentaksiran individu")
        activities=detail[1::2] if detail else edit["activities"]
        phases="\n\n".join("Aktiviti "+str(i)+" – "+label+"\n"+content for i,(label,content) in enumerate(zip(labels,activities),1))
        # Do not append stale topic-generic native BBM (e.g. geometry models
        # on number lessons). Preserve the exact selected textbook reference.
        reference=str(state.get("textbook_ref") or "").strip()
        materials=edit["materials"].strip().rstrip(";")
        assert materials, ("MISSING_REVIEWED_MATERIALS",edit["lesson_id"])
        if reference:
            materials+="; Buku teks (rujukan: "+reference+")"
        elif edit["lesson_id"]=="MT2-PDP-007":
            assert edit.get("scope_reference")=="Jilid 1, hlm. 13–15 (rujukan topik disahkan, halaman sesi asal tidak direkodkan)"
            materials+="; Buku teks Jilid 1, hlm. 13–15 (rujukan topik)"
        return {**rows,**full,**revised_support(rows,edit),**reflection_for(state,edit,rows),"OBJEKTIF PEMBELAJARAN":edit["objective"],"KRITERIA KEJAYAAN":edit["criteria"],
                "SET INDUKSI":edit["induction"],"AKTIVITI UTAMA":phases,"PENUTUP":edit["closure"],
                "BAHAN BANTU MENGAJAR":materials,
                "PENTAKSIRAN":(detail[-1] if detail else edit["activities"][2].replace("□","?"))}
    runtime._rph_rows=proposed_rows
    # Exact observed code-only strings in four original audit PDFs.
    # Keep each Roman-numeral subclause, not just its numeric parent.
    # Local QA only, with the existing document quality check unchanged.
    compound_codes={
        2:("1.1.1(i);1.1.1(ii);1.1.1(iii)",),
        3:("1.1.1(i);1.1.1(ii);1.1.1(iii);1.4.1",
           "1.1.1(i);1.1.1(ii);1.1.2(iii);1.4.1",
           "3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(v)",
           "3.1.5(i);3.1.5(ii);3.1.5(iii)",
           "3.1.6(i);3.1.6(ii);3.1.6(iii);3.1.6(iv)")
    }
    approved={tuple(x.strip() for x in v.split(";")) for v in compound_codes[year]}
    # Preserve exact, full descriptions generated from the DSKP register,
    # including Roman subclauses and multi-standard selections.
    full_standard_values=set()
    # The selected rows can be corrected later by the guarded mapping overlay;
    # record full strings when the final row wrapper produces them instead.
    previous_dedup=runtime._dedup_standard_lines_v25216
    def preserve_exact_subclauses(value):
        if isinstance(value,str):
            normalized=" ".join(value.split())
            if normalized in full_standard_values or normalized in compound_display.values():
                return normalized
            pieces=tuple(x.strip() for x in re.split(r"[;\n]+",value) if x.strip())
            if pieces in approved:
                return "; ".join(pieces)
        return previous_dedup(value)
    runtime._dedup_standard_lines_v25216=preserve_exact_subclauses
    return revisions, applied, mass_records



def math_year2_rph_document_input(runtime, state, text):
    """Resolve corrected selections when a teacher requests the RPH file."""
    if state.get("_rph_verified_display_standard_pairs") or not state.get("quick_material_flow"):
        return state, text
    lesson=state.get("pdp_sequence_code")
    original=[
        row for row in runtime._sm2542_rows("Tahun 2","Matematik")
        if row.get("pdp_sequence_code")==lesson
    ]
    corrected=[
        row for row in runtime._math_sk_y2_rph_rows("Tahun 2","Matematik")
        if row.get("pdp_sequence_code")==lesson
    ]
    if not original or original==corrected:
        return state, text
    if state.get("pdp_title")!=original[0].get("pdp_title"):
        return state, text
    for kind in ("sk","sp"):
        selected=set().union(*(parse_standard_codes(value)
            for value in state.get("grouped_"+kind+"_codes",[])))
        expected=set().union(*(parse_standard_codes(row.get(kind+"_code"))
            for row in original))
        if not selected or selected!=expected:
            return state, text
    reviewed=dict(state)
    title=corrected[0]["pdp_title"]
    reviewed.update(pdp_title=title, subtopic=title, rpt_topic=title,
                    _rph_verified_display_standard_pairs=corrected)
    runtime._commit_multi_sp(reviewed, corrected)
    return reviewed, runtime._local_rph_text(reviewed)

MAPPING_REVIEW = "audits/math_legacy_y2_mapping_review_20261201.json"


def install_year2_candidate(runtime, root, path):
    """Apply the reviewed Year 2 mappings through the native catalogue reader."""
    year = 2
    hooks = ("_rph_rows", "_dedup_standard_lines_v25216", "_math_sk_y2_rph_rows")
    originals = {name: getattr(runtime, name, None) for name in hooks}
    from copy import deepcopy
    controls = (("Tahun 3", "Matematik"), ("Tahun 4", "Matematik"), ("Tahun 2", "Sains"))
    try:
        reader = runtime._sm2542_rows
        before = {key: deepcopy(reader(*key)) for key in controls}
        worksheets = deepcopy(reader("Tahun 2", "Matematik"))
        revisions, applied, mappings = prepare_private_candidate(runtime, year, root, private_qa=True)
        review = json.loads((root / MAPPING_REVIEW).read_text(encoding="utf-8"))
        actual = {
            record["lesson_id"]: {
                "title": record["proposed_title"],
                "sk": record.get("proposed_sk", record.get("sk")),
                "sp": record["proposed_sp"],
                "textbook_pages": record["original_tb"],
            }
            for record in mappings
        }
        if review["status"] != "SOURCE_VERIFIED" or review["mappings"] != actual:
            raise ValueError("Year 2 source mappings do not match the academic review")
        reviewed_ids = rehearse_source_mapping(path, runtime, mappings, year)
        if len(revisions) != 109 or len(reviewed_ids) != 5:
            raise ValueError("Year 2 ordinary RPH candidate is incomplete")
        for key, previous in before.items():
            if runtime._sm2542_rows(*key) != previous:
                raise ValueError(f"Unexpected catalogue change for {key}")
        if reader("Tahun 2", "Matematik") != worksheets:
            raise ValueError("Year 2 worksheet catalogue changed")
        return revisions, applied, mappings, reviewed_ids
    except Exception:
        for name, original in originals.items():
            setattr(runtime, name, original)
        raise
