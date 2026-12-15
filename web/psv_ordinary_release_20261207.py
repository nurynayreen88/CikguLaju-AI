"""Reviewed KSSR SK PSV Web RPH. Independent of provisional Telegram plans."""
import csv
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
import re

from web import psv_2027_rph_release_bridge as psv

SOURCE = "psv-sk-ordinary-reviewed"
FLAG = "CIKGULAJU_PSV_WEB_REVIEWED_ENABLED"
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("audits/psv_web_reviewed_release_20261207.json")
AUDIT = Path("rph_standalone/psv/audits/psv_individual_210_review_20261105.csv")
FIRST_YEARS = (2, 4, 5)
SECOND_YEARS = (3, 6)
YEARS = tuple(sorted(FIRST_YEARS + SECOND_YEARS))
SECOND_MANIFEST = Path("audits/psv_web_second_editorial_20261207.json")
SECOND_FLAG = "CIKGULAJU_PSV_WEB_SECOND_COHORT_ENABLED"
_TIMES = (5, 15, 25, 10, 5)
_STAGE_NAMES = ("set induksi", "aktiviti 1", "aktiviti 2", "pbd", "penutup")
_DAY_NAMES = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")

# Editorial steps for the pinned Year 2 artwork sources; maintain the same SK/SP, evidence, materials and timing.
_Y2_STEP_PILOT = {
    1: (
        "Guru menunjukkan rupa organik sayur pada BT ms 6–7 dan mencontohkan garisan selari lurus, melengkung dan beralun.",
        "Murid menjejak rupa sebiji sayur di udara dan menamakan satu jenis garisan yang sesuai untuk lakarannya.",
        "Murid melakar tiga rupa sayur dan mencuba dua jenis garisan selari dengan pensel warna dan oil pastel.",
        "Murid banding dua sampel dan catat satu perbezaan pada kesan atau jarak garisan.",
        "Guru menyemak kad bahasa seni dan dua sampel teknik dengan catatan perbezaan.",
        "Murid tunjuk rupa sayur dan unsur imbangan pada sampel; jika belum jelas, murid membandingkan semula dua garisan bersama guru.",
    ),
    2: (
        "Guru menunjukkan lakaran timun dan lobak pada BT ms 8–9 serta tiga cara menyusun garisan selari.",
        "Murid memilih satu media dan mencuba susunan garisan pada cebisan kertas untuk melihat perbezaannya.",
        "Murid membuat dua lakaran timun dan lobak, kemudian menguji jenis garisan selari sebelum memilih media.",
        "Murid menyusun sayur pada ruang hadapan dan belakang; labelkan kedudukan dan media yang dipilih pada lakaran.",
        "Guru menyemak label pada lakaran, dua percubaan media dan kedudukan sayur pada kedua-dua ruang.",
        "Murid menunjuk pilihan media dan menerangkan satu sebab susunan hadapan-belakang itu jelas.",
    ),
    3: (
        "Guru merujuk BT ms 8–9 dan menunjukkan cara mengisi rupa sayur dengan garisan selari lurus, melengkung dan beralun.",
        "Murid berlatih satu garisan di ruang kecil dan menentukan sayur yang akan dilukis di hadapan dan belakang.",
        "Murid melukis rupa timun, lobak dan labu air dengan kedudukan hadapan-belakang yang jelas.",
        "Murid mengisi tiga rupa sayur dengan tiga jenis garisan selari, kemudian menyemak imbangan susunan.",
        "Guru menyemak rupa sayur, garisan selari dan imbangan pada karya serta memerhati murid menggunakan dan menyimpan alatan dengan selamat.",
        "Murid menunjukkan lokasi tiga jenis garisan dan membaiki satu bahagian yang belum jelas.",
    ),
    4: (
        "Guru menunjukkan contoh bingkai pada BT ms 9 dan menerangkan kedudukan labu air di belakang serta lobak di hadapan.",
        "Murid melihat lakaran sendiri dan mengenal pasti satu garisan atau bahagian bingkai yang perlu dikemas.",
        "Murid mengemas garisan dan membingkai karya Garis di Sana, Garis di Sini.",
        "Murid menunjuk rupa organik dan menerangkan bagaimana imbangan atau ruang hadapan-belakang membantu susunan karya.",
        "Guru menyemak kekemasan dan mendengar ulasan murid tentang dua unsur seni yang ditunjukkan.",
        "Murid menunjukkan satu bahagian yang telah dikemas, kemudian mencadangkan satu penambahbaikan dan menerangkan kesannya.",
    ),
    5: (
        "Guru menunjukkan pada BT ms 14–15 bagaimana dua dan tiga kali lipatan menghasilkan rupa berulang.",
        "Murid membandingkan contoh bukaan dan menunjuk satu bahagian yang memperlihatkan kontra atau harmoni.",
        "Murid mencuba dua susunan lipatan dan menggunting motif dengan gunting tumpul di bawah pemantauan.",
        "Murid membuka hasil guntingan dan membandingkan corak sebelum memilih hiasan untuk Bekas Air Comel.",
        "Guru menyemak kedua-dua percubaan lipatan, rupa terhasil dan penggunaan gunting yang selamat.",
        "Murid menunjukkan dua sampel lipatan dan memberi satu sebab memilih warna untuk corak pilihannya.",
    ),
    6: (
        "Guru menunjukkan urutan lipat, gunting dan tampal corak di sekeliling bekas air, berpandukan BT ms 16–17.",
        "Murid memeriksa ruang pada contoh bekas dan menanda lebar jalur yang akan diuji.",
        "Murid melakar dua susunan corak dan mencuba setiap susunan pada jalur kertas warna.",
        "Murid menggunting satu motif dengan selamat, menguji saiznya pada jalur dan memilih susunan yang sesuai bagi bekas.",
        "Guru menyemak dua lakaran, satu motif potongan dan pilihan susunan pada jalur percubaan.",
        "Murid menunjukkan susunan pilihan dan menerangkan satu warna yang membantu menghasilkan harmoni.",
    ),
    7: (
        "Guru merujuk BT ms 16–17 dan menunjukkan cara melipat kertas dua kali, menggunting motif dan membukanya.",
        "Murid menyusun dua motif contoh di atas jalur tanpa gam supaya jarak pengulangan sekata.",
        "Murid menggunting dan menyusun dua motif berulang pada jalur hiasan, kemudian menampal jalur di keliling bekas.",
        "Murid tekan tampalan dan kukuhkan sambungannya dengan pita kalis air tanpa menutup bukaan bekas.",
        "Guru menyemak pengulangan dua motif, kekuatan tampalan, kemasan dan fungsi bekas.",
        "Murid menunjukkan bahagian sambungan dan membetulkan satu tepi yang longgar jika perlu.",
    ),
    8: (
        "Guru merujuk BT ms 17 dan menunjukkan susunan rupa berulang serta cara melindungi tampalan pada bekas.",
        "Murid memeriksa hasil sendiri untuk mengenal satu tepi longgar atau bahagian yang tidak sekata.",
        "Murid mengukuhkan sambungan dan meluruskan motif yang tidak sekata pada Bekas Air Comel.",
        "Murid menerangkan dua istilah seni seperti rupa dan harmoni atau kontra warna sambil menunjukkan contohnya pada karya.",
        "Guru menyemak kekemasan bekas dan mendengar penggunaan dua istilah seni yang sepadan dengan karya.",
        "Murid menunjukkan satu pembaikan dan menyatakan mengapa pembaikan itu menjadikan hiasan lebih kemas.",
    ),
    9: (
        "Guru menunjukkan cawan kertas pada BT ms 22–23 dan membandingkan tapak yang berat dengan tapak yang mudah bergoyang.",
        "Murid meneka kedudukan cawan yang lebih stabil sebelum menguji pemberat yang disediakan guru.",
        "Murid menguji dua kedudukan tapak bagi cawan A dan B dengan pemberat yang selamat.",
        "Murid melakar kedua-dua tapak piala dan menanda lokasi bahan pemberat pada setiap lakaran.",
        "Guru menyemak dua lakaran tapak, kedudukan cawan dan kesesuaian pemberat.",
        "Murid memilih satu bahan pemberat dan memberi satu alasan berdasarkan hasil ujian kestabilan.",
    ),
    10: (
        "Guru menunjukkan rujukan BT ms 24–25: dua cawan berlainan saiz boleh dibalut dan dicantum pada bahagian dasar.",
        "Murid memegang dua cawan tanpa gam dan memilih dua kedudukan cantuman untuk diuji.",
        "Murid mencuba dua susunan cawan pada meja rata dan membandingkan kestabilan tapak.",
        "Murid melakar pilihan cantuman dan menghias bentuk kad bulat pada lakaran piala.",
        "Guru menyemak dua percubaan, kestabilan tapak dan satu lakaran hiasan murid.",
        "Murid menerangkan sebab satu susunan lebih sesuai dengan menunjuk bagaimana piala itu berdiri.",
    ),
    11: (
        "Guru menunjuk urutan pada BT ms 24–25 dan membantu menyiapkan bibir cawan dengan selamat sebelum kerja murid bermula.",
        "Murid menunjukkan bahagian dasar untuk cantuman serta memeriksa arah cawan sebelum membalutnya.",
        "Murid membalut dua cawan A dan B dengan kertas kilat lalu mencantum bahagian dasarnya.",
        "Murid menampal kad bulat dan hiasan selamat, kemudian mengemas tepi balutan.",
        "Guru memeriksa bahawa kedua-dua cawan bercantum kukuh dan piala berdiri stabil di meja rata.",
        "Murid menunjukkan kemasan karya dan membetulkan tepi balutan yang tidak rapat jika perlu.",
    ),
    12: (
        "Guru merujuk BT ms 25 dan menunjukkan cara memeriksa sambungan serta imbangan bentuk piala.",
        "Murid mengenal satu bahagian sambungan atau hiasan yang perlu dikemas sebelum pameran.",
        "Murid mengemas cantuman dua cawan dan menguji sama ada piala berdiri tegak di atas permukaan rata.",
        "Murid mempamerkan piala dan menerangkan imbangan serta bentuk konkrit dengan merujuk bahagian tertentu pada karya.",
        "Guru menyemak kestabilan dan kemasan, kemudian mendengar dua istilah seni yang digunakan oleh murid.",
        "Murid menunjukkan satu pembaikan pada karya dan menerangkan kesannya pada kestabilan atau kemasan.",
    ),
    13: (
        "Guru merujuk BT ms 30–31 dan menunjukkan perbezaan bentuk gasing leper dengan gasing jantung.",
        "Murid menanda paksi tengah pada kedua-dua contoh dan membandingkan bahagian kiri dan kanan untuk mengenal simetri.",
        "Murid melakar dua bentuk gasing dan menandakan paksi tengah pada setiap lakaran.",
        "Murid menyusun contoh lilitan tali tebal pada kad bulat dan menyentuh kesannya untuk mengenal jalinan.",
        "Guru menyemak dua lakaran, kedudukan paksi dan contoh jalinan tali.",
        "Murid menunjukkan paksi pada lakaran dan menggunakan istilah imbangan simetri ketika menerangkan bentuknya.",
    ),
    14: (
        "Guru menunjukkan kad bulat, paksi kertas tumpul prasiap dan contoh lilitan tali berdasarkan BT ms 32–33.",
        "Murid menanda pusat paksi pada lakaran sebelum mencuba kad yang telah disediakan oleh guru.",
        "Murid menguji dua kedudukan paksi prasiap, satu di tengah dan satu di luar tengah, dengan putaran terkawal di meja rata.",
        "Murid memilih kedudukan yang lebih seimbang dan menyusun lilitan tali tebal di sekeliling titik tersebut.",
        "Guru menyemak lakaran pusat paksi, hasil dua ujian dan penggunaan alat yang selamat.",
        "Murid menunjukkan kedudukan pilihannya dan memberi satu sebab berpandukan perbezaan imbangan.",
    ),
    15: (
        "Guru menunjukkan urutan BT ms 32–33 serta cara memasang paksi kertas tumpul pada kad berlubang prasiap.",
        "Murid menunjukkan titik pusat dan arah lilitan sebelum mengambil gam dan tali daripada guru.",
        "Murid mencantum paksi prasiap pada pusat kad bulat, kemudian melilit serta melekat tali tebal dengan kemas.",
        "Murid menguji putaran gasing di atas meja rata secara bergilir dan membetulkan lilitan yang longgar.",
        "Guru menyemak kedudukan paksi pusat, kemasan lilitan dan kestabilan semasa putaran.",
        "Murid menunjukkan satu kesan imbangan simetri pada gasingnya dan mencuba semula selepas pembetulan jika diperlukan.",
    ),
    16: (
        "Guru merujuk BT ms 33 dan menunjukkan cara membanding dua putaran pada permukaan meja yang sama.",
        "Murid memeriksa pusat paksi dan lilitan sendiri, lalu mengenal pasti satu bahagian yang perlu dibaiki.",
        "Murid mengemaskan kedudukan paksi prasiap atau merapatkan lilitan tali yang longgar.",
        "Murid membuat dua ujian putaran terkawal dan menyatakan putaran yang bertahan lebih lama.",
        "Guru memerhati kestabilan gasing dan menyemak satu pembaikan yang dilakukan oleh murid.",
        "Murid menerangkan pembaikan dengan menggunakan dua istilah, imbangan dan jalinan, sambil merujuk gasingnya.",
    ),
    17: (
        "Guru merujuk BT ms 38–39 dan menunjukkan rupa serta garisan pada peralatan sukan.",
        "Murid menyentuh dua permukaan berjalinan dan melihat contoh pemindahan jalinan melalui gosokan.",
        "Murid menggunakan pensel warna dan krayon tidak toksik untuk menghasilkan dua sampel jalinan.",
        "Murid mengenal garisan titik-titik dan putus-putus, mencatat satu beza antara sampel, dan melakar susunan buah untuk sesi berikut.",
        "Guru menyemak kad bahasa seni, dua sampel dan catatan perbezaan teknik.",
        "Murid menunjuk jalinan yang terhasil dan menamakan dua istilah berdasarkan sampelnya.",
    ),
    18: (
        "Guru merujuk BT ms 40–41 dan menunjukkan cara menahan kertas pada permukaan berjalinan semasa membuat gosokan.",
        "Murid menguji tekanan krayon pada cebisan kertas dan memilih dua kesan jalinan yang mudah dibezakan.",
        "Murid melakar pisang, epal dan satu buah pilihan dalam susunan seimbang.",
        "Murid mengisi rupa buah dengan gosokan daripada dua permukaan dan memastikan kertas serta alat digunakan dengan selamat.",
        "Guru menyemak rupa buah dan sekurang-kurangnya dua kesan gosokan, seperti jejak jalinan jelas dan warna dalam rupa.",
        "Murid menunjukkan dua ciri teknik pada karya; guru memerhati cara murid menggunakan dan menyimpan peralatan.",
    ),
    19: (
        "Guru tunjuk Warna-warni Buah-buahan pada BT ms 40–41 dan minta murid menunjuk rupa, garisan serta imbangan yang dapat dilihat.",
        "Murid banding dua jalinan pada karya sendiri dan pilih satu bahagian yang perlukan kemasan gosokan.",
        "Murid tambah gosokan di bahagian belum lengkap dan kemaskan ton tanpa menutup kesan jalinan.",
        "Murid letakkan karya di galeri; rakan menunjuk dua jalinan atau satu cara susunan buah menghasilkan imbangan.",
        "Guru menyemak kemasan dan mendengar murid menerangkan dua unsur seni dengan merujuk karya sendiri.",
        "Murid menyatakan satu kekuatan karya dan mencadangkan satu penambahbaikan yang boleh dibuat.",
    ),
    20: (
        "Guru rujuk BT ms 4–5 dan tunjuk bagaimana ruang pameran Seni Visual dibahagi kepada sudut karya dan laluan pengunjung.",
        "Murid meneliti contoh label dan mengenal tiga butiran penting, iaitu tajuk, media dan teknik.",
        "Murid dalam kumpulan memilih tiga karya daripada Unit 1–5 dan sediakan dua kapsyen yang sepadan dengan karya.",
        "Murid melakar kedudukan karya dan laluan pelawat, kemudian mengagihkan tugas memasang dan menjaga pameran.",
        "Guru menyemak karya yang dipilih, ketepatan dua kapsyen dan keselamatan laluan dalam pelan.",
        "Wakil kumpulan menunjukkan satu lokasi karya pada pelan dan menerangkan tugas setiap ahli.",
    ),
    21: (
        "Guru menunjukkan panduan pameran BT ms 4–5 dan mencontohkan satu ulasan sopan yang menyebut teknik pada karya.",
        "Murid memeriksa laluan pelawat dan memastikan meja serta bahan pameran stabil sebelum pemasangan.",
        "Murid memasang karya bersama kapsyen, kemudian membimbing rakan melihat dua teknik seni di ruang galeri.",
        "Murid memberi satu ulasan karya menggunakan istilah seni dan mengemas serta menyimpan karya selepas pameran.",
        "Guru memerhati cara murid menerangkan teknik dan menggunakan bahasa seni dengan sopan.",
        "Murid semak kapsyen, kedudukan karya dan kebersihan ruang menggunakan senarai semak kumpulan.",
    ),
    22: (
        "Guru menunjukkan contoh cetakan kain di BT ms 48–49 dan mencontohkan cara menyapu cat pada blok span dan tali tebal.",
        "Murid memilih satu rupa organik dan satu rupa geometri untuk dibandingkan pada kain sampel.",
        "Murid menguji capan span dan tali tebal pada dua bahagian kain dengan tekanan yang terkawal.",
        "Murid membandingkan rupa dan warna yang terhasil lalu menunjuk capan yang mempunyai kontra lebih ketara.",
        "Guru menyemak dua sampel capan serta ketepatan istilah rupa dan kontra semasa murid menerangkan.",
        "Murid menunjukkan kedua-dua sampel dan nyatakan satu perbezaan kontra yang dapat dilihat.",
    ),
    23: (
        "Guru tunjuk blok kad dan tali tebal pada BT ms 50–51 serta menerangkan bahagian timbul yang menerima cat.",
        "Murid menanda arah motif pada contoh kad sebelum merancang dua reka bentuk yang berbeza.",
        "Murid melakar dua motif dan melekat tali tebal prapotong pada kad berpandukan lakaran.",
        "Murid menyapu cat poster dan membuat ujian cetakan pada kain contoh untuk menilai keterbacaan motif.",
        "Guru menyemak dua lakaran, padanan blok dan kejelasan corak pada cetakan percubaan.",
        "Murid menunjukkan corak ujian dan membaiki satu bahagian blok jika garisan motif tidak kelihatan.",
    ),
    24: (
        "Guru merujuk BT ms 50–51 dan mencontohkan cara menyapu cat pada dua blok kad bertali tebal.",
        "Murid mencuba tekanan tapak tangan pada alas dan memilih kedudukan dua motif sebelum mula mencetak.",
        "Murid menerap dua blok bermotif pada kain putih mengikut susunan berulang dan tekanan yang sekata.",
        "Murid menukar warna atau jarak mengikut susunan pilihan supaya kontra jelas, kemudian meletakkan kain di ruang pengeringan.",
        "Guru menyemak dua motif capan, susunan pengulangan dan kekuatan kontra pada sehelai kain.",
        "Murid menunjukkan bahagian cetakan paling jelas dan memberi satu sebab berdasarkan cara menekan atau menyusun blok.",
    ),
    25: (
        "Guru merujuk BT ms 51 dan membandingkan rupa organik dengan rupa geometri pada contoh cetakan kain.",
        "Murid memilih dua motif pada kain sendiri dan mengenal pasti satu bahagian yang kontrasnya belum jelas.",
        "Murid mengemas capan pada kain yang telah kering tanpa menutup jalur motif berulang.",
        "Murid mempamerkan kain dan menerangkan susunan motif serta kesan kontra warna kepada pasangan.",
        "Guru menyemak kemasan dan ketepatan dua istilah seni yang digunakan murid.",
        "Murid menunjukkan satu bahagian pada kain dan mencadangkan cara menambah baik kesan cetakannya.",
    ),
    26: (
        "Guru membanding topeng serkup silinder dan topeng muka rata berdasarkan BT ms 56–57.",
        "Murid menyentuh sampel kain felt dan menerangkan satu sifat jalinannya sebelum melakar.",
        "Murid melakar dua rupa burung dalam kedudukan topeng serkup yang berbeza.",
        "Murid mencuba kedudukan mata dengan templat dan menanda paruh kon pada kedua-dua lakaran.",
        "Guru menyemak dua lakaran, ruang mata dan bagaimana paruh menjadi tumpuan rupa burung.",
        "Murid menunjukkan sampel jalinan kain felt dan bahagian topeng yang akan menggunakannya.",
    ),
    27: (
        "Guru mencontohkan silinder kad manila dan menunjukkan lokasi dua bukaan mata serta paruh kon pada BT ms 58–59.",
        "Murid menyusun dua templat mata pada contoh kad tanpa menggunting dan membandingkan kedudukannya.",
        "Murid mengukur lilitan silinder, membuat lakaran rata dan menanda kedua-dua ruang mata sebelum kad dicantum.",
        "Murid melakar paruh kon dan memilih sampel felt yang sesuai untuk bahagian topeng yang berjalinan.",
        "Guru menyemak lakaran silinder, kedudukan dua templat mata dan bentuk paruh.",
        "Murid menunjukkan lokasi felt pada lakaran dan menerangkan satu sebab memilih jalinan tersebut.",
    ),
    28: (
        "Guru menunjukkan urutan membentuk silinder, menanda lubang mata dan memasang paruh kon mengikut BT ms 58–59.",
        "Murid memadankan dua templat mata dan menunjukkan lokasi paruh sebelum guru membantu memotong bukaan.",
        "Murid mencantum kad manila menjadi silinder dan menampal paruh kon supaya melekat kemas.",
        "Murid menambah felt dan menyerahkan topeng untuk diperiksa oleh guru sebelum sebarang cubaan memakai.",
        "Guru memeriksa bahawa felt dan paruh kukuh serta kedua-dua bukaan mata tidak mengganggu penglihatan.",
        "Murid menunjukkan bentuk silinder, kedudukan mata dan hasil kemasan pada topeng.",
    ),
    29: (
        "Guru merujuk BT ms 59 untuk menunjukkan penegasan pada paruh dan kesan jalinan felt.",
        "Murid memeriksa topeng dan memilih satu bahagian yang belum kemas atau belum kukuh.",
        "Murid membaiki tepi atau hiasan felt yang longgar, kemudian meminta guru memeriksa semula ruang mata.",
        "Murid menerangkan dua istilah seni seperti bentuk dan penegasan sambil menunjukkan bahagiannya pada topeng.",
        "Guru menyemak kemasan, bukaan penglihatan yang tidak terhalang dan ketepatan dua istilah murid.",
        "Murid menunjukkan satu pembaikan dan menjelaskan kesannya pada rupa atau fungsi topeng.",
    ),
    30: (
        "Guru menunjukkan gambar tembikar tradisional pada BT ms 64–65 dan menerangkan bentuk konkrit.",
        "Murid melihat satu jalinan tampak dan menyentuh sampel jalinan sentuh untuk membandingkan kedua-duanya.",
        "Murid menggolek satu bebola doh dan satu bebola tanah liat, kemudian mencubit kedua-duanya untuk membentuk ruang kecil.",
        "Murid melabel dua sampel dan mencatat satu perbezaan bahan semasa membentuk dinding bekas.",
        "Guru menyemak kad bahasa seni, dua sampel picitan dan catatan perbezaan antara bahan.",
        "Murid menunjukkan satu jalinan dan satu bentuk pada sampelnya menggunakan istilah yang sesuai.",
    ),
    31: (
        "Guru merujuk BT ms 66–67 dan menunjukkan bentuk kubus dan silinder serta cara memicit bebola doh.",
        "Murid membandingkan contoh dinding nipis dan tebal sebelum memilih cara picitan yang hendak diuji.",
        "Murid membuat dua sampel picitan dengan ketebalan berbeza dan menguji sama ada kedua-duanya kekal tegak.",
        "Murid melakar satu bekas tembikar dan melabel bukaan serta ketebalan dinding yang dipilih.",
        "Guru menyemak dua percubaan teknik dan label pada lakaran.",
        "Murid menyatakan satu sebab memilih ketebalan dinding yang dapat mengekalkan bentuk bekas.",
    ),
    32: (
        "Guru merujuk BT ms 68–69 lalu menunjukkan cara membulatkan doh dan menekan pusatnya dengan ibu jari.",
        "Murid meniru gerakan picitan perlahan dan memeriksa bukaan pada contoh sebelum mengerjakan doh sendiri.",
        "Murid membentuk tembikar mini dengan memicit dinding sambil memusing bekas untuk mengekalkan ketebalan.",
        "Murid meratakan tapak, mengukuhkan bibir yang rapuh dan meletakkan karya di ruang pengeringan yang ditanda.",
        "Guru menyemak sekurang-kurangnya dua ciri seperti bukaan seimbang, dinding tidak rapuh atau tapak rata.",
        "Murid menunjukkan ciri yang dicapai dan membersihkan alas serta menyimpan pencungkil tumpul selepas digunakan.",
    ),
    33: (
        "Guru merujuk kemasan tembikar dalam BT ms 68–69 dan memeriksa sama ada karya cukup kering untuk dicat.",
        "Murid mengenal satu bahagian bibir atau tapak yang memerlukan kemasan sebelum karya dipamerkan.",
        "Murid mengemas bibir dan tapak dengan cara yang ditunjukkan guru, kemudian mewarna menggunakan cat poster jika sudah kering.",
        "Murid mempamerkan karya dan menunjuk contoh bentuk serta jalinan pada tembikar sendiri.",
        "Guru menyemak kestabilan, kemasan dan ketepatan dua istilah seni yang digunakan.",
        "Murid menyatakan satu kekuatan karya dan mencadangkan satu cara menambah baik hasilnya.",
    ),
    34: (
        "Guru menunjukkan BT ms 74–75 dan meminta murid membanding saiz rama-rama, warna dan kontra.",
        "Murid melihat dua sapuan pada kertas kering dan mengenal satu perbezaan tona antara cat air dengan cat poster.",
        "Murid melakar dua susun atur bunga dan rama-rama, kemudian menguji satu sapuan setiap media pada kertas kering.",
        "Murid menunjukkan perbezaan sapuan dan mencatat pemerhatian ringkas pada dua sampel teknik.",
        "Guru menyemak kad bahasa seni, dua sampel serta catatan tentang tona atau kontra.",
        "Murid menggunakan dua istilah untuk menerangkan saiz, tona atau kontra warna pada lakaran pilihan.",
    ),
    35: (
        "Guru merujuk BT ms 76–77 dan mencontohkan sapuan berus pada kertas kering.",
        "Murid membanding dua percubaan seperti sapuan cair dan sapuan pekat sebelum memilih tona latar.",
        "Murid melakar bunga serta rama-rama dan melabel bahagian yang akan dicat.",
        "Murid membuat dua ujian sapuan pada kertas kering, kemudian menanda sapuan yang dikehendaki untuk Taman Mini.",
        "Guru menyemak label bunga dan rama-rama serta dua percubaan sapuan.",
        "Murid memberi satu sebab memilih sapuan atau tona tertentu untuk catan.",
    ),
    36: (
        "Guru merujuk BT ms 78–79 dan menunjukkan sapuan cat air pada kertas kering serta teknik titik dengan putik kapas.",
        "Murid menguji satu sapuan dan satu titik pada cebisan kertas supaya tahu mengekalkan sempadan rupa.",
        "Murid melakar bunga serta rama-rama dan mewarnakannya dengan sapuan basah atas permukaan kering.",
        "Murid menambah titik dan tona latar dengan terkawal, kemudian meletakkan karya di ruang pengeringan.",
        "Guru memeriksa rupa yang dikenal pasti dan dua ciri teknik, iaitu sapuan basah atas kering serta teknik titik.",
        "Murid menunjukkan ciri teknik pada karya dan membersihkan tumpahan serta menyimpan alat dengan selamat.",
    ),
    37: (
        "Guru menunjukkan karya Taman Mini pada BT ms 78–79 dan menerangkan bila karya yang kering boleh dibingkaikan.",
        "Murid mengenal satu bahagian bunga atau rama-rama yang perlu dikemas dan memilih tempat bingkai.",
        "Murid mengemas rupa atau tona yang kurang jelas dan memasang bingkai kertas pada karya yang telah kering.",
        "Murid mempamerkan catan dan menunjuk dua unsur seperti kontra dan tona semasa membuat apresiasi.",
        "Guru menyemak kekemasan bingkai serta ketepatan dua istilah seni yang digunakan pada karya.",
        "Murid menyatakan satu kekuatan catan dan mencadangkan satu penambahbaikan yang masih boleh dibuat.",
    ),
    38: (
        "Guru menunjukkan BT ms 84–85 dan menerangkan bagaimana garisan berlingkar, zigzag serta titik menunjukkan pergerakan.",
        "Murid memerhati demonstrasi sapuan cat cair ke atas garisan yang dibuat dengan oil pastel dan krayon lilin.",
        "Murid menghasilkan dua sampel resis, satu dengan oil pastel dan satu dengan krayon lilin, kemudian menyapu cat cair.",
        "Murid mencatat satu perbezaan antara sampel dan memilih jenis garisan bagi lakaran ikan atau riak.",
        "Guru menyemak kad bahasa seni, dua sampel resis dan catatan perbezaan media.",
        "Murid menunjuk contoh penolakan cat dan menyebut dua istilah bahasa seni berkaitan garisan atau pergerakan.",
    ),
    39: (
        "Guru merujuk BT ms 88–89 dan menunjukkan cara garisan oil pastel putih menentang sapuan cat poster cair.",
        "Murid mengenal tiga jenis garisan sesuai untuk mewakili ikan, riak dan tumbuhan laut.",
        "Murid melakar hidupan laut dan menegaskan tiga variasi garisan menggunakan oil pastel putih atau cerah.",
        "Murid menyapu cat poster cair dengan kemas dan meletakkan catan di ruang kering selepas alatan dibersihkan.",
        "Guru menyemak imej hidupan laut, tiga variasi garisan resis dan kemasan sapuan warna.",
        "Murid menunjukkan bahagian yang jelas kesan resisnya dan menerangkan bagaimana oil pastel menghalang cat.",
    ),
    40: (
        "Guru merujuk Suasana Hidupan Laut pada BT ms 88–89 dan menunjukkan kesan kontra serta pergerakan garisan.",
        "Murid mengenal satu bahagian resis pada karya sendiri yang perlu ditonjolkan atau dikemas.",
        "Murid mengemas garisan ikan atau riak pada karya tanpa menutup kesan resis yang sedia ada.",
        "Murid mempamerkan karya dan menerangkan garisan atau pergerakan dengan menunjukkan dua contoh pada karya.",
        "Guru menyemak kemasan dan ketepatan dua istilah seni yang digunakan semasa apresiasi.",
        "Murid menyatakan satu kekuatan karya dan mencadangkan satu pembaikan yang boleh menonjolkan kesan resis.",
    ),
    41: (
        "Guru merujuk panduan projek gabungan dalam BT ms 46–47 dan menerangkan skop galeri Seni Visual Unit 6–10.",
        "Murid memeriksa pelan ruang dan memilih lokasi karya yang tidak menghalang laluan pelawat.",
        "Murid dalam kumpulan memilih tiga karya dan menyediakan kapsyen yang memadankan tajuk dengan media atau teknik.",
        "Murid melakar kedudukan karya, membahagi peranan dan menetapkan satu langkah menjaga keselamatan ruang.",
        "Guru menyemak tiga karya, ketepatan kapsyen, pelan galeri dan laluan yang selamat.",
        "Wakil kumpulan menunjukkan lokasi satu karya pada pelan dan menyatakan tugasnya semasa pameran.",
    ),
    42: (
        "Guru merujuk BT ms 46–47 dan mengingatkan bahawa sesi ini mempamerkan karya Seni Visual.",
        "Murid memeriksa laluan dan susun atur karya sebelum membuka pameran kepada rakan sekelas.",
        "Murid mempamerkan karya Unit 6–10 dan menerangkan dua teknik secara bergilir kepada pengunjung.",
        "Murid memberi satu ulasan sopan, memulangkan hasil kepada pemilik, kemudian mengemas ruang.",
        "Guru mendengar penerangan dan ulasan seni murid serta menyemak keselamatan ruang pameran.",
        "Murid bersama kumpulan menyemak bahan telah dikembalikan dan ruang dibiarkan bersih.",
    ),
}

_Y3_STEP_PILOT = {1: ('Guru membandingkan kedudukan roda dekat dan roda jauh pada contoh BT ms 6–7 dan menunjukkan silang pangkah '
     'dengan jarak berbeza.',
     'Murid menelusuri roda dan asap pada contoh, lalu menunjuk satu bahagian yang nampak dekat atau jauh.',
     'Murid mengisi dua petak kecil dengan silang pangkah rapat dan jarang menggunakan pensel yang sama.',
     'Murid membanding gelap-cerah dan menanda petak yang sesuai untuk ruang terlindung pada lakaran lokomotif.',
     'Guru menyemak dua sampel, meminta dua istilah bahasa seni dan menilai satu sebab pemilihan silang pangkah.',
     'Murid menunjukkan garisan pada salah satu petak dan menerangkan kesan ruang tanpa meniru contoh guru.'),
 2: ('Guru merujuk BT ms 8–9 dan menunjukkan dua kedudukan roda serta cara garisan beralun menggerakkan asap.',
     'Murid meneliti contoh dan menguji dua arah asap pada kertas kecil.',
     'Murid menghasilkan dua lakaran awal dengan kedudukan roda yang berbeza dan arah asap yang jelas.',
     'Murid melabelkan dua jenis garisan, membandingkan lakaran dan memilih satu untuk diteruskan.',
     'Guru menyemak dua lakaran, dua label jenis garisan dan alasan pemilihan susunan roda.',
     'Murid menunjukkan pada lakaran bagaimana satu perbezaan kedudukan menyampaikan ruang atau gerak.'),
 3: ('Guru menunjukkan semula urutan BT ms 8–9: rupa lokomotif, roda bertindih, asap dan silang pangkah.',
     'Murid menentukan dua kawasan sesuai untuk silang pangkah rapat atau jarang, menggunakan lakaran pilihan '
     'sendiri.',
     'Murid melukis lokomotif, menyusun roda dengan sebahagian bertindih dan membina asap menggunakan garisan '
     'beralun.',
     'Murid menambah dua kesan silang pangkah dengan jarak berbeza, mengikut ruang yang telah ditanda.',
     'Guru menyemak karya lengkap, dua kesan silang pangkah, roda berlapis dan asap bergerak.',
     'Murid menunjuk dua kawasan teknik dan membaiki satu kesan yang belum jelas sebelum menyimpan karya.'),
 4: ('Guru menggunakan BT ms 8–9 untuk menunjukkan satu ciri kemasan dan memberi contoh ulasan spesifik tentang '
     'roda atau asap.',
     'Murid menyemak karya sendiri untuk memilih satu bahagian yang boleh dikemas tanpa menghilangkan silang '
     'pangkah.',
     'Murid mengemas satu bahagian yang dipilih dan mempamerkan karya mengikut giliran kumpulan.',
     'Murid menggunakan istilah ruang dan pergerakan untuk mengulas karya rakan dengan menunjuk bahagian yang '
     'dimaksudkan.',
     'Guru memeriksa kemasan sebenar, mendengar dua istilah seni dan merekodkan satu ulasan rakan yang relevan.',
     'Murid menyatakan pembaikan yang dibuat dan menulis satu cadangan seterusnya berdasarkan maklum balas.'),
 5: ('Guru merujuk contoh montaj BT ms 14–15 dan menunjukkan perbezaan imej di ruang hadapan dan belakang.',
     'Murid membandingkan contoh yang seimbang dengan contoh yang berat di satu sisi menggunakan kad gambar.',
     'Murid menguji dua susunan kad tanpa gam, dengan menukar saiz dan kedudukan imej utama.',
     'Murid menunjukkan bagaimana satu susunan membuat imej kelihatan bersatu dan seimbang.',
     'Guru menyemak dua susunan dan meminta murid menunjuk dua unsur dengan menggunakan istilah seni yang tepat.',
     'Murid menjelaskan pilihan susunan yang paling jelas menunjukkan ruang dan kesatuan.'),
 6: ('Guru merujuk Poster Perayaan BT ms 16–17 dan menunjukkan pilihan gambar pelbagai saiz yang masih menepati '
     'tema.',
     'Murid menyisih gambar yang tidak sesuai dan memilih bahan latar serta imej utama.',
     'Murid merancang dua cadangan susunan poster pada kertas berbeza sebelum menampal.',
     'Murid menandakan ruang hadapan, belakang dan tajuk pada susunan pilihan, kemudian semak imbangan secara '
     'berpasangan.',
     'Guru menilai dua susun atur serta sebab pemilihan tema, ruang dan kedudukan tajuk.',
     'Murid menunjukkan satu gambar yang diubah kedudukan untuk menguatkan imbangan atau kesatuan.'),
 7: ('Guru menunjukkan urutan poster montaj BT ms 16–17 dan mendemonstrasi cara menggunting dengan selamat serta '
     'menyapu gam nipis.',
     'Murid menyusun gambar ikut lakaran dan menerima satu maklum balas sebelum kerja tampalan.',
     'Murid melekatkan latar dan menyusun imej tema, dengan imej besar di ruang hadapan dan imej kecil di '
     'belakang.',
     'Murid menampal imej satu persatu, meratakan tepi dan meletakkan tajuk tanpa mengganggu imej utama.',
     'Guru memeriksa kesesuaian tema, ruang, imbangan dan kemasan gam pada poster sebenar.',
     'Murid menunjukkan dua keputusan reka letak sambil mengemas potongan dan memulangkan gunting.'),
 8: ('Guru menunjukkan satu contoh poster montaj kemas daripada BT ms 16–17 dan satu contoh yang ruangnya '
     'mengelirukan.',
     'Murid menanda satu masalah nyata pada karya sendiri seperti tepi terangkat atau tajuk menindih imej.',
     'Murid memperbaiki bahagian yang ditanda, mempamerkan hasil dan menerangkan satu pilihan ruang atau '
     'imbangan.',
     'Murid mengulas poster rakan dengan dua istilah bahasa seni dan satu cadangan yang boleh dibuat.',
     'Guru menyemak satu kemasan yang ditambah baik dan mendengar ulasan murid sambil merujuk hasil sebenar.',
     'Murid merekodkan satu kekuatan dan satu pembaikan yang masih wajar dibuat selepas menerima maklum balas.'),
 9: ('Guru menunjukkan keratan bendi dan saderi prapotong berpandukan BT ms 22–23 dan mencontohkan tekanan capan '
     'yang terkawal.',
     'Murid membandingkan rupa dan jalinan dua permukaan sebelum meramal capannya.',
     'Murid mengecap kedua-dua bahan pada kertas sampel, memilih warna yang berbeza jelas daripada latar.',
     'Murid melabel setiap bahan dan menunjukkan perbezaan rupa atau kesan tekanannya.',
     'Guru menyemak dua sampel berlabel dan mendengar perbandingan bentuk dan kontra pada hasil sebenar.',
     'Murid menjelaskan bahan yang akan dipilih sebagai motif serta sebabnya.'),
 10: ('Guru merujuk Selempang Pancar BT ms 24–25 dan menunjukkan susunan pancaran daripada satu titik tengah.',
      'Murid membanding susunan pancaran yang teratur dengan satu susunan yang kurang jelas kedudukan pusatnya.',
      'Murid melakar dua susunan motif pada kertas, kemudian menguji dua capan pada cebisan kain.',
      'Murid memilih susunan berdasarkan kejelasan motif, jarak dan beza warna pada kedua-dua sampel.',
      'Guru menyemak dua lakaran, dua ujian capan dan sebab pilihan sebelum kain akhir digunakan.',
      'Murid menunjukkan pusat susunan pilihan dan menanda cap pertama pada lakaran.'),
 11: ('Guru mempamer contoh Selempang Pancar BT ms 24–25 serta cara menggunakan acuan tumpul dan bahan '
      'prapotong.',
      'Murid menanda pusat dan arah pancaran pada kain putih mengikut lakaran yang dipilih.',
      'Murid mengecap saderi dan bendi dalam susunan pancaran sambil mengawal jumlah cat dan tekanan.',
      'Murid menyemak ruang antara motif dan meletakkan selempang pada alas pengeringan supaya corak tidak '
      'comot.',
      'Guru menyemak rupa capan, kejelasan susunan pancaran dan kebersihan kemasan.',
      'Murid menunjukkan bidang yang paling jelas coraknya, mengelap tumpahan dan memulangkan acuan.'),
 12: ('Guru memeriksa selempang telah kering dan membandingkan contoh BT ms 24–25 dengan dua contoh rupa serta '
      'jalinan murid.',
      'Murid menanda satu bahagian yang perlu diperbaiki tanpa menutup corak asal.',
      'Murid mengemas tepi atau satu motif, mempamerkan selempang dan menunjuk dua unsur seni yang kelihatan.',
      'Murid memberi satu ulasan khusus kepada rakan dengan menunjuk kesan atau kedudukan motif yang dinilai.',
      'Guru menyemak kemasan, dua istilah seni, satu pembaikan dan satu ulasan yang relevan.',
      'Murid merekod satu kekuatan selempang dan memastikan ruang pameran ditinggalkan bersih.')}

_Y3_STAGE_013_024 = {13: ('Guru merujuk BT ms 30–31 untuk menunjukkan bentuk dan warna serangga serta keseimbangan mobail.',
      'Murid membandingkan dua serangga dan menyebut bahagian yang memberi ciri bentuk pada setiap satunya.',
      'Murid menghasilkan dua lakaran serangga dan melabel dua bahan terpakai yang sesuai dan ringan.',
      'Murid menguji kedudukan dua kad lakaran pada pemegang contoh untuk melihat sisi yang condong.',
      'Guru menyemak dua lakaran, dua bahan dan penggunaan istilah imbangan secara tepat.',
      'Murid menunjuk satu perubahan kedudukan yang akan menjadikan gantungan lebih seimbang.'),
 14: ('Guru merujuk BT ms 32–33 dan menunjukkan dua cara mengikat tali pendek pada kad yang telah ditebuk.',
      'Murid mengulang kedua-dua cara ikatan menggunakan bahan latihan dan memeriksa ikatan yang tidak mudah '
      'terlucut.',
      'Murid melakar cawan kertas dengan titik gantung dan menguji dua kedudukan pemegang pada rak '
      'demonstrasi.',
      'Murid membandingkan hasil ujian, menanda ikatan yang dipilih dan mengemas tali yang berlebihan.',
      'Guru menyemak dua ikatan, lakaran titik gantung dan hasil ujian keseimbangan.',
      'Murid menerangkan bagaimana kedudukan tali mempengaruhi sisi yang condong.'),
 15: ('Guru menunjukkan contoh mobail Serangga Kecil BT ms 34–35 dengan dua gantungan dan satu cawan kertas.',
      'Murid membanding pilihan serangga ringan dan menanda kedudukan tali pada cawan pratebuk.',
      'Murid menghias dua serangga, mengikat setiap satu pada tali pendek dan memasang kedua-duanya pada '
      'cawan.',
      'Murid menguji mobail di rak rendah bersama guru serta melaras satu gantungan jika kedua-duanya '
      'bersentuh.',
      'Guru menyemak dua gantungan, dua ikatan yang tidak terlucut serta gerak mobail apabila dibiarkan.',
      'Murid menunjukkan pembetulan yang dibuat dan mengemas tali tanpa membiarkan simpulan di laluan.'),
 16: ('Guru merujuk BT ms 34–35 untuk mencontohkan perubahan imbangan apabila satu serangga dialih '
      'kedudukan.',
      'Murid memeriksa mobail sendiri di rak rendah dan menanda satu bahagian yang perlu dilaras.',
      'Murid mengubah satu kedudukan atau panjang tali, kemudian membandingkan pergerakan sebelum dan '
      'selepas.',
      'Murid mempamerkan mobail dan menerangkan imbangan serta pergerakan dengan menunjuk bahagian sebenar.',
      'Guru menyemak kestabilan, dua istilah seni dan pembaikan yang dapat dilihat pada mobail.',
      'Murid merekodkan satu kemasan yang berjaya serta satu cadangan rakan.'),
 17: ('Guru merujuk konteks warisan unit BT ms 40–41 dan menunjukkan kesan jalinan rafia pada dua sampel kad '
      'bulat.',
      'Murid menyentuh sampel dan membandingkan jalinan rapat dengan jalinan renggang.',
      'Murid melakar dua hiasan warisan berbentuk bulat dan menanda bidang yang hendak diberi jalinan.',
      'Murid menguji dua susunan rafia pada kad contoh tanpa gam panas dan memilih bahan sesuai.',
      'Guru menyemak dua lakaran, dua contoh jalinan dan sebab memilih bahan untuk hiasan.',
      'Murid menunjuk satu bahagian lakaran yang akan menonjolkan jalinan pilihan.'),
 18: ('Guru merujuk hiasan dan jalinan tema warisan dalam BT ms 42–43 lalu menunjukkan kad bulat prapotong '
      'dan gam sejuk.',
      'Murid menyusun dua keping kad bulat dan menguji susunan jalur hiasan sebelum menampal.',
      'Murid melekatkan lapisan kad bulat untuk menghasilkan hiasan pameran, kemudian menyusun jalur rafia '
      'pada permukaannya.',
      'Murid menekan tepi yang terangkat, membuang lebihan gam dan meletakkannya pada alas pengeringan.',
      'Guru memeriksa dua lapisan tepi bulat, kesan jalinan dan kemasan gam.',
      'Murid menunjukkan satu bahagian corak yang paling jelas dan mengemas bahan.'),
 19: ('Guru membandingkan dua hiasan warisan pada konteks BT ms 42–43 untuk menjelaskan rupa dan jalinan.',
      'Murid memeriksa hiasan sendiri dan memilih satu tempat yang perlu dikemas tanpa mengubah motif utama.',
      'Murid memperbaik tepi atau susunan rafia dan meletakkan hiasan pada pemegang pameran meja.',
      'Murid mengulas karya rakan dengan menunjuk rupa serta jalinan yang kelihatan, kemudian memberi satu '
      'cadangan.',
      'Guru menyemak hiasan, dua istilah seni dan satu pembaikan yang dibuat.',
      'Murid menyatakan sebab mengapa satu pembaikan menonjolkan motifnya.'),
 20: ('Guru menerangkan BT ms 4–5 sebagai projek persembahan gabungan dan menunjukkan contoh pelan galeri '
      'PSV mengikut DSKP ms 35–36.',
      'Murid menanda pintu masuk dan laluan selamat pada pelan serta membandingkan dua susun atur karya.',
      'Murid memilih dua karya awal penggal dan menulis satu kapsyen yang menyatakan tajuk serta teknik bagi '
      'setiap karya.',
      'Murid meletakkan kedua-dua kad karya pada pelan dan berbincang tentang ketinggian serta jarak yang '
      'sesuai.',
      'Guru menyemak satu pelan galeri, laluan yang tidak terhalang dan dua kapsyen yang sepadan dengan '
      'karya.',
      'Murid menunjukkan satu kedudukan karya dan menerangkan mengapa pelawat mudah melihatnya.'),
 21: ('Guru menggunakan BT ms 4–5 sebagai konteks projek persembahan gabungan dan mengingatkan panduan '
      'apresiasi PSV DSKP ms 35–36.',
      'Murid memeriksa karya dan laluan, kemudian mengagih giliran penerangan serta tugas mengemas.',
      'Murid menerangkan satu karya sendiri dengan menunjuk bahagian yang memperlihatkan teknik kepada '
      'pelawat.',
      'Murid mendengar penerangan rakan, memberi satu ulasan khusus, kemudian memulangkan bahan dan mengemas '
      'ruang.',
      'Guru merekod satu penerangan karya, satu ulasan rakan dan semakan ruang pameran yang telah dikemas.',
      'Murid menunjukkan tugas terakhir yang diselesaikan dan menyerahkan senarai semak kumpulan.'),
 22: ('Guru merujuk BT ms 50–51 untuk membezakan koyakan kasar dan halus serta tampalan yang bertindih.',
      'Murid menunjukkan satu bahagian bentuk belon atau latar yang jelas kerana warna berbeza.',
      'Murid membuat dua contoh tampalan menggunakan dua jenis koyakan dan membandingkan ruang yang tertutup '
      'oleh lapisan.',
      'Murid melabel dua sampel dan menunjukkan satu pilihan warna yang paling menonjolkan rupa belon.',
      'Guru menyemak dua sampel, dua istilah seni dan satu perbandingan kontra warna sebenar.',
      'Murid menerangkan pilihan bahan bagi rupa belon menggunakan bukti pada sampel.'),
 23: ('Guru merujuk susun atur belon dan latar BT ms 52–53 serta menunjukkan dua saiz rupa daripada kertas.',
      'Murid menguji kedudukan belon besar dan kecil di hadapan contoh latar.',
      'Murid menyediakan dua lakaran berlabel, kemudian membuat satu percubaan tampalan dua jenis kertas.',
      'Murid menukar bahan atau kedudukan belon pada satu lakaran berdasarkan keputusan ujian tampalan.',
      'Guru menyemak dua lakaran, satu ujian tampalan dan sebab memilih bahan.',
      'Murid menunjukkan perbezaan susun atur yang membantu belon lebih terserlah.'),
 24: ('Guru menunjukkan urutan kolaj BT ms 52–53 mulai latar hingga rupa belon dan penggunaan gam yang '
      'nipis.',
      'Murid memilih dua bahan tampalan yang berbeza dan menyusun bentuk belon sebelum menggunakan gam.',
      'Murid menampal latar, membina rupa belon dengan bahan yang dipilih, kemudian menambah perincian pada '
      'kawasan yang sesuai.',
      'Murid meratakan tepi koyakan yang terangkat dan mengalihkan karya ke ruang pengeringan.',
      'Guru menyemak rupa belon, dua bahan, kontra belon dengan latar dan kemasan gam.',
      'Murid menunjukkan sempadan belon yang paling jelas dan menerangkan satu kaedah kemasan yang '
      'digunakan.')}

_Y3_STAGE_025_033 = {25: ('Guru menunjukkan dua tampalan: satu melekat kemas dan satu bucu terangkat.',
      'Murid mencari satu bahagian pada kolaj sendiri yang perlu dibaiki dan menunjukkan warna yang '
      'membezakan belon daripada langit.',
      'Murid melekatkan semula cebisan yang longgar dan mengemaskan tepi belon.',
      'Murid mempamerkan kolaj dan menerangkan kesan jalinan kain serta kontra warna kepada rakan.',
      'Rakan menunjuk satu bahagian yang menyerlah dan memberi satu cadangan khusus.',
      'Guru menyemak pembaikan yang dibuat dan ketepatan penggunaan istilah kontra dan jalinan.'),
 26: ('Guru menunjukkan kertas dengan lapisan pastel cerah yang ditindih warna gelap.',
      'Murid meramal warna yang akan kelihatan apabila lapisan atas diguris.',
      'Murid menyediakan dua petak warna yang sama supaya kesan gurisan dapat dibandingkan.',
      'Murid menggunakan sisi sempit dan sisi lebar batang tumpul untuk membuat garisan halus dan tebal.',
      'Murid melabel dua sampel dan menunjuk bahagian yang menampakkan warna cerah.',
      'Guru menyemak dua ketebalan dan mendengar satu penerangan tentang kontra.'),
 27: ('Guru menunjukkan kedudukan motif dan lipatan pada contoh Kad Untukmu.',
      'Murid menunjukkan ruang untuk motif merak dan ruang untuk ucapan pada kad kosong.',
      'Murid melakar badan dan ekor merak serta menanda kawasan garisan halus dan tebal.',
      'Murid menguji dua garisan pada cebisan berlapis pastel sebelum memilih susun atur.',
      'Murid menunjukkan lakaran dan menerangkan satu sebab memilih kedudukan merak.',
      'Guru menyemak label pada lakaran dan kedua-dua sampel gurisan.'),
 28: ('Guru menunjukkan cara menindih pastel gelap di atas pastel cerah tanpa mengoyakkan kertas.',
      'Murid menunjukkan arah gurisan dan menanda kedudukan panel pada kad lipat.',
      'Murid mewarna panel dan mengguris motif merak menggunakan batang tumpul.',
      'Murid melekatkan panel pada muka kad dan memastikan kad boleh dilipat tanpa mengganggu ruang ucapan.',
      'Murid menunjukkan motif lengkap serta dua warna yang jelas berbeza.',
      'Guru menguji lipatan kad dan menyemak kekemasan panel yang ditampal.'),
 29: ('Guru mempamerkan contoh kad dengan garisan jelas dan tepi panel yang kemas.',
      'Murid memilih satu bahagian pada kad sendiri yang boleh diperbaik.',
      'Murid membaiki panel yang longgar atau memperjelas satu garisan gurisan.',
      'Murid menambah ucapan ringkas dan bertukar kad dengan rakan untuk ulasan warna dan garisan.',
      'Murid menunjukkan pembaikan dan menyebut bagaimana warna dan garisan menonjolkan motif.',
      'Guru menyemak lipatan dan motif serta merekod dua unsur seni yang diterangkan.'),
 30: ('Guru merenjis cat ke atas dua kertas beralas menggunakan berus gigi bersih dan berus lukisan.',
      'Murid menunjukkan contoh titisan halus dan kasar sebelum mencuba.',
      'Murid membuat dua sampel sambil menukar satu perkara sahaja: jarak berus atau daya renjisan.',
      'Murid membandingkan saiz titisan dan memilih satu corak untuk panel terendak.',
      'Murid melabel dua sampel dan menerangkan perubahan yang diperhatikan.',
      'Guru menyemak kedua-dua sampel dan kaitan antara cara renjisan dengan kesan pada kertas.'),
 31: ('Guru menunjukkan empat petak yang akan menjadi sisi terendak hiasan.',
      'Murid menunjukkan bucu yang akan bertemu apabila rangka dicantum.',
      'Murid menghasilkan dua helaian renjisan dan memilih bahagian yang sesuai dijadikan panel.',
      'Murid menyusun empat rangka prapotong dan menanda bucu cantuman pada pelan.',
      'Murid menerangkan bagaimana corak pada dua sisi bersebelahan akan kelihatan.',
      'Guru menyemak dua helaian dan pelan empat panel sebelum kerja cantuman.'),
 32: ('Guru menunjukkan cara melekatkan kertas renjisan yang telah kering pada satu rangka.',
      'Murid menyusun empat panel dan menunjukkan pasangan bucu yang sepadan.',
      'Murid menampal kertas pada setiap rangka tanpa menutup bahagian cantuman.',
      'Murid mencantum panel dengan gam sejuk sambil memastikan semua sisi tegak.',
      'Murid meletakkan model pada meja rata dan menunjukkan panel yang berjajar.',
      'Guru menyemak empat panel, kemasan renjisan dan kestabilan model tanpa api atau sambungan elektrik.'),
 33: ('Guru menunjukkan terendak hiasan dan membandingkan bucu yang rata dengan bucu yang terangkat.',
      'Murid menanda satu sambungan yang perlu dibaiki pada model sendiri.',
      'Murid membetulkan sambungan longgar dan memastikan empat panel dapat berdiri kemas.',
      'Murid mempamerkan terendak tanpa api dan menerangkan satu kesan jalinan renjisan kepada rakan.',
      'Rakan memilih satu panel dan menyatakan apa yang membuat coraknya menarik.',
      'Guru menyemak pembaikan, kestabilan dan penerangan murid tentang jalinan.')}

_Y3_STAGE_034_042 = {34: ('Guru menunjukkan perbezaan cara menggerakkan boneka sarung, batang dan tali daripada contoh BT ms '
      '74–75.',
      'Murid menunjuk bahagian yang digerakkan pada dua jenis boneka dan meneka bahan yang sesuai untuk '
      'badannya.',
      'Murid melakar dua watak dan meletakkan felt serta benang di sebelah lakaran untuk membandingkan '
      'jalinan.',
      'Murid menguji satu lengan model dengan dua panjang tali pendek di atas meja dan mencatat kedudukan '
      'yang seimbang.',
      'Murid menerangkan pilihan watak dan menunjukkan satu kesan panjang tali terhadap imbangan.',
      'Guru menyemak dua lakaran, dua sampel jalinan dan satu penerangan lisan.'),
 35: ('Guru menunjukkan cara sambungan bergerak pada model badan gulungan tisu yang telah ditebuk.',
      'Murid menanda titik yang sesuai untuk tangan dan kaki pada lakaran sendiri.',
      'Murid menguji sambungan pita dan ikatan pada dua contoh pratebuk.',
      'Murid menambah label badan, tangan dan kaki pada pelan serta memilih jalinan felt atau benang.',
      'Murid menerangkan satu sebab memilih bahan atau sambungan yang diuji.',
      'Guru menyemak tiga label, kedua-dua ujian sambungan dan alasan pilihan media.'),
 36: ('Guru menunjukkan model boneka dengan badan pratebuk dan penggerak pendek daripada penyedut minuman.',
      'Murid mencantum tali pendek pada satu komponen latihan dengan bimbingan sebelum menyambung boneka.',
      'Murid memasang anggota bertali pada badan pratebuk dan menampal felt yang telah dipotong.',
      'Murid menyambung tali pada penggerak dan mencuba satu gerakan anggota di atas meja.',
      'Murid menunjukkan dua ikatan dan satu anggota yang dapat bergerak.',
      'Guru menyemak kestabilan cantuman dan penggunaan tali pendek jauh daripada muka dan leher.'),
 37: ('Guru membandingkan satu ikatan longgar dengan ikatan kemas pada contoh boneka.',
      'Murid mengesan satu bahagian untuk dibaiki pada boneka sendiri sebelum latihan gerak.',
      'Murid mengemas sambungan atau tampalan felt dan menguji semula satu pergerakan pendek.',
      'Murid menunjukkan gerakan watak kepada rakan dan menerima satu ulasan khusus tentang bentuk atau '
      'jalinan.',
      'Murid menerangkan dua unsur seni dan menunjukkan satu bahagian yang dibaiki.',
      'Guru mencatat satu gerakan yang jelas, ulasan murid dan perubahan yang dibuat.'),
 38: ('Guru menunjukkan dua motif kelarai daripada contoh BT dan menjejak unit corak yang berulang.',
      'Murid menunjukkan persilangan jalur dan membezakan arah sisipan pada dua contoh.',
      'Murid mencuba dua susunan selang-seli jalur kertas pada grid ringkas.',
      'Murid menanda bahagian yang berulang dan membandingkan dua sampel dengan motif contoh.',
      'Murid menunjuk satu ulangan dan menerangkan bagaimana sisipan berubah antara baris.',
      'Guru menyemak dua sampel serta ketepatan penggunaan istilah jalinan dan ulangan.'),
 39: ('Guru menunjukkan beza kertas dasar berselit dengan jalur sisipan dan membimbing baris pertama pada '
      'grid.',
      'Murid meletakkan dua warna di atas grid dan menunjuk jalur yang perlu bermula di bawah.',
      'Murid menyisip jalur atas-bawah pada kertas dasar yang sudah diselit atau dipotong dengan bimbingan.',
      'Murid merapatkan jalur secara beransur-ansur dan mengekalkan urutan pilihan supaya corak tidak '
      'berubah di tengah.',
      'Murid menunjukkan ulangan corak dan menanda satu tempat yang perlu dibetulkan.',
      'Guru menyemak sisipan, dua warna jelas dan urutan corak pada alas mangkuk kertas.'),
 40: ('Guru menunjukkan cara merapatkan satu jalur longgar tanpa menarik semua anyaman.',
      'Murid memilih satu bahagian pada alas sendiri yang perlu dibaiki sebelum ditampal pada tapak.',
      'Murid mengemas jalur dan melekatkan alas pada tapak kertas warna yang sesuai.',
      'Murid menerangkan corak kelarai dan jalinan kepada rakan lalu mendapatkan satu cadangan kemasan.',
      'Murid menunjukkan pembaikan, satu unit corak dan satu contoh jalinan pada hasil sendiri.',
      'Guru menyemak tapak, pembaikan yang dibuat dan penggunaan dua istilah seni.'),
 41: ('Guru membezakan projek persembahan gabungan dalam BT ms 48–49 dengan galeri Seni Visual berasaskan '
      'DSKP ms 35–36.',
      'Murid memilih tema berdasarkan dua karya Unit 6–10 yang menampilkan teknik berbeza.',
      'Murid melakar kedudukan karya pada pelan meja dan memastikan laluan pengunjung tidak dihalang.',
      'Murid menyediakan dua kapsyen dengan tajuk karya dan teknik yang sepadan.',
      'Rakan menjejak laluan pada pelan sambil menyemak satu kapsyen berdasarkan karya.',
      'Guru menyemak satu pelan, dua kapsyen dan satu pembetulan hasil maklum balas.'),
 42: ('Guru mengingatkan beza projek persembahan gabungan BT ms 48–49 dan galeri Seni Visual DSKP ms 35–36, '
      'lalu menyemak kedudukan karya.',
      'Murid membahagikan tugas penyambut, penerang dan penjaga bahan sebelum pameran.',
      'Murid menerangkan satu teknik dan dua unsur seni apabila rakan berhenti di depan karya.',
      'Murid memberikan satu ulasan khusus pada karya lain dan mengemas bahan mengikut senarai semak galeri.',
      'Murid menyatakan satu perubahan yang akan memperbaik pameran seterusnya.',
      'Guru menyemak penerangan lisan, ulasan rakan dan ruang yang telah dikemaskan.')}

_Y4_STAGE_001_008 = {1: ('Guru merujuk BT ms 6–7 untuk menunjukkan pertindihan warna dan bahagian hadapan, tengah serta belakang '
     'pada contoh senja.',
     'Murid menunjuk dua kawasan dengan ton berbeza dan menyatakan bahagian yang kelihatan lebih jauh.',
     'Murid menyediakan dua petak kertas sama lembap dan mencuba cat air cair dan lebih pekat menggunakan '
     'berus yang sama.',
     'Murid melabel dua kesan peralihan dan membandingkan hasil tanpa menukar jenis kertas.',
     'Murid menunjuk satu tempat dua warna bertemu dan menerangkan kesan pada langit.',
     'Guru menyemak dua sampel dan penggunaan istilah ton serta ruang.'),
 2: ('Guru menunjukkan cara menyusun tiga lapisan ruang pada lakaran Senja Nan Indah berpandukan BT ms 8–9.',
     'Murid menunjukkan bahagian untuk langit, bentuk tengah dan siluet hadapan pada lakaran contoh.',
     'Murid membuat satu lakaran sendiri dan melabel hadapan, tengah serta belakang.',
     'Murid membandingkan dua percubaan sapuan span dan berus pada cebisan lembap, kemudian memilih cara '
     'mewarna langit.',
     'Murid menerangkan bagaimana pilihan sapuan menyokong suasana senja dalam lakaran.',
     'Guru menyemak tiga label, dua sampel percubaan dan satu alasan pemilihan.'),
 4: ('Guru menunjukkan perbezaan antara latar yang beralih ton dengan bahagian yang kehilangan bentuk akibat '
     'terlalu basah.',
     'Murid memilih satu kawasan pada catan sendiri yang boleh dikemas selepas cat kering.',
     'Murid menambah baik satu siluet atau ton tanpa merosakkan peralihan warna latar.',
     'Murid mempamerkan catan dan menerangkan kepada rakan bagaimana warna dan ruang menunjukkan suasana '
     'senja.',
     'Rakan memberi satu ulasan yang menyebut bahagian tertentu pada karya.',
     'Guru menyemak satu pembaikan pada karya dan penggunaan dua istilah seni semasa apresiasi.'),
 5: ('Guru menunjukkan contoh mozek pada BT ms 14–15 dan menjejak rupa yang terhasil daripada kepingan '
     'kecil.',
     'Murid membandingkan contoh dengan jarak kepingan rapat dan longgar serta menunjukkan jalinan yang '
     'terhasil.',
     'Murid menyusun dua corak tanpa gam pada kad: satu berpusat dan satu melingkar.',
     'Murid mengubah jarak kepingan dan memilih susunan yang masih menampakkan rupa kek cawan.',
     'Murid menunjukkan dua percubaan dan menerangkan bagaimana jarak mengubah rupa atau jalinan.',
     'Guru mencatat dua istilah seni yang digunakan dengan tepat pada sampel.'),
 6: ('Guru menunjukkan teknik menggulung jalur kertas dengan alat tumpul seperti aktiviti BT ms 16–17.',
     'Murid meramal jenis gulungan yang dapat mengisi ruang kecil dan ruang besar.',
     'Murid melakar kek cawan dan menanda bahagian mangkuk, isi dan hiasan.',
     'Murid menguji gulungan rapat dan longgar daripada dua jenis jalur kertas pada kad kecil.',
     'Murid menerangkan gulungan pilihan bagi dua ruang pada lakaran.',
     'Guru menyemak lakaran berlabel, dua gulungan dan satu sebab pemilihan bahan.'),
 7: ('Guru menunjukkan susunan rangka batang aiskrim prapotong dan kedudukan gulungan kertas pada contoh '
     'mozek.',
     'Murid menyusun rangka di atas kad tanpa gam dan memastikan sempadan kek cawan jelas.',
     'Murid menampal rangka dan mengisi bentuk dengan gulungan kertas secara bersebelahan.',
     'Murid menambah satu hiasan yang tidak menutup sempadan dan membetulkan gulungan yang longgar.',
     'Murid menunjukkan bentuk utama, dua warna dan satu bahagian jalinan mozek.',
     'Guru menyemak kekemasan cantuman, kejelasan bentuk dan penggunaan gam yang terkawal.'),
 8: ('Guru menunjukkan dua contoh gulungan: terpaut kemas dan terangkat pada hujung.',
     'Murid mencari satu bahagian mozek sendiri yang boleh diperbaik sebelum dipamer.',
     'Murid mengukuhkan gulungan yang longgar dan menambah baik ruang yang menutup rupa kek cawan.',
     'Murid membandingkan karya sendiri dengan satu karya rakan menggunakan istilah jalinan dan kontra '
     'warna.',
     'Murid menunjukkan sebelum dan selepas pembaikan serta menyampaikan satu ulasan khusus kepada rakan.',
     'Guru menilai satu pembaikan, kejelasan rupa dan dua istilah seni yang diterangkan.')}

_Y4_STAGE_009_016 = {9: ('Guru menunjukkan motif stensil BT ms 22–23 dan menerangkan beza rupa bercat dengan ruang yang tidak '
     'dicat.',
     'Murid menunjuk rupa positif dan negatif pada dua cetakan contoh.',
     'Murid mengecap dua motif pada cebisan kain yang dialas sambil mengawal cat pada span.',
     'Murid membandingkan tepi cetakan dan memilih motif yang kekal jelas pada kain.',
     'Murid menerangkan satu perbezaan rupa bagi setiap sampel.',
     'Guru menyemak dua cetakan dan ketepatan istilah rupa positif dan negatif.'),
 10: ('Guru menunjukkan bagaimana motif berulang dapat disusun mengikut baris atau secara selang-seli.',
      'Murid menanda kedudukan motif pada dua lakaran kecil sebelum menyentuh kain.',
      'Murid mencuba dua susun atur pada cebisan kain dengan cat nipis dan alas yang disediakan.',
      'Murid memilih satu susunan dan menanda tempat mula pada kemeja-T terpakai bersih.',
      'Murid menunjukkan satu sebab memilih jarak motif dan satu cara mengelakkan warna melimpah.',
      'Guru menyemak pelan susunan, dua percubaan dan ketepatan cara mengecap.'),
 11: ('Guru menunjukkan cara menetapkan kedudukan stensil pada kain yang dialas mengikut pelan sesi '
      'sebelumnya.',
      'Murid menunjukkan titik mula dan jarak yang akan dikekalkan untuk ulangan motif.',
      'Murid mengecap motif pada kemeja-T dengan span yang tidak terlalu basah dan mengalihkan stensil '
      'secara menegak.',
      'Murid mengulang motif, memeriksa tepi cetakan dan mengeringkan kain sebelum menanda bahagian yang '
      'akan disediakan guru.',
      'Murid menerangkan satu cara mengekalkan corak berulang serta memilih satu cetakan yang paling jelas.',
      'Guru menyemak ulangan motif, kekemasan tepi dan penggunaan cat yang terkawal.'),
 12: ('Guru merujuk BT ms 26–27 dan menunjukkan contoh beg dengan bahagian kain yang sudah disediakan untuk '
      'ikatan.',
      'Murid menunjukkan bahagian tapak dan bukaan pada kemeja-T bercorak sebelum memasang beg.',
      'Murid mengikat jalur kain yang telah dipotong guru dan memasukkan pengukuh kad yang sesuai.',
      'Murid menguji beg dengan bahan ringan, membetulkan satu ikatan jika perlu dan mempamerkan kesan '
      'stensilan.',
      'Rakan menyatakan satu ulasan tentang rupa dan ulangan corak pada beg.',
      'Guru menyemak satu pembaikan, kekemasan beg dan penerangan dua unsur seni.'),
 13: ('Guru menunjukkan contoh asemblaj bunga matahari daripada BT ms 34–35 dan membezakan hiasan dengan '
      'arca berfungsi.',
      'Murid menunjuk bentuk bahagian tengah dan bahagian yang menghasilkan imbangan kelopak.',
      'Murid menyusun penutup botol bersih mengelilingi mangkuk tanpa gam dalam dua susunan berbeza.',
      'Murid melakar susunan pilihan dengan bahagian tengah, tangkai dan daun bertanda.',
      'Murid membandingkan dua susunan dan menerangkan pilihan melalui bentuk atau imbangan.',
      'Guru menyemak dua percubaan, satu lakaran dan penggunaan dua istilah seni yang sepadan.'),
 14: ('Guru menunjukkan bagaimana cakera kad dan mangkuk plastik membentuk bahagian tengah bunga BT ms '
      '36–37.',
      'Murid meneka susunan penutup botol yang memberi ruang sama di sekeliling cakera.',
      'Murid menguji dua corak kelopak dan memeriksa jarak antara kelopak tanpa menggunakan gam.',
      'Murid memadankan satu susunan dengan bahan pusat yang sesuai dan menanda kedudukan kelopak pada '
      'lakaran.',
      'Murid menunjukkan pelan berlabel dan menyatakan satu sebab memilih susunan itu.',
      'Guru menyemak dua pola percubaan, pilihan bahan dan imbangan susunan.'),
 15: ('Guru menunjukkan contoh cantuman kepala bunga dengan penutup botol prabersih dan gam tidak panas.',
      'Murid menyusun kelopak mengikut tanda panduan pada cakera sebelum melekat.',
      'Murid mencantum pusat dan kelopak satu demi satu supaya penutup botol tidak bertindih dan bentuk '
      'kekal jelas.',
      'Murid menekan sambungan dengan lembut dan membaiki kelopak longgar sebelum meletakkan karya di tempat '
      'kering.',
      'Murid menunjukkan pusat bunga, imbangan kelopak dan satu sambungan yang diperiksa.',
      'Guru menyemak kekemasan dan kestabilan cantuman kepala bunga untuk sesi berikut.'),
 16: ('Guru menunjukkan bagaimana kepala bunga prasiap, tangkai gulungan tisu dan tapak berisi pemberat '
      'tertutup dibentuk sebagai asemblaj.',
      'Murid menentukan kedudukan daun dan menguji tapak kosong di atas meja rata.',
      'Murid menyambungkan kepala pada tangkai dan melekatkan daun daripada bahan bersih yang disediakan.',
      'Murid meletakkan tangkai pada tapak yang disediakan guru, menguji kestabilan dan membaiki satu '
      'sambungan yang longgar.',
      'Murid menunjukkan kawasan yang diperbaik dan menerangkan bentuk serta imbangan karya.',
      'Guru menyemak kestabilan tapak, kekemasan cantuman dan penggunaan dua istilah seni.')}

_Y4_STAGE_017_024 = {17: ('Guru menunjukkan model hiasan dan acuan cawan serta piring daripada tema BT ms 46–47.',
      'Murid menunjuk perbezaan bentuk acuan dan bahagian yang perlu kekal rata pada meja.',
      'Murid mencuba tampalan jalur bertindih pada dua sampel acuan yang dialas.',
      'Murid melakar cawan dan piring, lalu menanda kedudukan pemegang dan tapak.',
      'Murid membandingkan dua kesan tampalan serta menerangkan satu pilihan bentuk hiasan.',
      'Guru menyemak dua percubaan dan penggunaan istilah bentuk serta imbangan.'),
 18: ('Guru merujuk BT ms 48–49 dan menunjukkan cara meratakan lapisan kertas pada acuan plastik yang '
      'disediakan.',
      'Murid menunjukkan kedudukan sambungan yang perlu ditindih supaya tiada celah.',
      'Murid menampal beberapa lapis jalur kertas pada acuan cawan dan piring dengan gam tidak toksik.',
      'Murid meratakan bahagian bertindih, melabel hasil dan meletakkannya di ruang pengeringan.',
      'Murid menunjukkan satu tempat yang telah diratakan dan menerangkan sebab menggunakan beberapa '
      'lapisan.',
      'Guru menyemak kedua-dua acuan, kekemasan permukaan dan cara menyusun bahan untuk kering.'),
 19: ('Guru menunjukkan cara menanggalkan model yang benar-benar kering untuk mengelakkan tepi terkoyak.',
      'Murid memilih satu bahagian cawan atau piring untuk dibaiki sebelum mewarna.',
      'Murid mengemas tepi dan melekatkan pemegang pada model cawan dengan bantuan jika perlu.',
      'Murid mewarnakan set dan mempamerkannya sebagai hiasan, bukan untuk makanan atau minuman.',
      'Murid membandingkan bentuk dan imbangan karya sendiri dengan satu karya rakan.',
      'Guru menyemak satu pembaikan, kestabilan model dan dua istilah seni yang digunakan.'),
 20: ('Guru membezakan projek gabungan seni visual dan muzikal BT ms 4–5 dengan galeri Seni Visual untuk '
      'sesi ini.',
      'Murid memilih tiga karya daripada Unit 1–5 dan menamakan media atau teknik masing-masing.',
      'Murid melakar pelan galeri dengan laluan lapang serta membahagikan peranan kumpulan.',
      'Murid menyediakan dua kapsyen yang sepadan dan poster promosi ringkas dengan lokasi pameran.',
      'Rakan menyemak bahawa kapsyen merujuk karya yang betul dan laluan jelas pada pelan.',
      'Guru menyemak tiga pilihan karya, dua kapsyen dan satu pelan berserta poster ringkas.'),
 21: ('Guru mengulas langkah pengendalian galeri daripada projek gabungan BT ms 4–5 dan menekankan '
      'keselamatan karya.',
      'Murid menetapkan kedudukan tiga karya serta membahagikan tugas pembentang dan penjaga alat.',
      'Murid menyambut pengunjung, menerangkan teknik bagi satu karya sendiri dan memberi satu ulasan khusus '
      'kepada rakan.',
      'Murid mengemas karya dan memulangkan peralatan mengikut senarai semak kumpulan.',
      'Murid menunjukkan ruang pameran yang telah dibersihkan dan menyebut satu tindakan yang menjaga karya.',
      'Guru menyemak tiga karya dipamer dengan selamat, satu ulasan dan senarai semak pemulangan.'),
 22: ('Guru menunjukkan dua komposisi poster larian daripada contoh BT ms 56–57 dan mengenal tajuk yang '
      'mudah dibaca.',
      'Murid menunjuk perbezaan saiz tajuk, ruang kosong dan kedudukan gambar larian.',
      'Murid menyusun dua reka letak menggunakan keratan contoh sebelum menampal.',
      'Murid melihat kedua-dua susunan dari jarak yang sama dan memilih tajuk yang paling mudah dibaca.',
      'Murid menerangkan pilihan menggunakan istilah ruang dan penegasan.',
      'Guru menyemak dua susunan dan dua istilah visual yang digunakan.'),
 23: ('Guru menunjukkan cara melorek ton arang pada kertas latihan tanpa meniup habuk dan merujuk susun atur '
      'BT ms 58–59.',
      'Murid menanda kawasan yang perlu dibiarkan lapang untuk maklumat acara.',
      'Murid melakar dua reka letak dan mewarna tajuk pada pilihan yang lebih jelas.',
      'Murid menguji satu peralihan ton pada cebisan beralas lalu memilih dua imej yang sesuai dengan tema.',
      'Murid menunjukkan lokasi tajuk, latar dan imej serta menerangkan satu sebab pilihan.',
      'Guru menyemak dua lakaran, tajuk berwarna dan satu ujian ton yang terkawal.'),
 24: ('Guru menunjukkan urutan kerja poster: tajuk, latar berton, montaj imej dan maklumat acara.',
      'Murid menguji kedudukan dua imej untuk memastikan tajuk dan maklumat tidak terlindung.',
      'Murid menyiapkan tajuk dan melorek latar dengan ton arang terkawal di atas alas.',
      'Murid menampal sekurang-kurangnya dua imej larian dan menulis maklumat acara yang diberi.',
      'Murid menunjukkan tajuk dari jarak bacaan serta lokasi imej dan maklumat.',
      'Guru menyemak tajuk, ton, dua imej dan keterbacaan maklumat acara.')}

_Y4_STAGE_025_032 = {25: ('Guru menunjukkan poster dengan kapsyen yang terlindung dan poster dengan ruang yang jelas.',
      'Murid memilih satu bahagian poster sendiri untuk diperbaik sebelum dipamerkan.',
      'Murid membetulkan tepi montaj, kedudukan tajuk atau ruang maklumat acara.',
      'Murid mempamerkan poster dan menerangkan bagaimana tajuk dan imej menyampaikan mesej hidup aktif.',
      'Rakan memberi satu ulasan khusus tentang ruang atau penegasan pada poster.',
      'Guru menyemak satu pembaikan dan mendengar dua istilah seni serta satu mesej poster.'),
 26: ('Guru menunjukkan cetakan timbul BT ms 64–65 dan meminta murid meneka bahan yang menghasilkan setiap '
      'jalinan.',
      'Murid memadankan kad busa dan tali atau daun dengan kesan cetakan yang kelihatan.',
      'Murid menyediakan dua blok kecil daripada bahan yang dipilih dan menyapu cat nipis.',
      'Murid mencetak kedua-dua sampel dengan tekanan serupa supaya kesan bahan dapat dibandingkan.',
      'Murid melabel dua sampel dan menerangkan satu kesan bahan pada rupa yang dicetak.',
      'Guru menyemak dua blok, dua contoh jalinan dan satu pemerhatian yang tepat.'),
 27: ('Guru mengaitkan lakaran hidupan laut dalam BT ms 66–67 dengan kedudukan bahan timbul pada blok '
      'kolograf.',
      'Murid menunjukkan bahagian bertekstur yang akan dicetak sebagai ikan atau rumpai laut.',
      'Murid melakar komposisi hidupan laut dan menanda kawasan bagi dua jalinan.',
      'Murid mencantum kad busa prapotong dan tali pada kad keras sambil memastikan tiada bahan longgar.',
      'Murid menunjukkan bagaimana susun atur blok sepadan dengan bahagian pada lakaran.',
      'Guru menyemak label, dua bahan timbul dan kestabilan cantuman sebelum mencetak.'),
 28: ('Guru menunjukkan cara menyapu cat nipis dan merata pada blok timbul menggunakan penggelek span.',
      'Murid menguji tekanan pada sampel kecil dengan sudu tumpul tanpa menggerakkan kertas.',
      'Murid meletakkan kertas pada blok bercat dan menggosok bahagian belakang dengan tekanan sekata.',
      'Murid mengangkat kertas dari satu bucu dan menilai rupa serta dua kesan jalinan.',
      'Murid menunjukkan bahagian yang menerima cat sekata dan satu tempat yang boleh diperbaik.',
      'Guru menyemak satu cetakan lengkap, dua jalinan dan kawalan tekanan.'),
 29: ('Guru membandingkan dua cetakan yang berbeza dari segi ketepatan rupa dan ketebalan warna.',
      'Murid memilih satu hasil dan menanda satu bahagian yang sesuai untuk dikemas.',
      'Murid mengemas tepi dan menyediakan ruang pamer tanpa menutup hasil cetakan.',
      'Murid menerangkan kesan kad busa dan tali serta menerima satu ulasan tentang tekanan.',
      'Murid menunjuk dua jalinan bercetak dan menyatakan satu perubahan jika mencetak semula.',
      'Guru menyemak kemasan dan alasan pembaikan yang berkaitan dengan hasil cetakan.'),
 30: ('Guru menunjukkan dua corak pualaman daripada tema BT ms 72–73 dan membezakan kesan warna serta '
      'garisan.',
      'Murid memilih dua gabungan warna yang memberi perbezaan jelas pada latar cerah.',
      'Murid mencuba dua cara menggerakkan warna dengan batang tumpul pada dulang yang disediakan guru.',
      'Murid menekap cebisan kertas, melabel dua percubaan dan membandingkan kesan corak.',
      'Murid menunjukkan satu contoh kontra dan satu kesan garisan daripada ujian sendiri.',
      'Guru menyemak dua corak serta ketepatan penerangan warna dan garisan.'),
 31: ('Guru merujuk BT ms 74–75 dan menunjukkan cara menitis dua warna di atas medium pualaman yang selamat.',
      'Murid melakar kedudukan corak pada dua pilihan panel dan memilih warna yang sesuai.',
      'Murid menyerakkan dua warna menggunakan batang tumpul tanpa mengacaunya hingga sebati.',
      'Murid menekap kertas dan membanding pilihan panel selepas mengangkat cetakan pertama.',
      'Murid menunjukkan satu keputusan komposisi serta sebab memilih gabungan warna.',
      'Guru menyemak lakaran, cetakan ujian dan alasan pemilihan warna.'),
 32: ('Guru menunjukkan cara memindahkan corak dari dulang ke panel dan mengasingkan lebihan medium dengan '
      'alat tumpul.',
      'Murid menentukan bahagian panel yang akan menjadi corak utama pada pemegang telefon hiasan.',
      'Murid menghasilkan panel pualaman dengan dua warna dan menekap permukaan tanpa menggeser kertas.',
      'Murid meratakan sisa medium, melabel panel dan menyimpannya untuk pengeringan sebelum pembinaan.',
      'Murid menunjukkan corak yang kekal jelas dan menerangkan satu cara mengelakkan comot.',
      'Guru menyemak panel yang lengkap, kontra warna dan keadaan panel untuk dikeringkan.')}

_Y4_STAGE_033_042 = {33: ('Guru menunjukkan urutan melipat panel pualaman dan menanda bahagian muka, tapak serta sokongan '
      'belakang.',
      'Murid menyusun telinga dan tapak arnab pada panel tanpa gam supaya corak utama tidak terlindung.',
      'Murid melipat, menampal bahagian prapotong dan memasang sokongan belakang daripada reben.',
      'Murid meletakkan model telefon kadbod yang ringan, membetulkan bahagian longgar dan memeriksa '
      'kestabilan.',
      'Murid menunjukkan satu pembaikan serta menerangkan garisan dan kontra pada panel.',
      'Guru menyemak kemasan dan kestabilan dengan model kadbod sahaja, bukan telefon sebenar.'),
 34: ('Guru menunjukkan diorama BT ms 84–85 dan membezakan objek di ruang hadapan, tengah dan belakang.',
      'Murid meletakkan dua model pada jarak berbeza dan menerangkan mana yang kelihatan lebih dekat.',
      'Murid melakar dua susunan bandar dengan tiga ruang berlabel.',
      'Murid menguji dua miniatur kadbod pada pelan lalu memilih susunan yang menjadikan kedalaman lebih '
      'jelas.',
      'Murid menunjukkan kedudukan satu objek yang diubah antara pelan dan memberi sebab.',
      'Guru menyemak dua lakaran dan penggunaan istilah bagi ketiga-tiga ruang.'),
 35: ('Guru menunjukkan cara menyiapkan latar kotak dan meneroka dua teknik bagi miniatur BT ms 86–87.',
      'Murid memilih lokasi kenderaan dan tumbuhan sebelum mencantum komponen.',
      'Murid menghias latar serta membentuk satu kenderaan menggunakan lipatan dan satu tumbuhan melalui '
      'cantuman.',
      'Murid meletakkan model tanpa gam, mencuba aturan kedua dan melabel kedua-dua miniatur.',
      'Murid menunjukkan dua teknik dan menerangkan kedudukan yang dipilih.',
      'Guru menyemak latar, dua miniatur berlabel dan satu percubaan susunan.'),
 36: ('Guru menunjukkan tiga kedudukan objek pada diorama yang memberi kesan kedalaman.',
      'Murid menunjuk tempat bagi tiga miniatur dan menyemak objek di hadapan tidak menutup semua latar.',
      'Murid menyusun bangunan, tumbuhan dan kenderaan pada ruang yang dirancang.',
      'Murid menampal sekurang-kurangnya tiga objek, menekan tapak dengan lembut dan menguji cantuman di '
      'meja rata.',
      'Murid menunjukkan kedudukan hadapan, tengah dan belakang pada hasil sendiri.',
      'Guru menyemak latar, tiga miniatur dan kestabilan selepas cantuman kering.'),
 37: ('Guru menunjukkan satu contoh cantuman kemas dan satu objek diorama yang mudah teralih.',
      'Murid mengenal pasti satu bahagian diorama sendiri untuk dibaiki sebelum dipamerkan.',
      'Murid mengemas satu cantuman dan meletakkan karya supaya semua lapis ruang boleh dilihat.',
      'Murid menerangkan bentuk dan ruang diorama kepada rakan serta mendapat satu cadangan khusus.',
      'Murid menunjukkan pembaikan yang dibuat dan mengaitkannya dengan satu cadangan.',
      'Guru menyemak kestabilan karya dan penggunaan dua istilah seni dengan tepat.'),
 38: ('Guru menunjukkan contoh ukiran dan mengenal pasti bahagian ukiran timbul yang lebih tinggi daripada '
      'latar.',
      'Murid memadankan kad ciri dengan gambar ukiran timbul dan menunjukkan beza daripada dua jenis lain.',
      'Murid melakar motif bunga kemboja dan menanda garisan luar pada sabun dengan pen tanpa dakwat.',
      'Murid menguji dua alur cetek pada cebisan sabun menggunakan hujung sudu tumpul, jauh daripada tangan '
      'penyokong.',
      'Murid menunjukkan kesan jalinan bagi dua alur serta menerangkan cara mengekalkan motif tinggi.',
      'Guru menyemak dua ciri ukiran, lakaran dan dua sampel dengan teknik selamat.'),
 39: ('Guru menunjukkan garis luar kemboja pada sabun dan cara menggunakan sudu tumpul untuk membentuk latar '
      'cetek.',
      'Murid memilih satu lakaran dan menunjukkan kawasan latar yang perlu direndahkan, bukan kelopak.',
      'Murid membentuk alur cetek di sekeliling motif dan berhenti jika sabun terlalu keras untuk alat '
      'tumpul.',
      'Murid membersihkan sisa dengan berus lembut, menyemak kelopak kekal tinggi dan menghias dengan kain '
      'net serta reben.',
      'Murid menunjukkan beza antara latar dan motif pada karya yang telah dibersihkan.',
      'Guru menyemak motif timbul, kemasan serta penggunaan alat tumpul di bawah pengawasan.'),
 40: ('Guru mempamerkan contoh motif bunga kemboja dan menunjukkan satu kawasan yang boleh dikemas tanpa '
      'merosakkan bentuk.',
      'Murid memilih satu alur cetek atau bahagian balutan untuk ditambah baik.',
      'Murid membaiki kawasan terpilih, membersihkan sisa dengan berus dan membalut hasil dengan kemas.',
      'Murid mempamerkan karya, menerangkan jalinan dan penegasan serta mengaitkan motif flora dengan hiasan '
      'tradisional.',
      'Rakan memberikan satu ulasan berdasarkan bahagian yang diperbaik.',
      'Guru menyemak satu pembaikan dan mendengar penerangan dua istilah seni serta kaitan dengan hiasan.'),
 41: ('Guru membezakan projek gabungan Seni Visual dan Muzik BT ms 54–55 dengan tugas galeri Seni Visual '
      'pada sesi ini.',
      'Murid memilih tiga karya Unit 6–10 yang sesuai dipamer dan menentukan tema kumpulan.',
      'Murid melakar pelan yang memisahkan ruang berjalan daripada ruang mempamer karya.',
      'Murid menyediakan dua kapsyen karya dan poster ringkas yang menyatakan lokasi pameran.',
      'Rakan menyemak pelan dan memadankan kapsyen dengan hasil karya yang tepat.',
      'Guru menyemak tiga karya, dua kapsyen dan pelan dengan poster ringkas.'),
 42: ('Guru mengingatkan langkah keselamatan pameran daripada projek gabungan BT ms 54–55 dan menyemak '
      'pembahagian peranan.',
      'Murid menetapkan lokasi tiga karya dan memastikan laluan pengunjung lapang sebelum pameran dibuka.',
      'Murid menerangkan satu teknik karya sendiri dan memberi ulasan khusus menggunakan bahasa seni pada '
      'karya rakan.',
      'Murid menyimpan karya dan mengemas ruang berdasarkan senarai semak pemulangan alatan.',
      'Murid menunjukkan ruang yang telah dikemaskan serta menyatakan satu penambahbaikan pameran.',
      'Guru mencatat tiga karya dipamer dengan selamat, satu ulasan lisan dan senarai semak yang lengkap.')}

_Y5_STAGE_001_008 = {1: ('Guru merujuk contoh BT ms 6–9 dan menunjukkan garisan kontur serta garisan pada sayap angsa.',
     'Murid menjejak dua jenis garisan dengan jari pada contoh dan meramal kesannya pada rupa angsa.',
     'Murid menghasilkan dua petak capan dengan span dan putik kapas menggunakan warna yang sama.',
     'Murid melakar angsa dan mencuba dua jenis garisan pada kontur atau sayap tanpa menutup rupa utama.',
     'Murid melabel petak capan dan menyatakan sebab memilih satu jalinan untuk latar.',
     'Guru menyemak dua sampel, dua garisan dan ketepatan istilah garisan serta jalinan.'),
 2: ('Guru menunjukkan bagaimana kedudukan badan angsa dan ruang latar mengubah imbangan lakaran.',
     'Murid meletakkan kad rupa angsa pada dua kedudukan dan menunjuk ruang untuk capan.',
     'Murid melakar dua susunan ringkas dan membuat dua ujian capan pada cebisan kertas.',
     'Murid memilih satu lakaran, menanda badan, sayap serta latar dan menunjukkan tempat kedua-dua jalinan.',
     'Rakan membaca label dan menyemak sama ada ruang capan tidak menutup rupa angsa.',
     'Guru menyemak lakaran pilihan, dua sampel dan satu sebab memilih gabungan media.'),
 3: ('Guru menunjukkan urutan daripada lakaran kontur ke capan latar berpandukan BT ms 10–11.',
     'Murid menguji sapuan cat nipis pada satu cap sebelum menggunakannya di tepi karya.',
     'Murid melakar angsa dengan kontur yang jelas dan menambah garisan sayap pada kawasan badan.',
     'Murid membuat capan menggunakan span dan putik kapas di dua bahagian latar tanpa menutup angsa.',
     'Murid menunjukkan satu contoh daripada setiap alat cap dan menerangkan kesan pada latar.',
     'Guru menilai rupa angsa, dua capan berbeza dan kawalan penggunaan alatan.'),
 4: ('Guru merujuk BT ms 12–13 dan menunjukkan contoh bingkai yang tidak menutup bahagian karya utama.',
     'Murid memilih satu kawasan garisan atau capan untuk diperbaik sebelum karya dibingkaikan.',
     'Murid memperkemas corak bulu atau latar dan memasang bingkai kad yang disediakan.',
     'Murid mempamerkan karya dan menerangkan kesan garisan serta jalinan kepada rakan.',
     'Rakan menunjuk satu bahagian yang berjaya dan memberi satu cadangan khusus.',
     'Guru menyemak pembaikan, dua garisan yang jelas serta penggunaan dua istilah seni.'),
 5: ('Guru menunjukkan dua contoh poster habitat daripada BT ms 14–15 dan membezakan tajuk, tumpuan imej dan '
     'latar.',
     'Murid menunjuk tempat imej ikan bayan paling jelas dan menyatakan peranan ruang di sekelilingnya.',
     'Murid menguji tulisan tajuk dengan dua saiz dan membandingkan kesan montaj dengan imej yang dilakar.',
     'Murid menghasilkan dua slogan pendek tentang penjagaan habitat dan memilih slogan yang mudah dibaca.',
     'Murid menunjukkan dua percubaan dan menerangkan penegasan serta ruang pada pilihan sendiri.',
     'Guru menyemak dua percubaan, dua istilah seni dan kesesuaian slogan dengan tema.'),
 6: ('Guru menunjukkan dua susunan imej ikan bayan dan habitat pada contoh montaj.',
     'Murid menunjukkan bagaimana saiz tajuk dan kedudukan imej mengubah tumpuan poster.',
     'Murid menyusun dua variasi keratan tanpa gam dan mengekalkan ruang untuk slogan.',
     'Murid melakar susunan pilihan serta melabel tajuk, ikan bayan dan latar habitat.',
     'Murid menunjukkan perubahan antara dua susunan dan menerangkan satu sebab pilihannya.',
     'Guru menyemak dua percubaan montaj, lakaran berlabel dan keterbacaan tajuk.'),
 7: ('Guru merujuk BT ms 18–19 dan menunjukkan cara merancang ruang tajuk sebelum melekatkan imej.',
     'Murid menyusun keratan ikan bayan dan imej habitat pada latar tanpa menutupi slogan.',
     'Murid mewarna latar laut dan menampal montaj dengan imej ikan sebagai tumpuan utama.',
     'Murid membentuk tajuk yang jelas dan meletakkan slogan melindungi habitat pada ruang lapang.',
     'Murid memperlihatkan poster dari jarak bacaan dan menunjuk dua imej berkaitan dengan mesejnya.',
     'Guru menyemak tajuk, kesan montaj, slogan dan penggunaan gunting tumpul serta gam terkawal.'),
 8: ('Guru menunjukkan poster dengan tajuk terlindung dan satu poster dengan ruang yang jelas.',
     'Murid mengenal pasti satu bahagian poster sendiri yang boleh diperbaik sebelum galeri.',
     'Murid mengemaskan tampalan, bingkai atau tajuk Selamatkan Ikan Bayan tanpa menutup imej utama.',
     'Murid mempamerkan poster dan menerangkan bagaimana ruang serta penegasan menyokong mesej habitat.',
     'Rakan menunjuk bahagian tertentu pada poster dan memberi satu cadangan praktikal.',
     'Guru menyemak satu pembaikan nyata, dua istilah seni dan satu ulasan membina.')}

_Y5_STAGE_009_016 = {9: ('Guru menunjukkan corak berulang pada contoh jaket buku daripada BT ms 22–23 dan menjejak satu unit '
     'motif.',
     'Murid menunjukkan arah dua corak dan membandingkan kesan warna panas dengan warna sejuk.',
     'Murid menyusun dua corak motif kapal layar daripada kad tanpa gam.',
     'Murid menanda arah ulangan dan memilih satu pasangan warna bagi latar dan motif.',
     'Murid menunjukkan satu unit ulangan dan menerangkan cara warna mengubah kesan corak.',
     'Guru menyemak dua susunan serta penggunaan istilah ulangan dan kontra warna.'),
 10: ('Guru menunjukkan tepi bentuk yang dipotong dan tepi bentuk yang dikoyak daripada kertas warna.',
      'Murid mengenal pasti bentuk yang lebih sesuai untuk badan dan layar pada contoh kolaj.',
      'Murid menghasilkan satu sampel potong dan satu sampel koyak, kemudian menguji kedua-duanya dalam '
      'susunan berulang.',
      'Murid melakar pilihan jaket buku lalu melabel motif, arah ulangan dan warna latar.',
      'Murid menerangkan satu sebab memilih teknik yang digunakan pada motif.',
      'Guru menyemak dua sampel dan padanan teknik dengan lakaran berlabel.'),
 11: ('Guru menunjukkan cara mengatur badan dan layar tanpa gam serta menanda arah ulangan.',
      'Murid menyemak bahagian panel yang akan dilipat supaya kolaj berada pada muka depan.',
      'Murid menyediakan bentuk kapal daripada kertas warna dengan gunting tumpul atau menggunakan kepingan '
      'prapotong.',
      'Murid menyusun dan menampal sekurang-kurangnya tiga kapal mengikut arah ulangan pilihan.',
      'Murid menunjukkan unit ulangan serta satu bahagian yang menampakkan kontra warna.',
      'Guru menyemak kejelasan motif, arah ulangan dan kekemasan gam.'),
 12: ('Guru menunjukkan garis lipatan jaket dan menempatkan panel kolaj supaya tidak menutup bukaan buku.',
      'Murid memadankan jaket dengan buku nota dan menanda tepi yang perlu dikemas.',
      'Murid melipat jaket, melekatkan kolaj dan menguji bukaan dengan buku nota.',
      'Murid membuat satu pembaikan pada tepi atau bukaan dan menilai kesan motif rakan.',
      'Murid menyebut dua unsur seni dan menunjukkan satu bahagian yang diperbaik.',
      'Guru menyemak kesesuaian saiz, kebebasan bukaan buku serta ulasan yang spesifik.'),
 13: ('Guru merujuk gambar tema Misi Angkasa dan menunjukkan corak rupa serta bentuk pada karya pameran '
      'bertema angkasa.',
      'Murid mengenal pasti dua rupa geometri dan memilih bentuk serta warna untuk model hiasan tetap.',
      'Murid melakar dua susunan pameran menggunakan siluet angkasa, planet atau bintang.',
      'Murid meletakkan beberapa bentuk kad berganda pada papan contoh untuk membandingkan kesan timbul dan '
      'imbangan visual.',
      'Murid menunjukkan dua ciri rekaan dan menerangkan pilihan susunan pameran.',
      'Guru menyemak dua lakaran, dua percubaan susun kad dan penggunaan istilah bentuk serta imbangan.'),
 14: ('Guru menunjukkan cara membandingkan kesan timbul daripada kad berlapis dan kertas bertekstur untuk '
      'arca pameran.',
      'Murid memadankan dua bahan bersih dengan bahagian yang hendak ditonjolkan pada komposisi angkasa.',
      'Murid menghasilkan dua sampel cantuman kad di atas papan tanpa membina objek bergerak.',
      'Murid melakar susunan pilihan dan melabel dua bentuk, jalinan serta kedudukan hiasan latar.',
      'Murid menerangkan satu sebab memilih bahan yang menghasilkan jalinan atau bayang yang jelas.',
      'Guru menyemak dua sampel, satu lakaran berlabel dan pilihan bahan yang sesuai.'),
 15: ('Guru menunjukkan susunan kad tebal prapotong pada papan dasar sebagai relief Misi Angkasa untuk '
      'dipamerkan.',
      'Murid menyusun latar dan bentuk utama tanpa gam sambil memeriksa bahawa semua komponen kekal pada '
      'papan.',
      'Murid melekatkan lapisan kad dengan gam sejuk untuk menghasilkan kesan timbul pada relief.',
      'Murid menambah unsur planet atau bintang dan menekan tepi kad yang longgar.',
      'Murid menunjukkan dua bentuk yang menonjol tanpa mengganggu keseimbangan visual.',
      'Guru menyemak relief yang dipasang tetap, kekemasan tepi dan kesan bentuk.'),
 16: ('Guru mempamerkan satu relief angkasa dan menunjukkan bagaimana latar gelap menonjolkan bentuk cerah.',
      'Murid memilih satu bahagian relief sendiri yang perlu dikemas sebelum karya dipamerkan.',
      'Murid mengukuhkan tampalan pada papan dan menambah satu warna atau hiasan latar yang serasi.',
      'Murid mempamerkannya sebagai arca relief hiasan serta menerangkan bentuk dan kontra kepada rakan.',
      'Rakan memberi satu ulasan khusus dan murid menunjukkan pembaikan yang dibuat.',
      'Guru menyemak satu pembaikan, kekemasan dan penggunaan dua istilah seni.')}

_Y5_STAGE_017_024 = {17: ('Guru tunjuk bibir, badan dan tapak pada tembikar di BT ms 38–41.',
      'Murid tunjuk satu jalinan dan bezakan terapan dengan gurisan pada contoh.',
      'Murid bentuk satu bekas picitan dan satu cincin sampel daripada doh.',
      'Murid banding ketebalan kedua-dua sampel dan lakar tapak pasu pilihan.',
      'Murid label kedua-dua sampel dan jelaskan pilihan teknik kepada guru.',
      'Guru semak padanan label serta lakaran tapak dan beri satu petunjuk pembetulan.'),
 18: ('Guru tunjuk cara merata tapak dan merapatkan sambungan dengan jari lembap.',
      'Murid uji satu sambungan pada sampel dan tunjuk kesan celah yang belum ditutup.',
      'Murid bina tapak rata dan susun sekurang-kurangnya tiga lingkaran doh.',
      'Murid rapatkan celah dan letak pasu pada alas rata untuk memeriksa kedudukan.',
      'Guru semak tiga sambungan dan kestabilan pasu tanpa dipegang.',
      'Murid baiki satu sambungan, tunjuk hasilnya dan label alas untuk pengeringan.'),
 19: ('Guru bezakan corak timbul dan kesan terapan pada BT ms 44–45.',
      'Murid pilih satu motif dan uji tekanannya pada cebisan doh.',
      'Murid hias badan pasu dengan motif timbul dan satu jalur terapan.',
      'Murid kemas lebihan di tepi tanpa mengubah tapak atau menekan dinding.',
      'Murid tunjuk dua jenis hiasan dan jelaskan tempat setiap hiasan pada pasu.',
      'Guru periksa lekatan dan kejelasan corak; murid catat satu cadangan rakan.'),
 20: ('Guru tunjuk contoh kapsyen dan pelan ruang pameran berpandukan BT ms 4–5.',
      'Murid pilih tema kumpulan dan tetapkan peranan penyusun, penulis atau penyambut.',
      'Murid pilih karya Unit 1–5 yang sesuai dan tulis dua kapsyen tajuk, media dan teknik.',
      'Murid lakar tempat karya dengan laluan lapang dan sediakan poster jemputan ringkas.',
      'Kumpulan lain semak kapsyen dengan melihat karya sebenar dan beri satu cadangan.',
      'Guru semak pelan, dua kapsyen serta agihan tugas sebelum murid membaiki pelan.'),
 21: ('Guru semak aturan laluan dan cara memegang karya dengan kedua-dua tangan.',
      'Murid semak pelan kumpulan dan padankan kapsyen dengan karya sebelum dipamerkan.',
      'Murid susun karya dan kapsyen, kemudian sambut dua pelawat daripada kumpulan lain.',
      'Murid terangkan satu teknik dan satu unsur visual serta rekod satu respons pelawat.',
      'Guru semak ketepatan penerangan dan kad respons semasa pasangannya bertukar peranan.',
      'Murid kemas mengikut senarai semak dan namakan satu perkara yang perlu dibaiki.'),
 22: ('Guru tunjuk garisan bulu dan jalinan kertas pada contoh BT ms 50–51.',
      'Murid bezakan bahagian berguris dengan bahagian bertampal pada gambar tema malam.',
      'Murid uji dua garisan gurisan pada cebisan pastel dengan alat plastik tumpul.',
      'Murid tampal dua jenis kertas bersebelahan dan banding kesan jalinannya.',
      'Murid tunjuk satu sampel setiap teknik dan sebut istilah garisan serta jalinan.',
      'Guru semak dua sampel; murid pilih kesan yang sesuai untuk menunjukkan bulu.'),
 23: ('Guru tunjuk dua kedudukan bulan dan jelaskan bagaimana kontra membantu pungguk kelihatan.',
      'Murid susun potongan pungguk dan bulan pada dua petak lakaran sebelum menampal.',
      'Murid cuba satu jalur gurisan melengkung dan satu jalur lurus pada latar gelap.',
      'Murid pilih susunan karya dan label tempat gurisan bulu serta kolaj bulan.',
      'Murid banding dua lakaran dan beritahu guru pilihan yang paling jelas.',
      'Guru semak dua lakaran berlabel dan alasan pemilihan warna gelap-terang.'),
 24: ('Guru tunjuk urutan kerja BT ms 54–55 dan demonstrasi gurisan dengan alat tumpul.',
      'Murid tandakan kedudukan pungguk, bulan dan ranting berdasarkan lakaran yang dipilih.',
      'Murid sediakan latar pastel dan guris dua jenis garisan pada bulu pungguk.',
      'Murid tampal bulan dan ranting daripada kertas tanpa menutup rupa burung.',
      'Murid tunjuk satu bahagian gurisan dan satu bahagian kolaj pada karya sendiri.',
      'Guru semak rupa pungguk, dua jenis garisan dan tampalan; murid kemas satu bahagian.')}

_Y5_STAGE_025_032 = {25: ('Guru paparkan dua contoh kemasan dengan ruang bulan yang lebih atau kurang jelas.',
      'Murid periksa karya sendiri dan pilih bahagian yang hendak dikemas.',
      'Murid kukuhkan tampalan ranting dan perjelas satu bahagian garisan bulu.',
      'Murid susun karya dalam bingkai tanpa menutup bulan atau pungguk.',
      'Pasangan tunjuk satu jalinan dan satu kontra warna pada karya rakan.',
      'Murid baiki satu bahagian dan terangkan sebab perubahan kepada guru.'),
 26: ('Guru tunjuk kedudukan catan dan mozek pada BT ms 58–59.',
      'Murid tunjuk cat pada kelopak dan mozek pada bingkai, bukan pada bunga.',
      'Murid uji dua sapuan cat untuk menunjukkan rupa kelopak dan daun.',
      'Murid cuba dua susunan cebisan kad bersih di tepi sampel bingkai.',
      'Murid pilih satu susunan dan terangkan kesan ulangan atau kontra warnanya.',
      'Guru semak dua ujian cat dan satu pilihan mozek khusus untuk bingkai.'),
 27: ('Guru tunjuk dua komposisi kekwa dan contoh tona latar berpandu BT ms 60–61.',
      'Murid beza peletakan bunga berhampiran tepi dengan peletakan lebih ke tengah.',
      'Murid lakar dua susunan bunga dan uji dua tona latar daripada satu warna.',
      'Murid sisihkan ruang bingkai dan tandakan kedudukan kepingan mozek pada lakaran pilihan.',
      'Murid bentang lakaran dan jelaskan satu cara membezakan bunga daripada latar.',
      'Guru semak dua lakaran, dua tona dan batas bingkai sebelum murid memuktamadkan pilihan.'),
 28: ('Guru tunjuk urutan catan, pengeringan dan tampalan unsur utama BT ms 62–63.',
      'Murid rujuk lakaran dan kenal pasti kedudukan bunga, daun serta bingkai.',
      'Murid cat kelopak dan daun dengan dua tona, kemudian sediakan warna latar.',
      'Selepas cat kering, murid potong unsur dan tampal mengikut lakaran pilihan.',
      'Guru semak kedudukan bunga dan daun, serta pastikan ruang mozek masih kosong.',
      'Murid jelaskan satu pilihan warna lalu kemas tepi tampalan yang terangkat.'),
 29: ('Guru tunjuk beza mozek bingkai yang kemas dengan mozek yang melimpah ke catan.',
      'Murid banding dua susunan sementara dan pilih jarak kepingan yang sesuai.',
      'Murid lekat kepingan kad mozek pada bingkai dan kemas tampalan bunga.',
      'Murid pamer hasil bersama kapsyen ringkas teknik catan dan mozek.',
      'Rakan kenal pasti dua unsur seni dan beri satu saranan yang boleh dibuat.',
      'Murid baiki satu bahagian; guru semak sempadan mozek kekal pada bingkai.'),
 30: ('Guru rujuk BT ms 66–67 dan tunjuk titisan cat air dengan pipet, tanpa bahan panas.',
      'Murid banding contoh corak titik rapat dan jarang sebelum memilih dua warna.',
      'Murid hasilkan satu petak titik rapat dan satu petak titik jarang.',
      'Murid label kedua-dua petak dan banding kesan sela antara titik.',
      'Murid tunjuk satu contoh yang membentuk corak yang lebih jelas.',
      'Guru semak dua petak dan alasan pemilihan; murid bersihkan pipet di bekas khas.'),
 31: ('Guru tunjuk dua ketinggian pipet rendah di atas alas dan kekalkan warna yang sama.',
      'Murid jangka perbezaan saiz titik dan tanda petak A serta B.',
      'Murid hasilkan dua petak ujian dan banding saiz atau sebaran titisan.',
      'Murid lakar pola pilihan pada templat dengan zon padat dan renggang.',
      'Murid tunjuk satu bukti daripada ujian yang mempengaruhi pola pilihannya.',
      'Guru semak dua petak dan lakaran; murid laraskan satu zon jika perlu.'),
 32: ('Guru tunjuk cara melindungi ruang gambar dan memilih dua warna yang jelas di atas latar.',
      'Murid tanda zon rapat dan jarang pada panel berpandukan lakaran.',
      'Murid warnakan panel dan titis cat air pada dua zon menggunakan pipet.',
      'Murid biarkan panel rata hingga kering dan elakkan cat daripada memasuki ruang gambar.',
      'Guru semak dua zon dapat dibezakan dan ruang gambar tidak tertutup.',
      'Murid tunjuk pola yang terhasil dan catat satu kemasan untuk sesi seterusnya.')}

_Y5_STAGE_033_042 = {33: ('Guru tunjuk lipatan penyangga bingkai dan tempat foto berdasarkan BT ms 72–73.',
      'Murid semak panel kering dan tanda lipatan di belakang tanpa menutup pola.',
      'Murid tampal foto atau gambar sendiri dan bentuk penyangga pada garisan.',
      'Murid letak bingkai di atas meja dan kukuhkan satu lipatan yang longgar.',
      'Pasangan periksa bingkai dan tunjuk satu kesan jalinan serta warna.',
      'Guru semak bingkai berdiri sendiri; murid jelaskan satu pembaikan.'),
 34: ('Guru tunjuk dua arca stabail kucing dan bezakan bentuk daripada rupa rata.',
      'Murid tunjuk badan, ekor dan bahagian yang bersentuhan dengan tapak.',
      'Murid lakar kucing dari depan dan sisi dengan menonjolkan bentuk badan.',
      'Murid letak model ringan pada dua tapak kad dan perhatikan perubahan imbangan.',
      'Murid tunjuk dua lakaran dan nyatakan tapak yang paling stabil.',
      'Guru semak bentuk yang dilakar dan alasan berdasarkan perbandingan tapak.'),
 35: ('Guru tunjuk kedudukan arca di tengah serta berhampiran tepi tapak.',
      'Murid jangka susunan yang lebih stabil dan nyatakan sebab sebelum menguji.',
      'Murid uji komponen kucing prapotong pada dua bentuk tapak tanpa gam.',
      'Murid pilih tapak dan lakar pandangan sisi dengan titik cantuman bertanda.',
      'Pasangan semak sama ada lokasi cantuman sepadan dengan lakaran.',
      'Guru semak dua percubaan dan satu lakaran; murid terangkan pilihan tapak.'),
 36: ('Guru tunjuk susunan kaki, badan dan ekor serta cara menggunakan gam sejuk.',
      'Murid susun komponen prapotong secara longgar mengikut pelan sebelum melekat.',
      'Murid cantum komponen mengikut aturan dan letakkan arca pada tapak rata.',
      'Murid periksa arca berdiri sendiri dan ubah satu bahagian yang senget.',
      'Guru perhatikan arca berdiri selama sepuluh saat selepas cantuman stabil.',
      'Murid tunjuk titik cantuman yang dibaiki dan terangkan perubahannya.'),
 37: ('Guru tunjuk peranan tapak berlapis serta kesan hiasan ringan pada imbangan.',
      'Murid cuba susunan lapisan dan tandakan pusat pada tapak kad.',
      'Murid lekat lapisan, kukuhkan arca di tengah dan tambah kemasan ringan.',
      'Murid semak semula kestabilan dan baiki satu sambungan atau tepi.',
      'Pasangan huraikan dua daripada bentuk, imbangan dan jalinan pada arca.',
      'Guru semak hiasan tidak mengganggu tapak; murid catat satu pembaikan.'),
 38: ('Guru tunjuk rupa organik kemboja, mempulur dan benang pada BT ms 82–85.',
      'Murid bezakan urutan lapisan dengan menunjuk kain, kad dan benang.',
      'Murid lakar motif kemboja dan uji dua susunan benang pada kad prapotong.',
      'Murid pilih susunan yang menampakkan jalinan timbul dan kontra warna.',
      'Murid label kain, mempulur dan benang pada sampel pilihan.',
      'Guru semak dua contoh susunan dan sebab pilihan murid.'),
 39: ('Guru tunjuk cara memasang mempulur serta menggunakan jarum tumpul pada lubang sedia ada.',
      'Murid padankan kad motif dengan lakaran, kemudian pilih arah susunan benang.',
      'Murid cantum kad motif pada bahan dasar dan susun benang menutupi satu kelopak.',
      'Murid rapatkan susunan tanpa menarik bahan dasar hingga berkedut.',
      'Guru semak satu kelopak dan urutan bahan; murid tunjuk cara menyimpan alat.',
      'Murid jelaskan satu langkah keselamatan dan tanda tempat sambungan berikutnya.'),
 40: ('Guru tunjuk contoh tepi tekat kemas dan cara menyembunyikan hujung benang.',
      'Murid kenal pasti satu kelopak atau tepi motif yang masih belum siap.',
      'Murid lengkapkan kelopak, kukuhkan hujung benang dan kemas latar.',
      'Murid pamer tekat dan tunjuk bahagian yang menampakkan kesan timbul.',
      'Pasangan ulas jalinan atau kontra dan cadangkan satu pembaikan kecil.',
      'Murid baiki satu bahagian dan kaitkan corak dengan satu kegunaan hiasan tradisional.'),
 41: ('Guru tunjuk contoh pelan Projek Penggal Dua dari BT ms 46–49 dan terangkan laluan pelawat.',
      'Murid pilih tema galeri dan bahagikan tugas menyusun ruang, merekod serta menyambut.',
      'Murid pilih karya daripada dua teknik yang berbeza dan tulis kapsyen bagi kedua-duanya.',
      'Murid lukis pelan lokasi, tandakan tempat bagi arca stabil dan siapkan bahan promosi ringkas.',
      'Kumpulan lain uji aturan laluan dengan simulasi meja dan beri satu cadangan.',
      'Guru semak dua kapsyen, pelan selamat dan pembahagian tugas sebelum pelan dimuktamadkan.'),
 42: ('Guru tunjuk cara memeriksa kapsyen, ruang meja dan inventori sebelum pameran dibuka.',
      'Murid padankan karya dengan kapsyen dan letak arca jauh dari tepi meja.',
      'Murid menyambut pelawat dan menunjukkan dua teknik berbeza pada karya sebenar.',
      'Murid menulis satu ulasan pelawat dan gunakan satu soalan untuk meminta penjelasan.',
      'Guru semak dua penerangan teknik dan kad ulasan, kemudian murid kemas mengikut peranan.',
      'Murid semak bilangan karya sebelum menyimpan dan nyatakan satu cadangan pameran akan datang.')}

_Y6_STAGE_001_009 = {1: ('Guru menunjuk kontra jingga–biru dan silang pangkah pada contoh Kampungku.',
     'Murid bezakan kaktus yang bertindih daripada yang tidak bertindih dalam imej.',
     'Murid lakar sepasang rupa kaktus dengan satu menutupi sebahagian rupa yang lain.',
     'Murid tambah silang pangkah dan uji kontra jingga–biru pada dua petak warna.',
     'Murid isi kad dengan tiga istilah dan tunjuk satu bukti pada lakaran.',
     'Guru semak ketepatan istilah dan minta murid baiki satu label yang tersilap.'),
 2: ('Guru tunjuk garis kontur, selari dan silang pangkah pada satu alat tulis.',
     'Murid cuba satu garis pendek dengan pensel dan pen penanda, lalu bandingkan ketebalannya.',
     'Murid perhati dua alat tulis dan lakar satu dengan pensel, satu dengan media pilihan.',
     'Murid tambah kontur serta selari atau silang pangkah, kemudian label kedua-dua media.',
     'Murid pilih satu sampel portfolio dan tunjuk kesan yang menyokong pilihannya.',
     'Guru semak dua lakaran, dua jenis garis dan alasan pemilihan media.'),
 4: ('Guru tunjuk ukuran tinggi, lebar dan dalam pada contoh arca Dunia Gemilang.',
     'Murid tunjuk bentuk dominan dan cari imbangan serta satu kontra warna.',
     'Pasangan label bentuk, imbangan dan kontra pada salinan imej.',
     'Murid lakar susunan berbeza dengan memindahkan satu bentuk dan menjaga imbangan visual.',
     'Murid bentangkan lakaran dan terangkan kesan perpindahan satu bentuk.',
     'Guru semak ketiga-tiga label dan ketepatan alasan, kemudian beri satu maklum balas.'),
 7: ('Guru tunjuk objek bertindih dan perubahan saiz yang membina ruang pada Realiti Alam.',
     'Murid tunjuk burung yang ditonjolkan oleh warna serta objek yang berada di belakang.',
     'Murid tanda hadapan dan belakang pada dua imej berbeza.',
     'Murid label penegasan warna serta garisan atau rupa yang membantu perbandingan.',
     'Murid banding cara dua imej menunjukkan ruang dengan merujuk satu label.',
     'Guru semak tiga label dan satu penerangan ruang pada lembaran.'),
 8: ('Guru demonstrasi capan cat dan tampalan kertas pada dua petak berasingan.',
     'Murid perhati jalinan tampak pada capan dan sentuh sampel kolaj kering.',
     'Murid cap satu petak dengan cat tidak toksik dan bina kolaj di petak kedua.',
     'Murid label jalinan tampak atau sentuh mengikut bukti yang diperhatikan.',
     'Murid tunjuk dua sampel dan jelaskan kesan yang dikehendaki daripada satu bahan.',
     'Guru semak dua sampel dan label; murid tukar label jika bukti tidak sepadan.'),
 9: ('Guru tunjuk contoh montaj pasu dan kaktus pada BT ms 24–25.',
     'Murid alih dua rupa kertas pada gambar pasu dan pilih susunan yang menunjukkan ruang.',
     'Murid gunting rupa kaktus dengan gunting bermata bulat dan susun dua lapisan.',
     'Murid tampal lapisan dan tambah jalinan kertas atau silang pangkah tanpa menutup seluruh pasu.',
     'Murid tunjuk dua lapisan dan terangkan satu kesan ruang, jalinan atau harmoni.',
     'Guru semak gabungan imej dan kertas; murid kemas satu tampalan yang terangkat.')}

_Y6_STAGE_010_013 = {10: ('Guru banding contoh pembungkusan terbuka dan tertutup berpandu BT ms 26–27.',
      'Murid tunjuk lipatan dan penutup serta padankan kedua-duanya dengan fungsi.',
      'Murid pilih dua rujukan rupa sarang lebah dan lakar peta idea kotak kad.',
      'Murid catat pengguna, dua fungsi dan media yang sepadan dengan idea utama.',
      'Murid terangkan kaitan satu rupa pilihan dengan pengguna atau fungsi.',
      'Guru semak dua rujukan, dua fungsi dan pemilihan media pada peta idea.'),
 11: ('Guru tunjuk dua susun atur motif pada kad dan jelaskan kesan imbangan.',
      'Murid kenal pasti muka hadapan, tab cantuman dan ruang penutup pada templat.',
      'Murid lakar dua susun atur berlabel dengan kedudukan motif yang berlainan.',
      'Murid pilih satu lakaran dan tulis turutan hias, lipat serta cantum.',
      'Pasangan semak turutan dan nyatakan satu kesan imbangan pada lakaran pilihan.',
      'Guru semak dua lakaran dan satu pelan kerja; murid baiki kedudukan satu unsur.'),
 12: ('Guru demonstrasi cara melipat garisan tab dan mencantum kad dengan gam sejuk.',
      'Murid semak pelan serta uji satu lipatan pada cebisan kad sebelum membina kotak.',
      'Murid hias muka hadapan, lipat templat dan cantum tab mengikut urutan.',
      'Murid buka tutup prototaip kosong sekali dan kemas satu sudut atau tab.',
      'Guru semak fungsi penutup, dua teknik dan kebersihan cantuman.',
      'Murid tunjuk motif dan imbangan susunan serta jelaskan satu pembaikan.'),
 13: ('Guru tunjuk folio lima bahagian dari rujukan hingga hasil dan pandu penggunaan kapsyen.',
      'Murid semak bahan sendiri dan pilih gambar atau lakaran yang menunjukkan hasil akhir.',
      'Murid susun rujukan, sampel, lakaran, proses dan hasil akhir dalam folio.',
      'Murid pamer kotak contoh dan terangkan fungsi lipatan serta satu unsur visual.',
      'Rakan beri satu ulasan tentang rupa atau imbangan dan murid catat respons.',
      'Guru semak folio dan penggunaan dua istilah seni semasa murid berkongsi.')}

_Y6_STAGE_014_017 = {14: ('Guru perlihatkan contoh Si Cilik Koi dan jelaskan beza badan ikan, roda dan tapak.',
      'Murid kenal pasti bahagian bergerak serta sebab tapak tidak sepatutnya terangkat.',
      'Murid lakar dua cara meletakkan arca koi pada tapak, lalu tanda kedudukan roda.',
      'Murid catat fungsi roda dan tapak serta senarai bahan yang sesuai dengan reka bentuk.',
      'Pasangan banding kedua-dua lakaran dan beri maklum balas tentang imbangan.',
      'Guru semak dua susun atur, label fungsi dan bahan; murid pilih satu idea.'),
 15: ('Guru pamer model prasiap dan tunjuk bagaimana kedudukan ikan mempengaruhi imbangan.',
      'Murid ramal kedudukan yang tidak menyentuh tepi tapak apabila roda diputar.',
      'Murid lakar pandangan atas dan sisi serta tandakan kedudukan roda pada pelan.',
      'Murid banding dua kedudukan menggunakan model prasiap di bawah pengawasan.',
      'Murid pilih pelan dan jelaskan satu sebab pilihan berdasarkan pemerhatian.',
      'Guru semak dua lakaran dan turutan binaan; murid laraskan satu tanda kedudukan.'),
 16: ('Guru demonstrasi cara melekatkan komponen ikan pada model beroda yang disediakan.',
      'Murid semak komponen prapotong dan rujuk lakaran sebelum mewarna tapak.',
      'Murid cat tapak dan cantum bahagian ikan daripada tiub kad serta bentuk prapotong.',
      'Murid lekatkan ikan pada paksi licin prasiap dan putar roda perlahan dengan bantuan guru.',
      'Guru semak tapak stabil, ruang putaran lapang dan bentuk ikan dapat dikenali.',
      'Murid tunjuk satu bahagian yang perlu dikemas dan ceritakan pembaikannya.'),
 17: ('Guru tunjuk contoh gambar karya dan kapsyen yang menerangkan bentuk serta fungsi roda.',
      'Murid semak senarai folio dan pilih pandangan yang paling jelas menunjukkan koi serta tapak.',
      'Murid bentang model, tunjuk putaran sekali dengan pengawasan dan lukis atau foto hasil.',
      'Murid susun idea, lakaran, bahan, proses dan gambar hasil dalam folio.',
      'Rakan beri ulasan menggunakan dua istilah seni selepas melihat hasil dan demonstrasi.',
      'Guru semak lima bahagian folio; murid terangkan satu pembaikan berkaitan imbangan.')}

_Y6_STAGE_018_022 = {18: ('Guru tunjuk empat susunan rupa pada BT ms 50–51 dan pilih contoh sisik ikan.',
      'Murid tunjuk bahagian berulang dan sebut satu warna yang menjadikan corak harmoni.',
      'Murid letakkan rupa separa bulat dalam satu jalur sekata dan satu jalur bercermin.',
      'Murid tampal susunan dan label rupa, harmoni dan jalinan pada kad.',
      'Murid pilih satu susunan untuk kulit buku dan terangkan kesan ulangannya.',
      'Guru semak tiga istilah dan satu sebab, berpandukan sampel murid.'),
 19: ('Guru tunjuk garisan beralun dan berpancar serta perubahan saiz pada BT ms 52–53.',
      'Murid tunjuk arah pergerakan mata pada dua contoh corak.',
      'Murid susun rupa besar ke kecil sepanjang garisan beralun sebelum menampal.',
      'Murid bina satu corak berpancar dengan rupa berulang dan tambah garisan arah.',
      'Murid banding dua corak dan jelaskan bagaimana saiz atau garisan mewujudkan ruang ilusi.',
      'Guru semak dua sampel serta bukti pergerakan pada satu bahagian corak.'),
 20: ('Guru tunjuk susunan motif lemon dan cara pastel menjadi perintang warna.',
      'Murid cuba sejalur pastel serta sapuan warna pada cebisan kertas dahulu.',
      'Murid lukis motif berselang-seli; murid sapu warna di atas garisan pastel.',
      'Murid gunakan corak kering atau sampel prasiap dan bina dompet berpenutup velkro.',
      'Murid tunjuk tempat kesan resis paling jelas dan buka tutup dompet sekali.',
      'Guru semak ulangan motif, kontra warna dan fungsi penutup; murid kemaskan lipatan.'),
 22: ('Guru tunjuk lipatan kipas dan lipatan berpusat sebelum kain dicelup.',
      'Murid teka kedudukan warna pada kain selepas setiap ikatan dibuka.',
      'Murid lipat serta ikat dua sampel, celup dalam pewarna tidak toksik di atas dulang.',
      'Murid buka ikatan dengan pengawasan dan letakkan kain pada alas pengeringan.',
      'Murid label kedua-dua sampel dan pilih satu corak untuk produk dengan satu sebab.',
      'Guru semak dua cara ikatan dan minta murid tunjuk perbezaan ritma pada kain.')}

_Y6_STAGE_024_042 = {24: ('Guru tunjuk pelan meja pameran dan contoh kapsyen berpandu BT ms 4–5.',
      'Murid nyatakan tujuan galeri dan kenal pasti kedudukan pintu serta laluan.',
      'Kumpulan senaraikan karya Pilihan Unit 1–7 dan agih tugas mengikut jenis karya.',
      'Murid lakar laluan, sediakan kapsyen tajuk, media dan teknik, lalu tentukan saluran hebahan sekolah.',
      'Kumpulan lain periksa sama ada tempat karya mudah dicapai dan laluan tidak tersekat.',
      'Guru semak pelan, kapsyen, inventori dan agihan peranan sebelum murid baiki pelan.'),
 25: ('Guru tunjuk cara meletakkan portfolio supaya tidak menutup kapsyen.',
      'Murid semak inventori dan letak karya pada tempat yang telah dipersetujui.',
      'Murid sambut pelawat rakan, tunjuk karya sendiri dan jelaskan satu teknik.',
      'Murid terangkan dua unsur seni sambil menunjuk bahagiannya pada karya sebenar.',
      'Pelawat beri satu ulasan membina yang murid tulis pada kad respons.',
      'Guru semak penerangan dan kad respons; murid tunjuk satu lokasi karya yang telah diperiksa.'),
 26: ('Guru terangkan urutan menutup pameran dengan mengosongkan ruang laluan dahulu.',
      'Murid tandakan karya dan alatan yang perlu dipulangkan pada inventori asal.',
      'Kumpulan tanggal kapsyen dan karya, susun portfolio, lalu pulangkan alatan.',
      'Murid bersihkan kawasan dan semak bersama keadaan karya atau bahan sebelum disimpan.',
      'Murid catat satu kekuatan dan satu pembaikan bagi pameran akan datang.',
      'Guru semak inventori, keadaan ruang dan dua catatan individu.'),
 27: ('Guru tunjuk gambar loket dan pending pada BT ms 62–63 tanpa meminta murid membuat logam.',
      'Murid banding tempat aksesori dipakai serta kenal pasti rupa atau jalinan.',
      'Murid lakar satu loket dan satu pending secara ringkas pada dua kad.',
      'Murid label tiga istilah seni dan cuba satu variasi motif seimbang kiri-kanan.',
      'Murid pilih satu label dan terangkan bagaimana rupa membantu fungsi hiasan.',
      'Guru semak dua lakaran, tiga label dan satu penerangan fungsi.'),
 31: ('Guru tunjuk paksi tengah wau dan jelaskan contoh motif daun sirih pada BT ms 70–71.',
      'Murid tunjuk bahagian kiri, kanan dan ekor, kemudian banding dua peletakan motif.',
      'Murid hasilkan dua lakaran cerminan, tanda paksi dan label bahagian utama.',
      'Murid warnakan satu kajian kecil dan pilih susunan bagi model hiasan.',
      'Pasangan periksa kiri serta kanan dan sebut satu unsur yang menunjukkan imbangan.',
      'Guru semak dua lakaran dan kajian warna; murid terangkan sebab pilihan reka letak.'),
 40: ('Guru rujuk BT ms 46–49 dan beza peranan pelan pameran dengan buku foto seni.',
      'Murid pilih tema dan kumpulkan pilihan karya Unit 6–10 mengikut dua jenis teknik.',
      'Murid sediakan pelan lokasi serta senarai karya yang perlu ruang meja atau papan.',
      'Murid tulis kapsyen media dan teknik, pilih bukti proses daripada buku foto dan reka hebahan.',
      'Kumpulan periksa kesinambungan antara karya, kapsyen dan dokumen yang hendak dipamer.',
      'Guru semak pelan, kapsyen dan agihan tugas; murid ubah satu bahagian yang mengelirukan.'),
 41: ('Guru beri senarai semak pembukaan galeri dan contoh soalan pelawat tentang proses.',
      'Murid padankan karya dengan kapsyen serta bukti yang sesuai dalam buku foto.',
      'Murid memandu pelawat kepada karya sendiri dan menghuraikan satu teknik serta dua unsur seni.',
      'Murid tunjuk satu foto proses, beri ulasan kepada rakan dan rekod respons pelawat.',
      'Guru semak penggunaan bahasa seni melalui catatan pemerhatian atau borang ringkas.',
      'Murid jawab satu soalan tentang hasilnya dan kemas kini rekod pelawat.'),
 42: ('Guru tunjuk cara membezakan inventori pemulangan daripada dokumentasi foto BT ms 88–89.',
      'Murid bahagi tugas semak alat, jaga karya dan menyusun buku foto sebelum menutup galeri.',
      'Murid hitung alatan, asingkan karya, pulangkan bekas dan bersihkan ruang.',
      'Murid susun foto mengikut kapsyen tanpa memasukkan imej orang tanpa izin.',
      'Murid tulis satu bukti kejayaan dan satu tindakan khusus untuk penambahbaikan.',
      'Guru padankan inventori dengan rekod awal dan semak dua catatan refleksi individu.')}

def _rpt(year):
    return Path(f"rpt_2027/psv/RPT_PSV_Tahun_{year}_2027_DRAF.csv")

def _file(year, n):
    return Path(f"rph_standalone/psv/year{year}/lesson_{n:03d}.md")

def _digest(path):
    if not path.is_file() or path.is_symlink():
        return None
    return sha256(path.read_bytes()).hexdigest()

@lru_cache(maxsize=4)
def _reviewed(root):
    root = Path(root)
    data = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    if data["audit_sha256"] != _digest(root / AUDIT):
        return {}
    if data["standards_sha256"] != _digest(root / psv.STANDARD_DESCRIPTIONS):
        return {}
    with (root / AUDIT).open(encoding="utf-8-sig", newline="") as f:
        audit = list(csv.DictReader(f))
    ids = [(int(a["Tahun"]), int(a["PdP"])) for a in audit]
    if len(ids) != 210 or set(ids) != {(y,n) for y in range(2,7) for n in range(1,43)}:
        return {}
    records = {}
    for a in audit:
        y, n = int(a["Tahun"]), int(a["PdP"])
        if y not in FIRST_YEARS or a["Kelulusan_terbit"] != "PASSED":
            continue
        evidence = a["Bukti_buku"]
        if (a["Fail_RPH"] != _file(y,n).as_posix() or a["Nota_semakan_terbuka"].strip()
                or not {"RPH_DIBACA", "BUKU_TEKS_VISUAL_SAH", "DSKP_SEMANTIC_PASSED"}.issubset(
                    a["Pemeriksaan_RPH_individu"].split(";"))
                or not evidence.startswith("BUKU_TEKS_VISUAL_SAH:") or "https://" not in evidence
                or "ms " not in evidence.lower()):
            continue
        records[y,n] = a
    wanted = {f"{y}/{n:03d}" for y,n in records}
    if len(wanted) != 126 or set(data["rph_sha256"]) != wanted:
        return {}
    if set(data["rpt_sha256"]) != {str(y) for y in FIRST_YEARS}:
        return {}
    return data, records

@lru_cache(maxsize=4)
def _second_reviewed(root):
    """Separate Web-only editorial review; never reinterpret historical DRAF as PASSED."""
    root = Path(root)
    data = json.loads((root / SECOND_MANIFEST).read_text(encoding="utf-8"))
    if data["audited_input_sha256"] != _digest(root / AUDIT):
        return {}
    if data["standards_sha256"] != _digest(root / psv.STANDARD_DESCRIPTIONS):
        return {}
    if set(data["rpt_sha256"]) != {"3", "6"}:
        return {}
    if len(data["source_pdf_sha256"]) != 6 or not all(
        re.fullmatch(r"[a-f0-9]{64}", h) for h in data["source_pdf_sha256"].values()
    ):
        return {}
    with (root / AUDIT).open(encoding="utf-8-sig", newline="") as f:
        audit = list(csv.DictReader(f))
    expected = {f"{y}/{n:03d}" for y in SECOND_YEARS for n in range(1,43)}
    if set(data["records"]) != expected:
        return {}
    records = {}
    for a in audit:
        y,n = int(a["Tahun"]),int(a["PdP"])
        if y not in SECOND_YEARS:
            continue
        r = data["records"][f"{y}/{n:03d}"]
        if (a["Kelulusan_terbit"] != "BELUM_READY"
                or a["Fail_RPH"] != _file(y,n).as_posix()
                or r["review"] != "WEB_EDITORIAL_VISUAL_AND_DSKP"
                or not r["notes"].strip()
                or not r["book_pages"]
                or not all(b["file_id"] in data["source_pdf_sha256"] and
                           type(b["printed_page"]) is int and type(b["pdf_page"]) is int
                           and 1 <= b["printed_page"] <= 96 and 1 <= b["pdf_page"] <= 100
                           for b in r["book_pages"])
                or set(r["dskp_sp_pdf_pages"]) != set(psv._codes(a["SP"],psv.SP))
                or not all(type(i) is int and 31 <= i <= 48
                           for i in r["dskp_sp_pdf_pages"].values())):
            return {}
        records[y,n] = a
    if len(records) != 84:
        return {}
    return data, records

def enabled():
    return os.environ.get(FLAG, "1") == "1"

def _print(value):
    text = psv._print_source_text(psv._clean(value)).strip()
    return re.sub(r"\*([^*]+)\*",r"\1",text)

def _clarify_y2_artwork(n, r):
    """Keep official unit labels and distinguish the actual pupil artwork."""
    groups = (
        (1,4,"Garis di Sana, Garis di Sini"), (5,8,"Bekas Air Comel"),
        (9,12,"Piala Saya Hebat"), (13,16,"Gasing berjalin"),
        (17,19,"Warna-warni Buah-buahan"), (22,25,"Cetakan blok pada kain"),
        (26,29,"Topeng serkup burung"), (30,33,"Tembikar mini"),
        (34,37,"Taman Mini"), (38,40,"Suasana Hidupan Laut"),
    )
    title = next((name for lo,hi,name in groups if lo <= n <= hi),None)
    if not title:
        return
    unit = r["title"]
    r["artwork"] = title
    r["objective"] = r["objective"].replace(unit,title)
    r["stages"]["set induksi"] = (
        f"Guru menunjukkan contoh {title} daripada unit {unit}. Murid menyatakan "
        "satu pemerhatian tentang karya atau bahannya."
    )
    if n in (39,40):
        r["materials"] = (
            "Oil pastel putih dan warna cerah, cat poster cair tidak toksik, "
            "berus, palet dan kertas lukisan"
        )
    if n == 39:
        r["evidence"] = (
            "Catan menunjukkan hidupan laut yang boleh dikenal pasti, tiga variasi garisan "
            "resis dan kemasan warna terkawal."
        )

def plan(year, n, root=ROOT):
    if type(year) is not int or year not in YEARS or type(n) is not int or n not in range(1,43):
        return None
    root = Path(root).resolve()
    second = year in SECOND_YEARS
    if second and os.environ.get(SECOND_FLAG, "1") != "1":
        return None
    return _plan(year,n,root)

@lru_cache(maxsize=256)
def _plan(year,n,root):
    second = year in SECOND_YEARS
    try:
        verified = _second_reviewed(root) if second else _reviewed(root)
        if not verified:
            return None
        data, audit = verified
        evidence = audit.get((year,n))
        path = root / _file(year,n)
        if not evidence or data["rpt_sha256"][str(year)] != _digest(root / _rpt(year)):
            return None
        key=f"{year}/{n:03d}"
        wanted = data["records"][key]["sha256"] if second else data["rph_sha256"][key]
        if wanted != _digest(path):
            return None
        candidate = psv.load_candidate(year,n,preview=True,root=root)
        if not candidate or (candidate["sk"],candidate["sp"]) != (evidence["SK"],evidence["SP"]):
            return None
        raw = path.read_text(encoding="utf-8")
        row = psv._rpt(year,str(root))[n-1]
        meta = {key.casefold(): value for key,value in psv.FIELD.findall(raw)}
        focus = str(row.get("Fokus") or row.get("Tajuk/aktiviti PdP") or evidence["Fokus_atau_aktiviti"]).strip()
        title = str(row.get("Tajuk karya cadangan") or row.get("Tajuk unit") or "").strip()
        book = str(evidence["Rujukan_BT_dalam_RPT"]).strip()
        steps = re.findall(r"(?m)^\*\*(?:Set induksi|Aktiviti [12]|Pengukuhan/Pentaksiran(?: PBD)?|Penutup)\s*"
                           r"\((\d+) minit\)([^*\n]*):\*\*", raw, re.I)
        if not steps or tuple(int(m[0]) for m in steps) != _TIMES or not all((title,focus,book)):
            return None
        candidate.update(
            title=_print(title), focus=_print(focus),
            unit=_print(meta.get("unit") or meta.get("unit rpt 2026") or title),
            technique=_print(row.get("Teknik") or ("" if year==6 else evidence["Teknik_atau_modul"])) ,
            book=book,
            stage_titles=(steps[1][1].strip(" –—:-") or "Bimbingan teknik",
                          steps[2][1].strip(" –—:-") or "Amali seni",
                          "Pengukuhan dan pentaksiran"),
        )
        if year == 2:
            _clarify_y2_artwork(n,candidate)
            if n in _Y2_STEP_PILOT:
                lines = _Y2_STEP_PILOT[n]
                for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                    candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
                extra_materials = {17: "krayon tidak toksik", 33: "cat poster tidak toksik dan berus",
                                   34: "cat poster tidak toksik", 36: "putik kapas", 38: "krayon lilin"}
                if n in extra_materials:
                    candidate["materials"] += ", " + extra_materials[n]
        if year == 3 and n in _Y3_STEP_PILOT:
            lines = _Y3_STEP_PILOT[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            if n in (5,6,7,8):
                candidate["artwork"] = "Poster Perayaan (montaj)"
            if n in (10,11,12):
                candidate["artwork"] = "Selempang Pancar"
            if n == 1:
                candidate["differentiation"] = "Sokongan: gunakan petak besar dengan garis awal. Pengayaan: cuba silang pangkah tiga lapisan dan jelaskan perubahan tona."
        # Editorial print adaptation of the verified Senja Nan Indah source:
        # same artwork, medium, technique, printed pages, SK and SP.
        if (year,n) == (4,3):
            candidate.update(
                objective="Pada akhir PdP, murid dapat menghasilkan catan suasana senja dengan teknik basah atas basah.",
                evidence="Satu catan suasana senja dengan peralihan warna pada latar dan sekurang-kurangnya dua unsur ruang.",
                stage_titles=("Demonstrasi catan basah atas basah",
                              "Catan suasana senja", "Semakan karya dan PBD"),
                differentiation="Pemulihan: Guna lakaran dua lapis gunung dan cuba dua warna pada cebisan kertas. Pengayaan: Tambah siluet burung untuk menonjolkan suasana dan jelaskan kesannya.",
                safety="Gunakan cat air tidak toksik. Letakkan bekas air di tengah meja dan lap tumpahan segera.",
                pak="Banding hasil dua sapuan pada kertas lembap dan terangkan kesan peralihan warna.",
                stages={
                    "set induksi":"Guru tunjukkan catan senja pada BT ms 8–9. Murid kenal pasti warna langit dan objek di bahagian hadapan.",
                    "aktiviti 1":"Guru tunjuk cara melembapkan kertas dengan span tanpa membiarkan air bertakung. Murid uji dua sapuan cat air bersebelahan pada cebisan kertas lembap dan perhatikan peralihan warnanya.",
                    "aktiviti 2":"Murid lakar garis gunung secara nipis, lembapkan bahagian langit dan sapu dua warna supaya bertemu. Apabila latar tidak lagi terlalu basah, murid tambah gunung, burung atau unsur ruang hadapan tanpa mengaburkan bentuk.",
                    "pbd":"Guru semak peralihan warna dan dua unsur ruang melalui pemerhatian karya. Murid tunjuk bahagian yang menggunakan teknik basah atas basah.",
                    "penutup":"Murid sebut satu cara mengawal air semasa mencatan. Murid susun karya di ruang pengeringan dan kemas alatan.",
                })
        if second and year == 3 and n in (20,21,41,42):
            ms = "4–5" if n in (20,21) else "48–49"
            candidate["stages"]["aktiviti 1"] = (
                f"Guru terangkan bahawa BT ms {ms} menunjukkan projek persembahan gabungan. "
                "Untuk galeri Seni Visual ini, guru merujuk DSKP PSV ms 35–36 dan menunjukkan "
                + ("cara memilih karya, menyediakan kapsyen dan melakar pelan galeri."
                   if n in (20,41) else
                   "cara menerangkan karya, memberi ulasan membina dan menjaga ruang pameran.")
            )
            if n in (20,41):
                candidate["evidence"] = "Satu pelan galeri dan dua kapsyen yang sepadan dengan karya."
                candidate["stages"]["pbd"] = "Guru menyemak lokasi yang selamat, susunan karya pada pelan serta dua kapsyen yang tepat."
            else:
                candidate["evidence"] = "Satu penerangan karya sendiri, satu ulasan untuk rakan dan ruang pameran dikemaskan."
                candidate["stages"]["pbd"] = "Guru memerhati penerangan dan ulasan murid, kemudian menanda semakan kebersihan dan keselamatan."
        if (year,n) == (6,18):
            candidate["stages"]["aktiviti 1"] = candidate["stages"]["aktiviti 1"].replace("berancar", "berpancar")
        if (year,n) == (6,16):
            candidate["safety"] = (
                "Guru uji kelancaran model demonstrasi sebelum kelas dan sediakan paksi licin prasiap. "
                "Gunakan gam tidak panas; hentikan putaran jika komponen longgar."
            )
        if year == 3 and n in _Y3_STAGE_013_024:
            lines = _Y3_STAGE_013_024[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            if n in (13,14,15,16):
                candidate["artwork"] = "Serangga Kecil (mobail)"
            if n in (17,18,19):
                candidate.update(artwork="Hiasan warisan kadbod", technique="Asemblaj hiasan tidak berfungsi",
                    materials="Kadbod berbentuk bulat prapotong, rafia, gam sejuk, alas dan kad motif",
                    safety="Gunakan bahan tumpul dan gam sejuk. Hasil hanya untuk pameran, bukan permainan fizikal.",
                    objective={
                        17:"Murid merancang dua hiasan bulat dan menguji dua susunan jalinan rafia.",
                        18:"Murid menghasilkan hiasan kadbod bulat berjalin yang boleh dipamerkan.",
                        19:"Murid mengemas dan mengulas rupa serta jalinan pada hiasan kadbod.",
                    }[n], evidence={
                        17:"Dua lakaran bulat berlabel, dua sampel jalinan dan satu sebab pemilihan bahan.",
                        18:"Hiasan dua lapisan bertepi bulat, kemasan kemas dan corak rafia jelas.",
                        19:"Hiasan siap, dua istilah seni, satu ulasan rakan dan satu pembaikan.",
                    }[n])
                candidate["stages"]["set induksi"] = "Guru tunjukkan hiasan warisan berjalin. Murid mengenal satu rupa atau jalinan yang dapat dilihat."
        if year == 3 and n in _Y3_STAGE_025_033:
            lines = _Y3_STAGE_025_033[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                25: ("Murid memperkemas kolaj belon dan mengulas kontra warna serta jalinan.",
                     "Satu pembaikan tampalan, dua istilah seni yang tepat dan satu ulasan rakan.",
                     "Tunjukkan satu bucu untuk dibaiki; murid yang bersedia bandingkan jalinan kertas dan kain felt."),
                26: ("Murid membandingkan dua ketebalan garisan gurisan dan kesan kontra warna.",
                     "Dua sampel garisan berlabel halus dan tebal serta satu penerangan tentang kontra warna.",
                     "Beri petak berlapis siap; murid yang bersedia mencuba satu lagi pasangan warna."),
                27: ("Murid merancang susun atur motif merak dengan dua jenis garisan gurisan.",
                     "Lakaran berlabel, dua sampel garisan dan satu sebab memilih kedudukan motif.",
                     "Beri bentuk asas badan dan ekor; murid yang bersedia bandingkan dua kedudukan motif."),
                28: ("Murid menghasilkan panel gurisan motif merak pada kad ucapan lipat.",
                     "Motif lengkap, kontra dua warna yang jelas, tampalan kemas dan kad boleh dilipat.",
                     "Beri panel kecil berlapis siap; murid yang bersedia aplikasikan kedua-dua ketebalan garisan."),
                29: ("Murid mengemas kad dan menerangkan kesan garisan serta warna pada motif.",
                     "Kad boleh dilipat, satu pembaikan dapat ditunjukkan dan dua unsur seni diterangkan.",
                     "Beri kad kata kunci warna dan garisan; murid yang bersedia terangkan kesan perubahan sebelum dan selepas."),
                30: ("Murid membandingkan titisan halus dan kasar dalam dua sampel renjisan.",
                     "Dua sampel berlabel dan satu pemerhatian yang mengaitkan jarak atau daya dengan kesan jalinan.",
                     "Tandakan jarak berus pada alas; murid yang bersedia ulang percubaan dengan satu perubahan lain."),
                31: ("Murid menyediakan dua sampel renjisan dan merancang susunan empat panel terendak hiasan.",
                     "Dua helaian renjisan, satu pelan empat panel dengan bucu bertanda dan satu sebab memilih corak.",
                     "Beri pelan empat petak; murid yang bersedia jelaskan cara meneruskan corak antara dua sisi."),
                32: ("Murid mencantum empat panel renjisan menjadi model terendak hiasan yang stabil.",
                     "Empat panel bercorak dijajar dan model dapat berdiri pada meja rata tanpa sambungan elektrik.",
                     "Beri rangka prapasang; murid yang bersedia jelaskan satu cara mengekalkan penjajaran bucu."),
                33: ("Murid membaiki satu sambungan dan mengulas kesan jalinan pada terendak hiasan.",
                     "Satu sambungan dibaiki, model kekal stabil dan murid menerangkan satu kesan jalinan.",
                     "Beri pelekat penanda pada bucu; murid yang bersedia bandingkan jalinan antara dua panel."),
            }[n]
        if year == 3 and n in _Y3_STAGE_034_042:
            lines = _Y3_STAGE_034_042[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                34: ("Murid membandingkan jenis boneka dan meneroka jalinan serta imbangan untuk dua lakaran watak.",
                     "Dua lakaran, dua sampel jalinan dan satu penerangan kesan panjang tali.",
                     "Beri garis luar watak; murid yang bersedia membandingkan dua kedudukan anggota."),
                35: ("Murid melakar pelan boneka bertali dan menguji dua cara menyambung anggota.",
                     "Pelan berlabel badan, tangan dan kaki; dua percubaan cantuman dan satu sebab memilih bahan.",
                     "Beri templat badan pratebuk; murid yang bersedia bandingkan ketahanan dua sambungan."),
                36: ("Murid menghasilkan boneka tali dengan satu anggota yang boleh digerakkan.",
                     "Dua ikatan kukuh, felt ditampal kemas dan satu gerakan anggota dapat ditunjukkan.",
                     "Beri satu anggota prapasang; murid yang bersedia imbangkan satu lagi anggota."),
                37: ("Murid memperkemas boneka, menunjukkan satu gerakan dan mengulas bentuk serta jalinan.",
                     "Satu pembaikan, satu gerakan yang jelas dan penerangan bentuk serta jalinan.",
                     "Beri kad kata kunci dan latih satu gerakan; murid yang bersedia jelaskan hasil sebelum dan selepas."),
                38: ("Murid membandingkan dua susunan anyaman dan mengenal kesan jalinan serta ulangan.",
                     "Dua sampel sisipan dan satu penerangan tepat tentang ulangan corak serta jalinan.",
                     "Guna jalur lebar dengan baris pertama siap; murid yang bersedia jana satu variasi ulangan."),
                39: ("Murid menghasilkan alas mangkuk kertas menggunakan sisipan berselang-seli.",
                     "Alas menunjukkan dua warna, sisipan atas-bawah dan satu ulangan corak yang jelas.",
                     "Gunakan kertas dasar siap berselit; murid yang bersedia jelaskan cara membetulkan kesilapan urutan."),
                40: ("Murid mengemas alas anyaman dan menerangkan kelarai serta jalinan.",
                     "Alas melekat kemas pada tapak, satu jalur dibaiki dan dua istilah seni digunakan.",
                     "Tandakan satu jalur longgar; murid yang bersedia cadangkan satu cara mengukuhkan kemasan."),
                41: ("Murid menyediakan pelan galeri Seni Visual dan dua kapsyen yang sepadan dengan karya.",
                     "Satu pelan dengan laluan lapang, dua kapsyen tepat dan satu pembetulan selepas semakan rakan.",
                     "Sediakan templat pelan dan kapsyen; murid yang bersedia susun karya mengikut perbezaan teknik."),
                42: ("Murid menerangkan karya sendiri, mengulas karya rakan dan mengemas ruang galeri.",
                     "Satu teknik dan dua unsur seni diterangkan, satu ulasan khusus dan ruang dikemaskan.",
                     "Beri kad pemula ayat; murid yang bersedia berikan cadangan penambahbaikan yang boleh diuji."),
            }[n]
        if year == 4 and n in _Y4_STAGE_001_008:
            lines = _Y4_STAGE_001_008[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                1: ("Murid membandingkan dua kepekatan cat air pada kertas lembap dan menerangkan kesan ton.",
                    "Dua sampel berlabel serta satu penerangan yang menggunakan istilah ton dan ruang.",
                    "Beri dua petak lembap bertanda; murid yang bersedia uji satu kepekatan pertengahan."),
                2: ("Murid melakar suasana senja dengan tiga lapis ruang dan memilih cara sapuan.",
                    "Lakaran dengan tiga label, dua sampel sapuan dan satu alasan memilih sapuan.",
                    "Beri pelan tiga jalur ruang; murid yang bersedia uji kedudukan alternatif bagi siluet."),
                4: ("Murid memperkemas catan senja dan menerangkan peranan warna serta ruang.",
                    "Satu pembaikan ditunjukkan dan dua unsur seni diterangkan berdasarkan karya.",
                    "Beri kad isyarat warna dan ruang; murid yang bersedia terangkan perubahan kesan selepas kemasan."),
                5: ("Murid membandingkan dua susunan mozek dengan jarak kepingan yang berbeza.",
                    "Dua sampel dan penerangan menggunakan istilah rupa dan jalinan.",
                    "Beri bentuk kek cawan siap; murid yang bersedia cadangkan susunan baharu tanpa mengaburkan rupa."),
                6: ("Murid melakar kek cawan dan memilih dua jenis gulungan kertas bagi ruang berbeza.",
                    "Tiga bahagian dilabel, dua gulungan diuji dan satu alasan pemilihan dinyatakan.",
                    "Beri jalur lebar prapotong; murid yang bersedia bezakan kesan gulungan padat dan longgar."),
                7: ("Murid menghasilkan mozek kek cawan dengan bingkai dan gulungan kertas.",
                    "Bentuk kek cawan jelas, dua warna dan gulungan melekat kemas pada kad.",
                    "Beri rangka prapasang; murid yang bersedia rangka hiasan dengan prinsip kontra."),
                8: ("Murid membaiki mozek dan mengulas kesan jalinan serta kontra warna.",
                    "Satu pembaikan nyata dan satu ulasan yang menggunakan dua istilah seni.",
                    "Guru tunjuk satu kawasan untuk dibaiki; murid yang bersedia bandingkan kesan sebelum dan selepas."),
            }[n]
        if year == 4 and n in _Y4_STAGE_009_016:
            lines = _Y4_STAGE_009_016[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                9: ("Murid membandingkan rupa positif dan negatif pada dua cetakan stensil.",
                    "Dua cetakan motif dan satu penerangan tepat tentang rupa positif dan negatif.",
                    "Beri stensil bermotif besar; murid yang bersedia cadangkan satu perubahan untuk menajamkan tepi cetakan."),
                10: ("Murid menguji dua susunan stensil dan memilih satu corak bagi kain.",
                    "Dua pelan ringkas, dua percubaan cetakan dan satu sebab memilih jarak motif.",
                    "Beri titik panduan ulangan; murid yang bersedia cuba jarak berlainan dan jelaskan kesannya."),
                11: ("Murid menghasilkan corak stensil berulang yang jelas pada kemeja-T.",
                    "Motif berulang dengan tepi jelas; murid menerangkan satu cara mengawal cat.",
                    "Beri tanda titik mula; murid yang bersedia kekalkan jarak dengan menggunakan panduan sendiri."),
                12: ("Murid membina beg daripada kemeja-T bercorak dan mengulas rupa serta ulangan corak.",
                    "Tapak diuji dengan satu bahan ringan, satu semakan ikatan dan dua istilah seni digunakan.",
                    "Sediakan satu ikatan contoh; murid yang bersedia cadangkan satu kemasan yang tidak menutup corak."),
                13: ("Murid membandingkan dua susunan kelopak dan mengenal bentuk serta imbangan asemblaj.",
                    "Dua susunan, satu lakaran berlabel dan satu penerangan tentang bentuk serta imbangan.",
                    "Beri garis panduan bulat; murid yang bersedia cipta susunan berbeza tanpa menjejaskan imbangan."),
                14: ("Murid menyediakan pelan kepala bunga berdasarkan dua percubaan susunan kelopak.",
                    "Dua corak percubaan, pelan berlabel dan alasan memilih bentuk pusat bunga.",
                    "Beri titik jarak panduan; murid yang bersedia banding kesan penggunaan dua saiz kelopak."),
                15: ("Murid mencantum kepala bunga asemblaj yang menunjukkan imbangan kelopak.",
                    "Pusat dan kelopak bercantum kemas serta satu sambungan diperiksa dan dibaiki jika longgar.",
                    "Gunakan cakera bertanda; murid yang bersedia menerangkan cara mengekalkan jarak kelopak."),
                16: ("Murid memasang bunga pada tapak stabil dan menerangkan bentuk serta imbangan karya.",
                    "Tapak stabil, satu semakan atau pembaikan cantuman, dan dua istilah seni digunakan.",
                    "Tandakan satu lokasi sambungan; murid yang bersedia jelaskan kesan kedudukan daun terhadap imbangan."),
            }[n]
        if year == 4 and n in _Y4_STAGE_017_024:
            lines = _Y4_STAGE_017_024[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                17: ("Murid membandingkan bentuk cawan dan piring melalui dua sampel tampalan.",
                     "Dua sampel, satu lakaran berlabel serta istilah bentuk dan imbangan digunakan.",
                     "Beri lakaran asas; murid yang bersedia banding kesan lebar jalur pada permukaan acuan."),
                18: ("Murid membina dua model hiasan kertas berlapis yang sedia dikeringkan.",
                     "Model cawan dan piring berlapis dengan sambungan ditindih dan diratakan.",
                     "Beri jalur prapotong dan acuan beralas; murid yang bersedia menerangkan satu cara mengelakkan celah."),
                19: ("Murid mengemas set hiasan serta mengulas bentuk dan imbangan karya.",
                     "Satu pembaikan dapat ditunjukkan; model stabil dan dua istilah seni diterangkan.",
                     "Tandakan satu tepi untuk dibaiki; murid yang bersedia bandingkan kestabilan dua bentuk tapak."),
                20: ("Murid merancang galeri tiga karya dengan pelan lokasi, kapsyen dan promosi ringkas.",
                     "Tiga karya, dua kapsyen media atau teknik, satu pelan laluan lapang dan satu poster ringkas.",
                     "Beri rangka kapsyen; murid yang bersedia susun karya mengikut teknik dan terangkan pilihannya."),
                21: ("Murid mengendalikan pameran mini, menjelaskan karya dan menjaga ruang galeri.",
                     "Tiga karya dipamer dengan selamat, satu penerangan teknik, satu ulasan rakan dan senarai semak lengkap.",
                     "Beri kad pemula ulasan; murid yang bersedia cadangkan susun atur yang lebih mudah dilawati."),
                22: ("Murid membandingkan dua reka letak poster dan memilih komposisi yang jelas.",
                     "Dua susunan imej dan tajuk, serta penerangan menggunakan ruang dan penegasan.",
                     "Beri kad gambar dan tajuk siap; murid yang bersedia cuba satu jarak bacaan lagi."),
                23: ("Murid memilih komposisi poster berdasarkan dua lakaran dan percubaan ton.",
                     "Dua lakaran berlabel, tajuk berwarna dan satu ujian ton arang di atas alas.",
                     "Beri dua templat susun atur; murid yang bersedia cadangkan cara menyerlahkan tajuk tanpa menambah teks."),
                24: ("Murid menghasilkan poster Larian Ria melalui lukisan, montaj dan maklumat acara.",
                     "Tajuk boleh dibaca, kesan ton jelas, dua imej larian dan maklumat acara tidak terlindung.",
                     "Beri panduan ruang tajuk dan maklumat; murid yang bersedia reka variasi kontras supaya tajuk lebih jelas."),
            }[n]
            if n in (17,18,19):
                candidate["safety"] = "Gunakan bahan bersih dan gam tidak toksik. Model hiasan sahaja, bukan untuk makanan atau minuman."
            if n in (23,24):
                candidate["safety"] = "Gunakan arang di atas alas dengan pengudaraan baik; jangan tiup habuk. Guru sediakan imej prapotong jika perlu."
        if year == 4 and n in _Y4_STAGE_025_032:
            lines = _Y4_STAGE_025_032[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                25: ("Murid mengemas poster dan menerangkan cara tajuk serta imej menyampaikan mesej hidup aktif.",
                     "Satu pembaikan nyata, satu ulasan rakan, penggunaan dua istilah visual dan penerangan mesej.",
                     "Beri penanda ruang yang perlu dibetulkan; murid yang bersedia bandingkan keterbacaan sebelum dan selepas."),
                26: ("Murid membandingkan dua jalinan yang terhasil daripada dua bahan pada blok kolograf.",
                     "Dua blok dan cetakan berlabel, serta satu pemerhatian tepat tentang rupa.",
                     "Beri blok asas prasiap; murid yang bersedia mencuba satu lagi bahan bersih."),
                27: ("Murid menyediakan blok kolograf hidupan laut menggunakan dua bahan timbul.",
                     "Satu lakaran berlabel dan satu blok dengan dua jalinan yang melekat kukuh.",
                     "Sediakan motif besar prapotong; murid yang bersedia jelaskan kesan ruang antara motif."),
                28: ("Murid mencetak hidupan laut dengan dua jalinan serta sapuan dan tekanan yang sekata.",
                     "Satu cetakan lengkap yang menunjukkan rupa hidupan laut dan dua jalinan yang jelas.",
                     "Beri petak latihan tekanan; murid yang bersedia buat perbandingan antara dua cetakan."),
                29: ("Murid mengemas cetakan kolograf dan memberi ulasan tentang jalinan serta tekanan.",
                     "Satu cetakan kemas, dua jalinan dikenal pasti dan satu cadangan pembaikan.",
                     "Beri pemula ayat ulasan; murid yang bersedia cadangkan cara menambah kejelasan cetakan."),
                30: ("Murid membandingkan dua corak pualaman dari segi garisan dan kontra warna.",
                     "Dua sampel berlabel dan satu penerangan tepat tentang garisan serta kontra.",
                     "Beri medium siap dalam dulang cetek; murid yang bersedia bandingkan jarak titisan kedua-dua warna."),
                31: ("Murid merancang kedudukan corak dan menguji pilihan warna pada cetakan pualaman.",
                     "Lakaran panel, satu cetakan ujian dan satu sebab memilih gabungan warna.",
                     "Beri kad dua palet warna; murid yang bersedia bandingkan susunan corak di tengah dan di tepi."),
                32: ("Murid menyiapkan panel pualaman yang menunjukkan kontra dua warna.",
                     "Panel berlabel, corak serta kontra jelas dan satu cara mengelakkan comot diterangkan.",
                     "Beri panel kecil untuk ditekap; murid yang bersedia pilih bahagian corak yang paling menyerlah."),
            }[n]
        if year == 4 and n in _Y4_STAGE_033_042:
            lines = _Y4_STAGE_033_042[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                33: ("Murid membentuk pemegang bercorak pualaman dan menguji kestabilannya dengan model kadbod.",
                     "Pemegang kemas, stabil dengan model ringan, satu pembaikan dan dua unsur seni diterangkan.",
                     "Beri garisan lipatan dan komponen prapotong; murid yang bersedia bandingkan dua kedudukan sokongan."),
                34: ("Murid membandingkan dua susunan diorama mengikut ruang hadapan, tengah dan belakang.",
                     "Dua lakaran berlabel, dua miniatur diuji dan satu alasan susun atur.",
                     "Beri grid tiga ruang; murid yang bersedia terangkan perubahan apabila saiz miniatur ditukar."),
                35: ("Murid menyiapkan latar dan menghasilkan dua miniatur Kota Ceria dengan teknik berbeza.",
                     "Latar, dua miniatur berlabel dan satu keputusan daripada ujian susunan.",
                     "Sediakan sebahagian bentuk prapotong; murid yang bersedia terangkan kesan beza ketinggian."),
                36: ("Murid membina diorama dengan tiga miniatur yang menunjukkan kedalaman ruang.",
                     "Latar siap, tiga miniatur bercantum dan ruang hadapan, tengah serta belakang jelas.",
                     "Beri penanda kedudukan; murid yang bersedia terangkan cara mengelakkan pertindihan berlebihan."),
                37: ("Murid mengemas diorama dan menerangkan bagaimana bentuk dan ruang mewujudkan kedalaman.",
                     "Diorama stabil, satu pembaikan nyata, dua istilah seni dan satu ulasan rakan.",
                     "Beri kad kata kunci bentuk dan ruang; murid yang bersedia terangkan perubahan sebelum dan selepas."),
                38: ("Murid membezakan ukiran timbul dan menguji dua alur cetek pada sabun dengan alat tumpul.",
                     "Dua ciri ukiran timbul, lakaran kemboja dan dua sampel alur yang menunjukkan jalinan.",
                     "Beri motif mudah dan cebisan sabun lembut; murid yang bersedia banding kesan dua alur cetek."),
                39: ("Murid menghasilkan kemboja timbul pada sabun dan menyiapkannya sebagai cenderamata.",
                     "Kelopak jelas lebih tinggi daripada latar, sisa telah dibersihkan dan balutan kemas.",
                     "Guna motif kelopak besar; murid yang bersedia terangkan cara menonjolkan kelopak tanpa alur dalam."),
                40: ("Murid mengemas ukiran dan mengulas jalinan, penegasan serta kaitan motif dengan hiasan.",
                     "Satu pembaikan, balutan kemas, dua istilah seni dan satu kaitan dengan hiasan tradisional.",
                     "Beri kad contoh jalinan dan penegasan; murid yang bersedia bandingkan motif yang sama pada dua bahan."),
                41: ("Murid merancang galeri tiga karya beserta kapsyen, pelan dan promosi.",
                     "Tiga karya, dua kapsyen tepat, pelan laluan lapang dan poster ringkas.",
                     "Beri templat kapsyen dan pelan; murid yang bersedia cadang urutan karya untuk pengunjung."),
                42: ("Murid mempamerkan karya, membuat apresiasi dan mengurus pemulangan bahan.",
                     "Tiga karya dipamer dengan selamat, satu ulasan bahasa seni dan senarai semak lengkap.",
                     "Beri kad pemula ulasan; murid yang bersedia cadangkan satu perubahan untuk pameran seterusnya."),
            }[n]
        if year == 5 and n in _Y5_STAGE_001_008:
            lines = _Y5_STAGE_001_008[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                1: ("Murid membandingkan dua capan dan menggunakan dua garisan pada lakaran angsa.",
                    "Dua sampel capan berlabel, dua garisan dan satu sebab memilih jalinan latar.",
                    "Beri bentuk angsa ringkas untuk dicontohi; murid yang bersedia uji jarak antara dua cap."),
                2: ("Murid memilih antara dua susunan lakaran angsa dengan dua kesan capan.",
                    "Lakaran pilihan berlabel badan, sayap dan latar, dua sampel dan satu sebab pemilihan.",
                    "Beri dua susunan asas; murid yang bersedia terangkan bagaimana imbangan berubah."),
                3: ("Murid menghasilkan lukisan angsa dengan kontur jelas serta dua kesan capan pada latar.",
                    "Rupa angsa jelas, dua bahan capan digunakan dan satu kesan cap dijelaskan.",
                    "Beri garis kontur panduan dan cebisan latihan; murid yang bersedia pelbagaikan jarak cap pada latar."),
                4: ("Murid mengemas karya angsa dan menerangkan kesan garisan serta jalinan.",
                    "Karya berbingkai, satu pembaikan, dua garisan jelas dan dua istilah seni tepat.",
                    "Beri bingkai kad prapotong; murid yang bersedia terangkan perbezaan sebelum dan selepas kemasan."),
                5: ("Murid meneroka tajuk dan montaj serta memilih slogan menjaga habitat ikan bayan.",
                    "Dua percubaan, dua istilah seni tentang susun atur dan satu slogan yang jelas.",
                    "Beri beberapa imej dan kata kerja pilihan; murid yang bersedia bandingkan dua kedudukan tajuk."),
                6: ("Murid menguji dua susunan montaj dan memilih satu reka letak poster.",
                    "Dua percubaan, lakaran dengan tiga label dan satu sebab pemilihan reka letak.",
                    "Beri kad imej prapotong; murid yang bersedia tunjuk bagaimana saiz tajuk mengubah penegasan."),
                7: ("Murid menghasilkan poster montaj ikan bayan dengan slogan menjaga habitat.",
                    "Tajuk boleh dibaca, imej ikan menyerlah, ada imej habitat dan slogan berkaitan.",
                    "Beri panduan ruang tajuk dan imej; murid yang bersedia jelaskan cara mengekalkan penegasan."),
                8: ("Murid mengemas poster dan menilai ruang serta penegasan semasa galeri.",
                    "Satu pembaikan nyata, dua istilah seni yang tepat dan satu cadangan membina.",
                    "Beri kad pemula ulasan; murid yang bersedia bandingkan keterbacaan poster selepas perubahan."),
            }[n]
        if year == 5 and n in _Y5_STAGE_009_016:
            lines = _Y5_STAGE_009_016[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                9: ("Murid membandingkan dua ulangan motif kapal layar dan kesan pasangan warna.",
                    "Dua susunan, satu unit ulangan ditunjukkan serta istilah ulangan dan kontra.",
                    "Beri kad motif siap; murid yang bersedia terangkan kesan menukar arah ulangan."),
                10: ("Murid menguji potongan dan koyakan sebelum memilih komposisi kolaj.",
                     "Dua sampel motif dengan tepi berbeza, lakaran berlabel dan satu sebab memilih teknik.",
                     "Guna bentuk besar; murid yang bersedia bandingkan kesan tepi koyak pada dua jenis kertas."),
                11: ("Murid menghasilkan kolaj kapal layar dengan ulangan yang jelas.",
                     "Tiga motif berulang, satu pasangan warna yang kontras dan tampalan kemas.",
                     "Beri tiga tempat panduan; murid yang bersedia ubah jarak motif tanpa mengganggu ulangan."),
                12: ("Murid memasang jaket kolaj yang boleh dibuka dan mengulas coraknya.",
                     "Jaket sesuai pada buku, satu pembaikan dan dua istilah seni digunakan.",
                     "Beri garisan lipatan; murid yang bersedia cadangkan cara menjaga bukaan buku."),
                13: ("Murid membandingkan bentuk dan imbangan melalui dua pelan relief pameran.",
                     "Dua lakaran, dua percubaan susun kad dan satu penerangan bentuk serta imbangan.",
                     "Beri kad rupa prapotong; murid yang bersedia cuba susunan tidak simetri."),
                14: ("Murid menyediakan pelan relief angkasa berdasarkan dua ujian cantuman kad.",
                     "Dua sampel, lakaran berlabel bentuk dan jalinan, serta satu sebab memilih bahan.",
                     "Beri papan bertanda; murid yang bersedia bandingkan bayang kad satu dan dua lapis."),
                15: ("Murid menghasilkan relief angkasa tetap pada papan dengan bentuk timbul.",
                     "Dua rupa ditonjolkan, lapisan kad stabil pada papan dan tampalan kemas.",
                     "Beri bentuk kad prapotong; murid yang bersedia terangkan kesan penegasan dengan latar berbeza."),
                16: ("Murid mengemas relief angkasa dan mengulas bentuk serta kontra warna.",
                     "Satu pembaikan, tampalan kekal kemas dan dua istilah seni diterangkan.",
                     "Beri kad kata kunci bentuk dan kontra; murid yang bersedia banding beza sebelum dan selepas."),
            }[n]
            if n in (13,14,15,16):
                candidate.update(artwork="Relief papan Misi Angkasa",
                    technique="Asemblaj kadbod berlapis untuk pameran",
                    materials="Kad berwarna prapotong, kadbod rata, kertas bertekstur, gam sejuk, pensel dan alas",
                    safety="Reka bentuk hiasan tetap pada papan. Tiada pelancaran, bahan bakar atau komponen bergerak. Gunakan gam tidak toksik.")
                candidate["stages"]["set induksi"]="Guru kaitkan tema buku dengan adaptasi relief pameran. Murid kenal satu rupa geometri yang sesuai."
        if year == 5 and n in _Y5_STAGE_017_024:
            lines = _Y5_STAGE_017_024[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                17: ('Murid membezakan picitan dan lingkaran melalui dua sampel tembikar.', 'Dua sampel berlabel, satu lakaran tapak dan satu sebab pemilihan teknik.', 'Beri doh prabentuk; murid yang bersedia bandingkan bentuk bibir.'),
                18: ('Murid membina asas pasu mini menggunakan teknik lingkaran.', 'Tapak rata, sekurang-kurangnya tiga lingkaran dan satu sambungan dibaiki.', 'Beri gulungan doh siap; murid yang bersedia ubah tinggi sambil menjaga kestabilan.'),
                19: ('Murid menghias pasu dengan corak timbul dan terapan.', 'Satu motif timbul, satu jalur terapan dan penggunaan dua istilah yang tepat.', 'Beri motif prabentuk; murid yang bersedia mengulang motif dengan sela sekata.'),
                20: ('Murid merancang pameran seni penggal pertama secara berkumpulan.', 'Satu pelan laluan, dua kapsyen tepat dan tugasan setiap ahli direkod.', 'Beri templat kapsyen; murid yang bersedia bandingkan dua pelan laluan.'),
                21: ('Murid mempamerkan karya dan mengulas teknik serta unsur visual.', 'Penerangan satu teknik dan satu unsur visual, satu respons direkod dan ruang dikemas.', 'Beri kad kata kunci; murid yang bersedia pertimbang respons pelawat.'),
                22: ('Murid membezakan kesan gurisan dan kolaj untuk imej pungguk.', 'Satu sampel setiap teknik dan penggunaan istilah garisan serta jalinan.', 'Sediakan latar pastel; murid yang bersedia banding kesan dua jenis kertas.'),
                23: ('Murid merancang komposisi pungguk dan bulan dengan kontra yang jelas.', 'Dua lakaran berlabel dan satu sebab pemilihan warna gelap-terang.', 'Beri kepingan bentuk prapotong; murid yang bersedia cuba pertukaran saiz bulan.'),
                24: ('Murid membina karya pungguk yang menggabungkan gurisan dengan kolaj.', 'Rupa pungguk jelas, dua jenis garisan gurisan dan dua unsur kolaj melekat.', 'Beri rangka rupa pungguk; murid yang bersedia laraskan kontra di sekeliling bulan.'),
            }[n]
        if year == 5 and n in _Y5_STAGE_025_032:
            lines = _Y5_STAGE_025_032[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                25: ('Murid mengemas dan mengulas karya gabungan gurisan dan kolaj.', 'Satu kemasan dibuat, satu jalinan dan satu kontra warna diterangkan.', 'Beri kad kata kunci; murid yang bersedia banding dua pilihan kemasan.'),
                26: ('Murid membezakan teknik catan bunga dengan mozek pada bingkai.', 'Dua ujian sapuan dan satu susunan bingkai diterangkan.', 'Beri rupa bunga asas; murid yang bersedia cuba dua sela mozek.'),
                27: ('Murid merancang catan kekwa serta susunan mozek untuk bingkai.', 'Dua lakaran, dua tona dan satu sempadan bingkai ditanda.', 'Beri dua templat komposisi; murid yang bersedia terangkan kesan menukar saiz bunga.'),
                28: ('Murid menghasilkan komposisi catan kekwa dan menyediakan ruang bingkai.', 'Bunga dan daun dicat, dua tona jelas dan ruang mozek dikekalkan.', 'Beri potongan daun besar; murid yang bersedia seimbangkan bunga utama dan latar.'),
                29: ('Murid melengkapkan mozek bingkai dan mengulas karya catan.', 'Mozek di bingkai, dua unsur seni dikenal pasti dan satu kemasan dibuat.', 'Beri kepingan kad besar; murid yang bersedia banding dua susunan mozek.'),
                30: ('Murid membandingkan dua kesan susunan titisan cat air.', 'Dua petak rapat dan jarang berlabel serta satu sebab pemilihan.', 'Beri dua petak bertanda; murid yang bersedia cuba sela tambahan.'),
                31: ('Murid memilih pola titisan berdasarkan perbandingan dua petak ujian.', 'Dua petak ujian, pola berzon dan satu alasan berdasarkan pemerhatian.', 'Beri garis sempadan zon; murid yang bersedia cadang susunan titik berulang.'),
                32: ('Murid menghasilkan panel bingkai dengan dua zon titisan terancang.', 'Kedua-dua zon dapat dibezakan dan ruang gambar kekal bersih.', 'Beri pelindung ruang gambar; murid yang bersedia laraskan kontra warna.'),
            }[n]
            if n in (26,27,28,29):
                candidate["materials"] = "Buku Teks, kertas tebal, cat air tidak toksik, berus, kad warna prapotong, gam dan alas"
                candidate["safety"] = "Gunakan cebisan kad bersih sebagai ganti cangkerang. Awasi penggunaan gunting bermata bulat."
            if n in (30,31,32):
                candidate["materials"] = "Buku Teks, cat air tidak toksik, pipet plastik, kertas tebal, alas dan templat panel"
                candidate["safety"] = "Gunakan cat air dengan pipet plastik, tanpa lilin atau bahan panas. Jangan gunakan pipet dengan mulut."
        if year == 5 and n in _Y5_STAGE_033_042:
            lines = _Y5_STAGE_033_042[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                33: ('Murid memasang bingkai titisan dan menerangkan dua kesan seni.', 'Bingkai tegak, satu pembaikan dibuat serta jalinan dan warna diterangkan.', 'Beri templat lipatan; murid yang bersedia banding dua kedudukan penyangga.'),
                34: ('Murid memerihal bentuk dan imbangan arca stabail kucing.', 'Dua lakaran dari sudut berbeza dan satu pilihan tapak beralasan.', 'Beri kad bentuk kucing; murid yang bersedia banding dua susunan badan.'),
                35: ('Murid merancang kedudukan arca dan cantuman bagi tapak stabail.', 'Dua percubaan tapak, satu lakaran sisi dan titik cantuman ditanda.', 'Beri tapak bertanda; murid yang bersedia laras kedudukan untuk menambah kestabilan.'),
                36: ('Murid membina arca stabail kucing daripada komponen prapotong.', 'Komponen lengkap, arca berdiri sepuluh saat dan satu cantuman diperiksa.', 'Beri bahagian berlabel; murid yang bersedia jelaskan fungsi tapak yang lebih lebar.'),
                37: ('Murid mengemas arca stabail dan mengulas kesan bentuk serta imbangan.', 'Tapak berlapis stabil, satu pembaikan dibuat dan dua istilah seni digunakan.', 'Beri lapisan besar; murid yang bersedia banding dua hiasan ringan.'),
                38: ('Murid meneroka rupa motif kemboja dan kesan benang hias di atas mempulur.', 'Dua susunan benang, tiga bahagian berlabel dan satu sebab memilih corak.', 'Beri motif prapotong; murid yang bersedia banding dua warna latar.'),
                39: ('Murid menghasilkan bahagian awal tekat dengan benang di atas mempulur.', 'Satu kelopak dihias, aturan bahan tepat dan satu amalan selamat ditunjukkan.', 'Beri bahan berlubang sedia ada; murid yang bersedia capai susunan benang sekata.'),
                40: ('Murid mengemas motif tekat dan mengaitkannya dengan hiasan tradisional.', 'Hujung benang kemas, satu pembaikan dan satu kegunaan hiasan diterangkan.', 'Beri kad soalan; murid yang bersedia terangkan kesan menukar warna latar.'),
                41: ('Murid menyediakan pelan pameran untuk karya daripada teknik yang berlainan.', 'Laluan lapang, dua kapsyen tepat dan pembahagian tugas direkod.', 'Beri templat pelan; murid yang bersedia cadang kedudukan alternatif untuk arca.'),
                42: ('Murid mengendalikan pameran, mengulas karya dan menyimpan bahan.', 'Dua teknik diterangkan, satu ulasan direkod dan inventori akhir disemak.', 'Beri kad fasilitator; murid yang bersedia cadang sebab di sebalik perubahan pameran.'),
            }[n]
        if year == 6 and n in _Y6_STAGE_001_009:
            lines = _Y6_STAGE_001_009[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                1: ('Murid mengenal tiga istilah visual melalui kajian rupa kaktus.', 'Kad berisi tiga istilah tepat dan satu bukti pada lakaran.', 'Beri pilihan istilah bergambar; murid yang bersedia banding dua susunan pertindihan.'),
                2: ('Murid membandingkan media melalui dua lakaran alat tulis.', 'Dua media berlabel, dua jenis garis kelihatan dan satu sebab pilihan.', 'Beri objek besar dengan kontur jelas; murid yang bersedia cuba kepadatan garis berbeza.'),
                4: ('Murid mengenal pasti bentuk, imbangan dan kontra pada arca.', 'Tiga label tepat dan satu alasan tentang imbangan atau kontra pada susunan yang dilakar.', 'Beri imej bertanda awal; murid yang bersedia banding imbangan simetri dengan tidak simetri.'),
                7: ('Murid menerangkan ruang ilusi melalui pemerhatian dua imej.', 'Tiga label bahasa seni dan satu penerangan tentang ruang ditunjukkan.', 'Beri kad hadapan dan belakang; murid yang bersedia terangkan kesan menukar saiz objek.'),
                8: ('Murid membezakan jalinan tampak dan sentuh melalui capan serta kolaj.', 'Dua sampel berlabel dan satu alasan tentang kesan pemilihan bahan.', 'Beri bahan prapotong; murid yang bersedia banding dua jalinan sentuh.'),
                9: ('Murid menghasilkan montaj kaktus dengan lapisan dan jalinan.', 'Sekurang-kurangnya dua lapisan kelihatan dan satu kesan visual diterangkan.', 'Beri rupa kaktus prapotong; murid yang bersedia banding dua kedudukan lapisan.'),
            }[n]
        if year == 6 and n in _Y6_STAGE_010_013:
            lines = _Y6_STAGE_010_013[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                10: ('Murid mengenal fungsi dan memilih inspirasi untuk prototaip kotak kad.', 'Peta idea dengan dua rujukan rupa, dua fungsi dan satu pilihan media.', 'Beri kad contoh rupa dan fungsi; murid yang bersedia banding dua bentuk penutup.'),
                11: ('Murid merancang reka letak kotak dan membina urutan kerja.', 'Dua lakaran berlabel, satu justifikasi imbangan dan urutan tiga langkah.', 'Beri templat tab; murid yang bersedia terangkan kesan mengubah tempat motif.'),
                12: ('Murid membina prototaip pembungkusan 3D dengan lipatan dan cantuman.', 'Penutup boleh dibuka, dua teknik jelas serta satu lipatan atau tab dibaiki.', 'Beri kad pragarisan; murid yang bersedia kukuhkan satu tab tanpa menutup penutup.'),
                13: ('Murid menyusun folio dan mengulas hasil akhir dengan bahasa seni.', 'Lima bahagian folio, gambar atau lakaran akhir dan dua istilah tepat dalam ulasan.', 'Beri tab folio; murid yang bersedia banding lakaran awal dengan hasil akhir.'),
            }[n]
            candidate["safety"] = "Prototaip seni sahaja, tidak untuk menyimpan makanan. Gunakan gam sejuk dan gunting bermata bulat."
        if year == 6 and n in _Y6_STAGE_014_017:
            lines = _Y6_STAGE_014_017[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                14: ('Murid merancang dua susunan arca koi berputar di atas tapak.', 'Dua susunan, kedudukan roda dan dua fungsi komponen dicatat.', 'Beri kad komponen; murid yang bersedia banding ruang bebas bagi dua tapak.'),
                15: ('Murid memilih pelan tapak berdasarkan kedudukan roda dan imbangan.', 'Dua pandangan berlabel, satu pelan terpilih dan satu alasan berdasarkan ujian.', 'Beri templat sisi dan atas; murid yang bersedia nyatakan kesan meletakkan ikan lebih ke tepi.'),
                16: ('Murid menghasilkan arca koi dengan roda prasiap dan tapak dicat.', 'Ikan jelas, dua teknik digunakan serta roda berpusing perlahan tanpa menyentuh tepi.', 'Beri bentuk ikan prapotong; murid yang bersedia terangkan kesan pemilihan kedudukan pada imbangan.'),
                17: ('Murid menyusun folio karya arca koi dan mengulas fungsi serta bahasa seni.', 'Lima bahagian folio, imej akhir, dua istilah seni dan satu penerangan tentang fungsi roda.', 'Beri tab folio dan kad istilah; murid yang bersedia banding pelan awal dengan karya akhir.'),
            }[n]
            candidate["safety"] = "Gunakan roda prasiap guru dan gam sejuk. Putaran perlahan di atas meja dengan pengawasan."
        if year == 6 and n in _Y6_STAGE_018_022:
            lines = _Y6_STAGE_018_022[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                18: ('Murid menerangkan penggunaan rupa dan harmoni dalam dua susunan sisik ikan.', 'Dua jalur corak, tiga istilah berlabel dan satu penerangan ulangan.', 'Beri bentuk separa bulat prasiap; murid yang bersedia banding dua padanan warna.'),
                19: ('Murid menunjukkan ritma dan ruang ilusi melalui dua susunan rupa.', 'Satu corak alun, satu corak pancar dan satu alasan berkaitan saiz atau garisan.', 'Beri garisan panduan; murid yang bersedia tambah sela yang berubah secara teratur.'),
                20: ('Murid menghasilkan motif lemon berteknik resis dan membina model dompet.', 'Motif berselang, kesan resis dan kontra jelas serta penutup berfungsi.', 'Beri corak kering dan templat lipatan; murid yang bersedia laraskan jarak antara motif.'),
                22: ('Murid membandingkan kesan lipatan kipas dengan lipatan berpusat dalam celupan.', 'Dua sampel berlabel serta satu alasan memilih corak untuk produk.', 'Beri kain prailipat; murid yang bersedia banding jarak ikatan pada corak kipas.'),
            }[n]
        if year == 6 and n in _Y6_STAGE_024_042:
            lines = _Y6_STAGE_024_042[n]
            candidate["stage_titles"] = ("Penerangan dan eksplorasi", "Amali murid", "Pengukuhan dan pentaksiran")
            for i, stage in enumerate(("aktiviti 1", "aktiviti 2", "pbd")):
                candidate["stages"][stage] = " ".join(lines[2*i:2*i+2])
            candidate["objective"], candidate["evidence"], candidate["differentiation"] = {
                24: ('Murid merancang pameran penggal satu dengan pelan dan pembahagian tugas.', 'Pelan laluan, satu kapsyen tepat, inventori karya dan tugasan direkod.', 'Beri templat pelan; murid yang bersedia banding dua kedudukan meja.'),
                25: ('Murid mengendalikan pameran dan menghuraikan karya sendiri.', 'Satu teknik dan dua unsur seni diterangkan serta satu ulasan pelawat direkod.', 'Beri kad kata kunci; murid yang bersedia respons terhadap ulasan pelawat.'),
                26: ('Murid mengurus penutupan galeri dan menilai perancangan pameran.', 'Inventori lengkap, ruang dikemas dan dua catatan individu dibuat.', 'Beri kad tugasan; murid yang bersedia banding peranan sebelum dan selepas pameran.'),
                27: ('Murid membezakan ciri seni pada loket dan pending serta menerangkan fungsi hiasan.', 'Dua lakaran, tiga istilah tepat dan satu contoh fungsi yang diterangkan.', 'Beri rangka motif; murid yang bersedia banding dua variasi reka letak.'),
                31: ('Murid merancang susunan motif cerminan untuk model hiasan wau.', 'Dua susunan cerminan berlabel, satu kajian warna dan satu sebab pilihan.', 'Beri templat paksi; murid yang bersedia banding dua ruang antara motif.'),
                40: ('Murid menyediakan pelan pameran penggal dua dengan bukti proses karya.', 'Pelan lokasi, senarai karya, kapsyen media-teknik dan peranan ahli direkod.', 'Beri contoh kapsyen; murid yang bersedia pilih foto paling tepat bagi satu perubahan karya.'),
                41: ('Murid menggunakan buku foto untuk menerangkan karya kepada pelawat.', 'Satu teknik, dua unsur seni dan satu respons pelawat direkod.', 'Beri kad soalan; murid yang bersedia banding foto proses dengan hasil akhir.'),
                42: ('Murid menutup pameran dengan inventori, dokumentasi dan refleksi yang teratur.', 'Alat lengkap, ruang dikemas, kapsyen disusun dan dua catatan individu dibuat.', 'Beri senarai semak bergambar; murid yang bersedia cadang satu pembaikan dokumentasi.'),
            }[n]
        return candidate
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError, csv.Error):
        return None

def fields(r):
    return [{"label": lab, "value": val} for lab,val in [
        *([("Tajuk Karya", r["artwork"])] if r.get("artwork") else []),
        ("Standard Kandungan", r["standard_descriptions"]["sk"]),
        ("Standard Pembelajaran", r["standard_descriptions"]["sp"]),
        ("Objektif Pembelajaran",_print(r["objective"])),
        ("Kriteria Kejayaan",_print(r["evidence"])),
        ("Pentaksiran",_print(r["stages"]["pbd"])),
        ("BBM",_print(r["materials"])),
        ("Rujukan Buku Teks",r["book"] if re.search(r"\b(?:ms|muka surat)\b",r["book"],re.I) else "Muka surat "+r["book"]),
        *[(key.title(),_print(r["stages"][key])) for key in _STAGE_NAMES if key != "pbd"],
        ("Pemulihan / Pengayaan", _print(r["differentiation"])),
        ("Keselamatan",_print(r["safety"])),
    ]]

def _sentences(text):
    return re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ŷ])", _print(text))

def render_word(r, target, teacher=None):
    from docx import Document
    from docx.shared import Cm, Pt
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from web.kp2027_bm_premium_candidate_20261204 import _table, _p, _xml, _gap
    from docx.oxml.ns import qn
    teacher = dict(teacher or {})
    if teacher.get("date"):
        dt = date.fromisoformat(teacher["date"])
        teacher["date"], teacher["day"] = dt.strftime("%d/%m/%Y"), _DAY_NAMES[dt.weekday()]
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.25)
    sec.top_margin, sec.bottom_margin = Cm(1.2), Cm(1.15)
    d.styles["Normal"].font.name = "Arial"
    d.styles["Normal"].font.size = Pt(9)
    d.styles["Normal"].paragraph_format.space_after = Pt(0)
    title = d.add_paragraph()
    title.alignment = 1
    title.paragraph_format.space_after = Pt(8)
    run = title.add_run("RANCANGAN PENGAJARAN HARIAN")
    run.bold, run.font.size = True, Pt(14)

    palette = "F2EAF6"
    def shade(cell):
        pr=cell._tc.get_or_add_tcPr()
        fill=pr.find(qn("w:shd"))
        if fill is None:
            _xml(pr,"shd",{"fill":palette})
        else:
            fill.set(qn("w:fill"),palette)
    head = _table(d,1,(11.6,6.9))
    left,right = head.rows[0].cells
    shade(left)
    shade(right)
    left.vertical_alignment = right.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    _p(left,"Maklumat Subjek",bold=True,before=0,after=1,first=True)
    _p(right,"Maklumat Kelas",bold=True,before=0,after=1,first=True)
    def header(cell, label, value, stop):
        p = _p(cell,label+"\t:"+("\t"+str(value) if value else ""),before=0,after=0,line=1)
        tabs=p.paragraph_format.tab_stops
        tabs.add_tab_stop(Pt(stop))
        tabs.add_tab_stop(Pt(stop+9))
    for label,value in (("Subjek","Pendidikan Seni Visual SK"),("Tahun",str(r["year"])),
                        ("Unit",r["unit"]),("Tajuk karya",r.get("artwork")),
                        ("Fokus",r["focus"]),("Teknik",r["technique"])):
        if value:
            header(left,label,value,57)
    for k,label in (("class","Kelas"),("date","Tarikh"),("day","Hari"),("time","Masa"),("students","Bil. Murid")):
        header(right,label,teacher.get(k),59)
    _gap(d)
    data = [
        ("Standard Kandungan",r["standard_descriptions"]["sk"]),
        ("Standard Pembelajaran",r["standard_descriptions"]["sp"]),
        ("Objektif Pembelajaran",_print(r["objective"])),
        ("Kriteria Kejayaan",_print(r["evidence"])),
        ("EMK / Nilai","Kreativiti dan inovasi; tanggungjawab menjaga bahan dan ruang kerja."),
        ("PAK21 / KBAT",r.get("pak", "Menerangkan pilihan atau hasil karya menggunakan bahasa seni.")),
        ("BBM",_print(r["materials"]).rstrip(".")+"." ),
        ("Rujukan Buku Teks",r["book"] if re.search(r"\b(?:ms|muka surat)\b",r["book"],re.I) else "Muka surat "+r["book"]),
        ("Keselamatan",_print(r["safety"])),
    ]
    tbl = _table(d,len(data),(4.65,13.85))
    for row,(label,value) in zip(tbl.rows,data):
        shade(row.cells[0])
        _p(row.cells[0],label,bold=True,first=True,before=1,after=1)
        _p(row.cells[1],value,first=True,before=1,after=1)
    _gap(d)
    t=_table(d,3,(4.65,13.85))
    for row,label in zip(t.rows,("Set Induksi · 5 minit","Aktiviti Utama","Penutup · 5 minit")):
        shade(row.cells[0])
        _p(row.cells[0],label,bold=True,first=True)
    for k,idx in (("set induksi",0),("penutup",2)):
        for i,s in enumerate(_sentences(r["stages"][k]),1):
            _p(t.cell(idx,1),f"{i}.\t{s}",first=i==1,before=0,after=1,indent=True)
    for i,k in enumerate(("aktiviti 1","aktiviti 2","pbd"),1):
        _p(t.cell(1,1),f"Aktiviti {i} – {r['stage_titles'][i-1]} · {_TIMES[i]} minit",
           bold=True,first=i==1,before=3 if i>1 else 0,after=1)
        for j,s in enumerate(_sentences(r["stages"][k]),1):
            _p(t.cell(1,1),f"{j}.\t{s}",before=0,after=1,indent=True)
    _gap(d)
    t=_table(d,2,(4.65,13.85))
    for row,label in zip(t.rows,("Pemulihan / Pengayaan","Refleksi")):
        shade(row.cells[0])
        _p(row.cells[0],label,bold=True,first=True,before=1,after=1)
    _p(t.cell(0,1),_print(r["differentiation"]),first=True,before=1,after=1)
    reflection = teacher.get("reflection") or (
        _print(r["evidence"]).strip() + "\nBilangan murid menguasai: \n"
        "Bilangan murid belum menguasai: \n"
        "Tindakan susulan: Bimbing murid mengikut aktiviti pemulihan."
    )
    _p(t.cell(1,1),reflection,first=True,before=1,after=1)
    from web.rph_black_type import apply as apply_house_type
    apply_house_type(d)
    d.save(target)

def document(year, n, fmt, teacher, root=ROOT):
    r=plan(year,n,root)
    if not enabled() or r is None:
        raise ValueError("RPH PSV belum lulus semakan")
    result=BytesIO()
    render_word(r,result,teacher)
    result.seek(0)
    if fmt=="word":
        return result
    if fmt=="pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(result.getvalue(),1,timeout=90))
    raise ValueError("Format PSV tidak sah")
