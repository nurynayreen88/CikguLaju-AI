"""Private prebuilt RPH Word packs, with no per-request document assembly."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener

from flask import Blueprint, jsonify, request, send_file
from web import bright_drive_client as _bright_drive
from web.english_rpt_2027_http import _account
from web_v1_telegram_auth_routes import _config, COOKIE
from web.kp2027_pj_private_web import _headers, _settings, NoRedirects

ORIGIN = "https://cikgulaju-web.onrender.com"
SUPABASE = "https://soxakntcanbycjoygrcx.supabase.co"
BUCKET = "cikgulaju-materials"
KEY = ("kp2027", "1", "PJ_KP2027")
EDITION = "pj-sk-t1-2027-30m-v1"
MEMBER_PIN = "fba25925ba1aa8b0aed3b89c0dee0fcb86cd0e5ff3596a5ec6e44e5018203750"
ARCHIVE_PIN = "9035bc004303c7bbc92e1e622d2f579c7f04210780620ee30ca32bbe345401ae"
FILENAME = "CikguLaju_RPH_PJ_SK_Tahun_1_KP2027_Word.zip"
OBJECT_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-pj-sk-tahun-1-v2-format.zip"


ALAM_KEY = ("kp2027", "1", "ALAM_KP2027")
ALAM_MAP_PIN = "9c4faa646a4eb315a5c964e582460557590a9e74c49ec5e9bc02e7f372037eed"
ALAM_SUPP_PIN = "9ca8ef259c83b2551f62e03b019c8c72cb03d267b1f600e19eda8aa5dbf14c1f"
ALAM_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-alam-sk-tahun-1-v2-format.zip"
MATH_KEY = ("kssr", "2", "MATH")
MATH_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kssr-matematik-sk-tahun-2-v2-kolon.zip"
MATH_MORE = {("kssr", str(y), "MATH"): y for y in (3, 4, 5, 6)}
KP_MATH_KEY = ("kp2027", "1", "MATH_KP2027")
KP_MATH_PIN = "f9b272aef49207aedd998db942cb5546d1cf4e6143c4196eed84c44030df9efc"
KP_MATH_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-matematik-sk-tahun-1-v2-format.zip"
BM_THEME_KEY = ("kp2027", "1", "BM_SK_KP2027")
BM_THEME_PIN = "a6b8b011aaa840e8718cd95cec9ed9402742c80d27be3d1038d79f8f7e0fd505"
BM_THEME_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-bm-sk-tahun-1-tema-v2-format.zip"
EN_DK_KEY = ("kp2027", "1", "ENGLISH_SK_KP2027")
EN_DK_PIN = "04b3f2155a526c9cc22dc6eb4b3c0fef1a02ffb07a7751865876788a9cf35dc6"
EN_DK_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-english-sk-tahun-1-dk-v2-format.zip"
EN_BOOK_KEY = ("kp2027", "1", "ENGLISH_SK_KP2027_V2")
EN_BOOK_SOURCE = "7551991cee13bcbcb3e8b8f91412d9bc293f36355e5094af6182bf6e6854a053"
EN_BOOK_OVERLAY = "6aad9698a2082589300a92f5e545b1e5133c28ddd07106fe001f1c19cdb8933c"
EN_BOOK_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-english-sk-tahun-1-bright-minds-v2-format.zip"
MORAL_KEY = ("kp2027", "1", "MORAL_KP2027")
MORAL_PIN = "8d7734e36ba4b4d5c5d04079d4e5abc046d93e7861bb9e22cbbe8094c6caba73"
MORAL_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-pendidikan-moral-sk-tahun-1-v2-format.zip"
PI_KEY = ("kp2027", "1", "PI_KP2027")
PI_PIN = "0c9f49288c41df26f9640e9df0e3c8b5f8479529de5dc31062d94ad4d25780b1"
PI_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kp2027-pendidikan-islam-sk-tahun-1-v2-format.zip"
ARAB_T4_KEY = ("kssr", "4", "ARAB")
ARAB_T4_BANK_PIN = "7e9ec0809fd21a55ef2de726ae5bd969fe3b50f1ebfd7ac207065b6b0af92ab1"
ARAB_T4_PATH = "/object/sign/" + BUCKET + "/rph-partner-word/kssr-bahasa-arab-sk-tahun-4-v2-refleksi.zip"
ARAB_MORE = {("kssr", str(y), "ARAB"): y for y in (2, 3, 5, 6)}
ARAB_BANK_PINS = {
    2: "e4ec5cd243f6ecd5515e3750e5796425c72b81795be4fa2252b85cdee34c1f5c",
    3: "b5e9a6d171845af12c00b7385ddb089d49269930d743922dee8cc7cc17107cd1",
    4: ARAB_T4_BANK_PIN,
    5: "1f18bc0c038f0c9c5315446a5b6ff2eadf1e7fe3b74139c7b6eecee3afff8b22",
    6: "6d01f9ae827c47eb9d254be71c4d1b29cab33762d42f95fcfe1a485c5c9c2f29",
}
RBT_YEARS = {("kssr", str(y), "RBT"): y for y in (4, 5, 6)}
RBT_SOURCE_PIN = {
    4: "6811cba79c305f51bf7ae45a1d7824631ba915f5c4ab47fa346edac9d7aac12b",
    5: "d57c4da3cfe53f7663920bdccea9c4cc938918e1c6bb34bf8b57e48d2bfdc98e",
    6: "acee85259879ec281d339f3022621410847d255024e972a1fa646c58672811af",
}
UNIT_ZIPS = {
    ("kssr", "4", "RBT"): ("kssr-rbt-sk-tahun-4-v1-kolon-ikut-unit-v3.zip", 1152678,
        "81f3d8fcae310c00b16b484c63517c2acc8548e490e7a16cf9cc7b9b4959feb3", "7ee12e4394d6f76d69734b07c93b84d0-1"),
    ("kssr", "5", "RBT"): ("kssr-rbt-sk-tahun-5-v1-kolon-ikut-unit-v3.zip", 1151508,
        "5a3292203f26e217d86bd8e5436e37ca39802caabccd49eeb2448493bf18b6c5", "15a1299762a75a52a78da587c7ed2bf4-1"),
    ("kssr", "6", "RBT"): ("kssr-rbt-sk-tahun-6-v1-kolon-ikut-unit-v3.zip", 1150762,
        "33c0f121cef226ac306bb25a60477bf8591cdddcb498133cf18bef68a4a67ef2", "24074d45cd483caa9bac5ebb74d9b6d1-1"),
    ("kssr", "2", "ARAB"): ("kssr-bahasa-arab-sk-tahun-2-v1-kolon-ikut-unit-v3.zip", 2191818,
        "d569383637e85f9473dbb70d1db26825b80c2c1c41fa934728fa1b41f3fc0836", "a4164a2b73e004391170a268b6583788-1"),
    ("kssr", "3", "ARAB"): ("kssr-bahasa-arab-sk-tahun-3-v1-kolon-ikut-unit-v3.zip", 2190249,
        "71f7841002b77323f0ccbcf2941a569f156a6eb7ac4340a5182f3a4c1aff67b4", "7df958a431edb6493f1b2c747570135d-1"),
    ("kssr", "5", "ARAB"): ("kssr-bahasa-arab-sk-tahun-5-v1-kolon-ikut-unit-v3.zip", 2193996,
        "a2c4c4d62588263b0e747ecb4d4cd0877aa6cfa71c0aeecb7d6d8167d32b6ef6", "8da1c649bc1ee7d6483f5cc3be87ebda-1"),
    ("kssr", "6", "ARAB"): ("kssr-bahasa-arab-sk-tahun-6-v1-kolon-ikut-unit-v3.zip", 2194981,
        "18ade39b24fb918726bdb3f086440b86f3d9b617710cd59ed862fa82b77c404e", "be28e010421fce2c65425b9ba412c3ce-1"),
    ("kssr", "4", "ARAB"): ("kssr-bahasa-arab-sk-tahun-4-v2-refleksi-ikut-unit-v3.zip", 2117744,
        "3f7c9f38504d3471dc394c4bb230e5decaa2bde0a39dd0f7e522075995b33cc8", "4084eef911b23b23d030135196a801ab-1"),
    ("kp2027", "1", "PI_KP2027"): ("kp2027-pendidikan-islam-sk-tahun-1-v2-format-ikut-unit-v3.zip", 4104365,
        "5bd091fac32fbced885d3687f506557d6b3e7072df8eb227f84ab71fcc7bd047", "c7af09324826e3f6f75c005e6fbd41b0-1"),
    ("kp2027", "1", "MORAL_KP2027"): ("kp2027-pendidikan-moral-sk-tahun-1-v2-format-ikut-unit-v3.zip", 4063013,
        "f77dd034784b017f468f9ec3b1f8f8ce0a6fceb25c66f6a12d5504e6d8f08a5d", "ee6ebd689e8c74f9dacb3f6b030afdd5-1"),
    ("kp2027", "1", "ENGLISH_SK_KP2027_V2"): ("kp2027-english-sk-tahun-1-bright-minds-v2-format-ikut-unit-v3.zip", 5500975,
        "a988a0026485ea0bf75618a161f247a653791a97fb4e5c43785d19b6b91a6cbd", "19d43fbdea7df14c4222518eabb2a940-1"),
    ("kp2027", "1", "ENGLISH_SK_KP2027"): ("kp2027-english-sk-tahun-1-dk-v2-format-ikut-unit-v3.zip", 5462991,
        "6be6e6ce3257f1a76eaa7e67416f431d7709220718a3262c968ba7723f4b08e3", "069defc4c9a591d9f87c7a653361f886-1"),
    ("kp2027", "1", "BM_SK_KP2027"): ("kp2027-bm-sk-tahun-1-tema-v2-format-ikut-unit-v3.zip", 6417775,
        "6229acf6deacbbac19a202e7029b12b118d06e7b26802f3fb643be906c08c338", "cbef557ef5dc9dd2e3ab46d1403ea32a-2"),
    ("kp2027", "1", "MATH_KP2027"): ("kp2027-matematik-sk-tahun-1-v2-format-ikut-unit-v3.zip", 4577616,
        "ea796dbd2848063734bd308736e6136193dfc04015a7aa027131e0ff8fc5d095", "00f9dc6ea8149852f3380cba02c00730-1"),
    ("kssr", "2", "MATH"): ("kssr-matematik-sk-tahun-2-v2-kolon-ikut-unit-v3.zip", 4114397,
        "ff940a3b4aedb1e0107aa8a6ac5dde4ecd817e7a59b9705fe99a0ff75ea6e7f5", "ac495e33c6ee100e5fa1db77b3c5e82b-1"),
    ("kp2027", "1", "PJ_KP2027"): ("kp2027-pj-sk-tahun-1-v2-format-ikut-unit-v3.zip", 3464377,
        "93a0efadfe426cda619514a1c59fc6260a1212190acf14b2d193faca8044273c", "80600047e0878becfac7413aeb43fd7f-1"),
    ("kp2027", "1", "ALAM_KP2027"): ("kp2027-alam-sk-tahun-1-v2-format-ikut-unit-v3.zip", 3427521,
        "fd04f441bd543ee5b0825320cfd91b607d75dc4874df712d9a880b683835fbdd", "e63958b04e847d6fa83036af602944eb-1"),
    ("kssr", "3", "MATH"): ("kssr-matematik-sk-tahun-3-v2-kolon-ikut-unit-v3.zip", 4122367,
        "c4596336dcc724e472a2ade27c698472f5466bd1a5c77f03ab1b40405a692fd1", "634f9dd0b78a4fd4921c5a29ab86b226-1"),
    ("kssr", "4", "MATH"): ("kssr-matematik-sk-tahun-4-v2-kolon-ikut-unit-v3.zip", 4353802,
        "451bfbb40d4a1b5911f8d80f1ab1658a98a58c88ebe33260bde3c91437e49511", "4d787d87dc88f3372abdc87fceed3d6b-1"),
    ("kssr", "5", "MATH"): ("kssr-matematik-sk-tahun-5-v2-kolon-ikut-unit-v3.zip", 4344947,
        "93fd892591baa7908cb0c4cd6e626a988c3dd403405af5e400f6f6bc6dbe30d3", "4678c93a1d7c79d7532e6f29290a234f-1"),
    ("kssr", "6", "MATH"): ("kssr-matematik-sk-tahun-6-v2-kolon-ikut-unit-v3.zip", 4347350,
        "748793f28fdb76f986f364b4b6ea78c84b78f30bf60080ff39e2f615cafc8498", "af9e54717fdf30d8a62f5a9dfa327584-1"),
}

BUNDLE_PINS = {
    ("kssr", "5", "ENGLISH_SK_T5"): ("kssr-english-sk-tahun-5-word-ikut-topik-v1.zip", "CikguLaju_RPH_Bahasa_Inggeris_SK_Tahun_5_KSSR_Word.zip", 151, 5464523,
        "99e8da912144718eec4b3d5e12d162b184ca1753460d5c4729442465b4b55e34", "1862f7837b9b0794958e60142ea1178f-1"),
    ("kssr", "2", "MORAL_SK_T2"): ("kssr-pendidikan-moral-sk-tahun-2-rph-dan-bahan-v1.zip", "CikguLaju_Pendidikan_Moral_SK_Tahun_2_RPH_dan_Bahan.zip", 96, 17276566,
        "498557c005643232541cb5e599e0de4045cca488a4b877c2c0d5b7ab16256759", "49fb67e2a7185a494e17c70e2c5846e8-3"),
    ("kssr", "2", "PK_PPKI_T2_T4"): ("kssrpk-pengurusan-kehidupan-ppki-tahun-2-hingga-4-ikut-unit-v1.zip", "CikguLaju_RPH_Pengurusan_Kehidupan_PPKI_Tahun_2_hingga_4_Word.zip", 222, 8026494,
        "fcc64cb58c3984aa2efdb14d14e9813d81ed749798c76c5ea86ee4e33f7f4e12", "db27642c0bd85c485d9d5468ca46eda0-2"),
    ("kssr", "5", "PK_PPKI_T5_T6"): ("kssrpk-pengurusan-kehidupan-ppki-tahun-5-hingga-6-ikut-unit-v1.zip", "CikguLaju_RPH_Pengurusan_Kehidupan_PPKI_Tahun_5_hingga_6_Word.zip", 153, 5524797,
        "e886ae53d47e9de63866070b8a312d7e66e5f9eb95bcf819d8a23b45f9da425b", "c17018b7a3944d310bd28e46467af434-1"),
    ("kssr", "2", "MUZIK_SK_ALL"): ("kssr-pendidikan-muzik-sk-tahun-2-hingga-6-ikut-unit-v1.zip", "CikguLaju_RPH_Pendidikan_Muzik_SK_Tahun_2_hingga_6_Word.zip", 175, 6308477,
        "845eee0244c2f4406c312595e91e9cdb51d4768170a8bce9f64d2c1d26f1f12a", "ac709dbc76435a469e0b18423c8d6a54-2"),
    ("kssr", "2", "PK_PPKI_ALL"): ("kssrpk-pengurusan-kehidupan-ppki-tahun-2-hingga-6-ikut-unit-v1.zip", "CikguLaju_RPH_Pengurusan_Kehidupan_PPKI_Tahun_2_hingga_6_Word.zip", 375, 13551269,
        "9b73a59171bce068d0f3558364a968d71fbab8803b25c413718841664ff4dfdf", "63777f651dde4a819d793c7dee295715-3"),
    ("kssr", "3", "PI_PPKI_JAWI_ALL"): ("kssrpk-pendidikan-islam-jawi-ppki-tahun-3-hingga-4-ikut-unit-v1.zip", "CikguLaju_RPH_Pendidikan_Islam_Jawi_PPKI_Tahun_3_hingga_4_Word.zip", 74, 2693071,
        "b8da1208ec9316971528c01477c01572691b063381bf9c485de296fe36014cf6", "29ec3af6faf0adc971b19db271f24650-1"),
    ("kssr", "4", "MATH_PPKI"): ("kssrpk-matematik-ppki-tahun-4-ikut-unit-v1.zip", "CikguLaju_RPH_Matematik_PPKI_Tahun_4_KSSR_Word.zip", 154, 5567425,
        "c3e30e99a54d98d619c0063bd8cf2407cd8d68d0001dbc97fea8b4f6d14c4a86", "ec1c4c4bcf8e4a9f9252154f0488f398-1"),
    ("kssr", "4", "RBT_ALL"): ("kssr-rbt-sk-tahun-4-hingga-6-ikut-unit-v2.zip", "CikguLaju_RPH_RBT_SK_Tahun_4_hingga_6_KSSR_Word.zip", 96, 3455096,
        "345e90af85a81a9f3ff60cecf5216008f60bb215cd7394d1c3f014fa2250d317", "d8839681c29b2bc57b7a3870146960cb-1"),
    ("kssr", "2", "PSV_ALL"): ("kssr-pendidikan-seni-visual-sk-tahun-2-hingga-6-ikut-unit-v2.zip", "CikguLaju_RPH_Pendidikan_Seni_Visual_SK_Tahun_2_hingga_6_KSSR_Word.zip", 210, 7637993,
        "0c1340c7747ecbc785bb141607a3da575b433e807bfb4d2421843986e95c233c", "6ab664da874fc5cab59f3ebbddfad3bd-2"),
}
PACKS = {
    ("kssr", "4", "RBT"): (
        "/object/sign/" + BUCKET + "/rph-partner-word/kssr-rbt-sk-tahun-4-v1-kolon.zip",
        "CikguLaju_RPH_RBT_SK_Tahun_4_KSSR_Word.zip", 32, 1149944,
        "0bef0233c1cd65ee8a47a824eb4098ad28398bece5e8f19184dfb185c83ca7dd"),
    ("kssr", "5", "RBT"): (
        "/object/sign/" + BUCKET + "/rph-partner-word/kssr-rbt-sk-tahun-5-v1-kolon.zip",
        "CikguLaju_RPH_RBT_SK_Tahun_5_KSSR_Word.zip", 32, 1148648,
        "c1a3052c55f60e86e279766c394f5908a55d336660bf93384b95259d435358fd"),
    ("kssr", "6", "RBT"): (
        "/object/sign/" + BUCKET + "/rph-partner-word/kssr-rbt-sk-tahun-6-v1-kolon.zip",
        "CikguLaju_RPH_RBT_SK_Tahun_6_KSSR_Word.zip", 32, 1147798,
        "b294c133cabf5ee32a825c55e2a22e8bb5860a81695f0495028f5718e326d494"),
    ("kssr", "2", "ARAB"): (
        "/object/sign/" + BUCKET + "/rph-partner-word/kssr-bahasa-arab-sk-tahun-2-v1-kolon.zip",
        "CikguLaju_RPH_Bahasa_Arab_SK_Tahun_2_KSSR_Word.zip", 60, 2186298,
        "6d9b3e5ae9394180606b6eaa4d19b6914d1bdd6e3e8e943e2b6e0e634bd69b87"),
    ("kssr", "3", "ARAB"): (
        "/object/sign/" + BUCKET + "/rph-partner-word/kssr-bahasa-arab-sk-tahun-3-v1-kolon.zip",
        "CikguLaju_RPH_Bahasa_Arab_SK_Tahun_3_KSSR_Word.zip", 60, 2184945,
        "d084694be994f66b49d8fec057bd2d51678441f200101559a2bbe0c70c230083"),
    ("kssr", "5", "ARAB"): (
        "/object/sign/" + BUCKET + "/rph-partner-word/kssr-bahasa-arab-sk-tahun-5-v1-kolon.zip",
        "CikguLaju_RPH_Bahasa_Arab_SK_Tahun_5_KSSR_Word.zip", 60, 2187724,
        "14a262324c21e446dbcf4b9305e93335ff04f5a69fb0cac01cf2afc11e0df9d8"),
    ("kssr", "6", "ARAB"): (
        "/object/sign/" + BUCKET + "/rph-partner-word/kssr-bahasa-arab-sk-tahun-6-v1-kolon.zip",
        "CikguLaju_RPH_Bahasa_Arab_SK_Tahun_6_KSSR_Word.zip", 60, 2189453,
        "fd12d469804c5d12674c4427a31e047ed8bf2627eb6c82619e9563bad70ff0a7"),
    ARAB_T4_KEY: (ARAB_T4_PATH, "CikguLaju_RPH_Bahasa_Arab_SK_Tahun_4_KSSR_Word.zip",
                  58, 2112824, "bd9c3ef396006f9223f44f89bb6e4bf990f3d5ed1a8989633e8999d503d1aa33"),
    PI_KEY: (PI_PATH, "CikguLaju_RPH_Pendidikan_Islam_SK_Tahun_1_KP2027_Word.zip",
             113, 4102846, "ad9e199ce936be6fd04d4c991aa6d8f2bea17bd256f2d5c6723b9b3ccedae130"),
    MORAL_KEY: (MORAL_PATH, "CikguLaju_RPH_Pendidikan_Moral_SK_Tahun_1_KP2027_Word.zip",
                113, 4061470, "77db875c574ba171a21f14556f2d4fb1665ad76cf09300f67a56fc1b8b7a98d4"),
    EN_BOOK_KEY: (EN_BOOK_PATH, "CikguLaju_RPH_Bahasa_Inggeris_SK_Tahun_1_KP2027_Bright_Minds_Word.zip",
                   150, 5498866, "e300fe0e676b940748aa771515250c57b4d5bb51a5969f6abbe1b42a04402932"),
    EN_DK_KEY: (EN_DK_PATH, "CikguLaju_RPH_Bahasa_Inggeris_SK_Tahun_1_KP2027_DK_Word.zip",
                151, 5460862, "26bc2ebe4e232369ee5462a19f3e703745469ed3bbb1abe5a871578bded1d174"),
    BM_THEME_KEY: (BM_THEME_PATH, "CikguLaju_RPH_Bahasa_Melayu_SK_Tahun_1_KP2027_Bank_Tema_Word.zip",
                   178, 6415203, "9e0c027bb01251af8a686b78a0d35918e1e98a0e2cb3b11bd1b76ae18761de3c"),
    KP_MATH_KEY: (KP_MATH_PATH, "CikguLaju_RPH_Matematik_SK_Tahun_1_KP2027_Word.zip",
                  125, 4572474, "2bb43e74191e9b0aa901ff75828aa858141874085e777367f51f199f53de39df"),
    MATH_KEY: (MATH_PATH, "CikguLaju_RPH_Matematik_SK_Tahun_2_KSSR_Word.zip",
               111, 4109358, "98558d30f42655899607b3bf5384188b8eadc5899aee6a922e18c07d74255403"),
    KEY: (OBJECT_PATH, FILENAME, 96, 3458648, ARCHIVE_PIN),
    ALAM_KEY: (ALAM_PATH, "CikguLaju_RPH_Alam_dan_Manusia_SK_Tahun_1_KP2027_Word.zip",
               93, 3423153, "7fcd98fef41ea37f18af3884659e92dd27f93a059f3e411ea39ab8245b5cbebf"),
    ("kssr", "3", "MATH"): ("/object/sign/" + BUCKET + "/rph-partner-word/kssr-matematik-sk-tahun-3-v2-kolon.zip",
                           "CikguLaju_RPH_Matematik_SK_Tahun_3_KSSR_Word.zip",
                           111, 4115815, "8ad3bbf62f90a84db09d317c43a4f2b13c3a4fb29e4fbf61aa99b7ee0749d043"),
    ("kssr", "4", "MATH"): ("/object/sign/" + BUCKET + "/rph-partner-word/kssr-matematik-sk-tahun-4-v2-kolon.zip",
                           "CikguLaju_RPH_Matematik_SK_Tahun_4_KSSR_Word.zip",
                           117, 4346407, "444c4fbf8d220c83fbadfabe5f0c8b6620d3bcf5ecb8817a14f778f7d7413b79"),
    ("kssr", "5", "MATH"): ("/object/sign/" + BUCKET + "/rph-partner-word/kssr-matematik-sk-tahun-5-v2-kolon.zip",
                           "CikguLaju_RPH_Matematik_SK_Tahun_5_KSSR_Word.zip",
                           117, 4337198, "db91d205b5a73364a15b8f24790669299d334ab5319ce001996d8934a2ea9b80"),
    ("kssr", "6", "MATH"): ("/object/sign/" + BUCKET + "/rph-partner-word/kssr-matematik-sk-tahun-6-v2-kolon.zip",
                           "CikguLaju_RPH_Matematik_SK_Tahun_6_KSSR_Word.zip",
                           117, 4338988, "f8cba06cfeae0c4db4451132d4e992e771d1f9ead3a5687724ad384c2981f1fc"),
    **{selection: ("/object/sign/" + BUCKET + "/rph-partner-word/" + p[0], *p[1:5])
       for selection, p in BUNDLE_PINS.items()},

}

def _post(config, path, payload):
    base, key = _settings(config)
    if base != SUPABASE:
        raise ValueError("Unexpected storage origin")
    req = Request(base + path, method="POST", data=json.dumps(payload).encode(),
                  headers={**_headers(key), "Content-Type": "application/json"})
    with build_opener(NoRedirects()).open(req, timeout=6) as r:
        if not 200 <= r.status < 300:
            raise ValueError("Storage unavailable")
        data = r.read(4097)
    if len(data) > 4096:
        raise ValueError("Storage response too large")
    return json.loads(data)


def _ready(config):
    from web import kp2027_pj_30_single as pj
    members = sorted((i["no"], i["formats"]["docx"]["sha256"]) for i in pj.ITEMS.values())
    pin = sha256(json.dumps(members, separators=(",", ":")).encode()).hexdigest()
    return pj.EDITION == EDITION and len(members) == 96 and pin == MEMBER_PIN and pj.ready(config)


def _alam_ready(config):
    from web import kp2027_alam_private_web as alam
    from web import kp2027_alam_rpt93_private as rpt
    if os.environ.get(alam.FEATURE_FLAG) != "1" or rpt.SOURCE_SHA != ALAM_SUPP_PIN:
        return False
    schedule = [[n, m["source_rph"], m["sp"], m["mapping_reason"] != "existing_source"]
                for n, m in sorted(rpt.MAP.items())]
    members = [[n, x["sp"], x["word_bytes"], x["word"]]
               for n, x in sorted((int(n), x) for n, x in alam.CATALOG["items"].items())]
    pin = sha256(json.dumps([schedule, members], separators=(",", ":")).encode()).hexdigest()
    if pin != ALAM_MAP_PIN:
        return False
    return (alam.fetch_approved_lessons(config) == list(range(1, 65))
            and rpt.supplement_inventory_approved(config) is True)


def _arab_ready(config, year):
    from time import monotonic
    from web import kssr_arab_reviewed as arab
    if year not in ARAB_BANK_PINS or os.getenv(f"CIKGULAJU_ARAB_SK_Y{year}_PRIVATE_READY") not in (None, "1"):
        return False
    pin, roster = arab._bank(year)
    count = 58 if year == 4 else 60
    if pin != ARAB_BANK_PINS[year] or set(roster["items"]) != {f"{n:03d}" for n in range(1, count + 1)}:
        return False
    base, key = arab._server_settings(config)
    return base == SUPABASE and arab._control(base, key, year, int(monotonic()/5)) == ("live", None)


def _arab_t4_ready(config):
    return _arab_ready(config, 4)


def _rbt_ready(year):
    from web import kssr_rbt_t4_reviewed as rbt
    manifest = Path(rbt.__file__).with_name(f"kssr_rbt_t{year}_reviewed.json")
    return sha256(manifest.read_bytes()).hexdigest() == RBT_SOURCE_PIN[year] and rbt.ready(year)


def _math_ready(config):
    from web import universal_math_rph as math
    return (math.enabled(2) and
            _post(config, "/rest/v1/rpc/cikgulaju_partner_math_t2_current", {}) is True)


def _math_more_ready(config, year):
    from web import universal_math_rph as math
    return (math.enabled(year) and
            _post(config, "/rest/v1/rpc/cikgulaju_partner_math_more_current", {"p_year": year}) is True)


def _kp_math_ready(config):
    from web import kp2027_math_canary_web as math
    if os.environ.get(math.FEATURE_FLAG) != "1":
        return False
    members = [[n, entry["sp"], entry["word"], entry["pdf"]]
               for n, entry in sorted((int(n), x) for n, x in math._CATALOG["A"].items())]
    return (len(members) == 125
            and sha256(json.dumps(members, separators=(",", ":")).encode()).hexdigest() == KP_MATH_PIN
            and math.fetch_approved_catalog(config).get("A") == list(range(1, 126)))


def _bm_theme_ready(config):
    # Read-only gate: never switch on or substitute an unpublished RPH bank.
    from web import kp2027_bm_rph_web as web
    from web import kp2027_bm_rpt_aligned as legacy
    from web import kp2027_bm_theme_candidate_20261204 as theme
    from web import kp2027_bm_premium_candidate_20261204 as premium
    if not web.thematic_enabled() or not legacy.ready():
        return False
    inventory = theme.candidate_catalogue()
    expanded = premium.expanded()
    expected = list(range(1, 179))
    if [entry["no"] for entry in inventory] != expected or list(expanded) != expected:
        return False
    canonical = [[n, theme.candidate_lesson(n), expanded[n]] for n in expected]
    return sha256(json.dumps(canonical, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode()).hexdigest() == BM_THEME_PIN


def _en_dk_ready(config):
    from web import kp2027_english_y1_rph_web as english
    if os.getenv(english.FLAG) != "1":
        return False
    expected = list(range(1, 152))
    if [n for n in sorted(english.APPROVED) if english.released(n)] != expected:
        return False
    inventory = english.inventory()
    if sorted(inventory) != expected:
        return False
    return sha256(json.dumps(sorted(inventory.items()), ensure_ascii=False,
                             sort_keys=True, separators=(",", ":")).encode()).hexdigest() == EN_DK_PIN


def _en_book_ready(config):
    from web import kp2027_english_y1_v2_private as book
    from web import kp27_review_overlay as overlay
    if (os.getenv(book.FLAG) != "1" or book.DIGEST != EN_BOOK_SOURCE
            or book.EXPECTED != tuple(range(1, 151)) or overlay.PAYLOAD_SHA != EN_BOOK_OVERLAY):
        return False
    # Read just eleven part numbers. Never download or build the 10 MB source at request time.
    base, key = _settings(config)
    if base != SUPABASE:
        return False
    query = urlencode({"select": "part_no", "archive_sha256": "eq." + EN_BOOK_SOURCE,
                       "order": "part_no.asc", "limit": "12"})
    req = Request(base + "/rest/v1/" + book.TABLE + "?" + query, headers=_headers(key))
    with build_opener(NoRedirects()).open(req, timeout=4) as response:
        body = response.read(1025)
        if response.status != 200 or len(body) > 1024:
            return False
    if json.loads(body) != [{"part_no": n} for n in range(1, 12)]:
        return False
    # Exact currently approved revision of the four previously reviewed lessons.
    return overlay.approved_spec(config, 16, "") is not None


def _moral_ready(config):
    from web import kp2027_moral_y1_rph_web as moral
    if os.getenv(moral.FLAG) != "1":
        return False
    expected = list(range(1, 114))
    if [n for n in sorted(moral.APPROVED) if moral.released(n)] != expected:
        return False
    inventory = moral.inventory()
    if sorted(inventory) != expected:
        return False
    return sha256(json.dumps(sorted(inventory.items()), ensure_ascii=False,
                             sort_keys=True, separators=(",", ":")).encode()).hexdigest() == MORAL_PIN


def _pi_ready(config):
    from web import kp2027_pi_y1_rph_web as pi
    if os.getenv(pi.FLAG) != "1":
        return False
    expected = list(range(1, 114))
    if [n for n in sorted(pi.APPROVED) if pi.released(n)] != expected:
        return False
    inventory = pi.inventory()
    if sorted(inventory) != expected:
        return False
    return sha256(json.dumps(sorted(inventory.items()), ensure_ascii=False,
                             sort_keys=True, separators=(",", ":")).encode()).hexdigest() == PI_PIN


def _signed(config, object_path=OBJECT_PATH, filename=FILENAME):
    if object_path == _bright_drive.PSEUDO:
        try:
            # Verify the private archive before issuing a download or charging quota.
            _bright_drive.read_archive()
            return ORIGIN + _bright_drive.link(request.cookies.get(COOKIE), config["CIKGULAJU_WEB_SESSION_SECRET"])
        except (ValueError, OSError, KeyError, TypeError) as exc:
            raise ValueError("Bright Minds Drive ZIP unavailable") from exc
    ans = _post(config, "/storage/v1" + object_path, {"expiresIn": 120})
    raw = ans.get("signedURL") if isinstance(ans, dict) else None
    if not isinstance(raw, str) or len(raw) > 2000:
        raise ValueError("Invalid link")
    u = urlsplit(raw)
    if u.scheme or u.netloc or u.fragment or u.path not in (object_path, "/storage/v1" + object_path):
        raise ValueError("Unexpected link")
    q = parse_qs(u.query, strict_parsing=True)
    if set(q) != {"token"} or len(q["token"]) != 1:
        raise ValueError("Invalid token")
    return SUPABASE + "/storage/v1" + object_path + "?" + urlencode({
        "token": q["token"][0], "download": filename,
    })


def _pinned_zip_ready(config, name, size, expected_tag):
    from web.transisi_zip_sales import _verify_bucket, ProfileUnavailable
    try:
        base, key = _settings(config)
        if base != SUPABASE:
            return False
        _verify_bucket(BUCKET, base, key)
        info = _post(config, "/storage/v1/object/list/" + BUCKET,
                     {"prefix": "rph-partner-word", "search": name, "limit": 2})
        if type(info) is not list:
            return False
        objects = [item for item in info if type(item) is dict and item.get("name") == name]
        if len(objects) != 1:
            return False
        metadata = objects[0].get("metadata")
        return (type(metadata) is dict and metadata.get("size") == size
                and str(metadata.get("eTag", "")).strip('"') == expected_tag)
    except (OSError, ValueError, KeyError, TypeError, ProfileUnavailable):
        return False


def _bundle_ready(config, selection):
    name, _, _, size, _, expected_tag = BUNDLE_PINS[selection]
    return _pinned_zip_ready(config, name, size, expected_tag)


def _layout_pack(config, selection, request_layout):
    if selection == ("kp2027", "1", "ENGLISH_SK_KP2027_V2") and _bright_drive.enabled():
        return (_bright_drive.PSEUDO, _bright_drive.FILENAME, 150,
                _bright_drive.SIZE, _bright_drive.DIGEST), "drive-v4"
    original = PACKS[selection]
    revision = UNIT_ZIPS.get(selection) if request_layout == "tahun-unit" else None
    if revision:
        name, size, digest, etag = revision
        if _pinned_zip_ready(config, name, size, etag):
            return ("/object/sign/" + BUCKET + "/rph-partner-word/" + name,
                    original[1], original[2], size, digest), "tahun-unit"
    return original, "asal"


def pack_ready(config, selection):
    if selection == _bright_drive.SELECTION and _bright_drive.enabled():
        try:
            return len(_bright_drive.read_archive()) == _bright_drive.SIZE
        except (ValueError, OSError, KeyError, TypeError):
            return False
    if selection in BUNDLE_PINS:
        return _bundle_ready(config, selection)
    year = MATH_MORE.get(selection)
    if year is not None:
        ready = _math_more_ready(config, year)
    elif selection in ARAB_MORE:
        ready = _arab_ready(config, ARAB_MORE[selection])
    elif selection in RBT_YEARS:
        ready = _rbt_ready(RBT_YEARS[selection])
    else:
        check = {KEY: _ready, ALAM_KEY: _alam_ready, MATH_KEY: _math_ready, KP_MATH_KEY: _kp_math_ready, BM_THEME_KEY: _bm_theme_ready, EN_DK_KEY: _en_dk_ready, EN_BOOK_KEY: _en_book_ready, MORAL_KEY: _moral_ready, PI_KEY: _pi_ready, ARAB_T4_KEY: _arab_t4_ready}[selection]
        ready = check(config)
    return ready


def make_blueprint():
    bp = Blueprint("partner_word_zip", __name__)

    @bp.after_request
    def private(response):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @bp.get("/assets/partner-word-zip.js")
    def ui():
        return send_file(Path(__file__).resolve().parents[1] / "web_v1_static_preview"
                         / "partner-word-zip.js", mimetype="application/javascript")

    @bp.get(_bright_drive.ROUTE)
    def bright_minds_drive():
        if not _bright_drive.enabled() or set(request.args) != {"token"} or len(request.args.getlist("token")) != 1:
            return jsonify(error="Pautan muat turun tidak sah."), 404
        try:
            conf = _config()
            if not isinstance(conf,dict) or not _bright_drive.valid(
                request.cookies.get(COOKIE), conf.get("CIKGULAJU_WEB_SESSION_SECRET"), request.args["token"]
            ):
                return jsonify(error="Pautan tamat atau bukan daripada sesi ini."), 403
            data = _bright_drive.read_archive()
            # A routed cache miss must not extend the short signed link lifetime.
            if not _bright_drive.valid(request.cookies.get(COOKIE),
                    conf.get("CIKGULAJU_WEB_SESSION_SECRET"), request.args["token"]):
                return jsonify(error="Pautan tamat atau bukan daripada sesi ini."), 403
            return send_file(BytesIO(data), mimetype="application/zip",
                as_attachment=True, download_name=_bright_drive.FILENAME, conditional=False, etag=False)
        except (ValueError, OSError, KeyError, TypeError):
            return jsonify(error="ZIP Bright Minds belum tersedia."), 503

    @bp.route("/api/web/rph/partner-word-zip", methods=["GET", "POST"])
    def pack():
        posting = request.method == "POST"
        if os.environ.get("CIKGULAJU_PARTNER_WORD_ZIP", "1") != "1":
            return jsonify(error="ZIP Word belum tersedia."), 404
        if posting and request.headers.get("Origin") != ORIGIN:
            return jsonify(error="Asal permintaan tidak sah."), 400
        account, err = _account()
        if err is not None:
            return err
        uid = account.get("telegram_user_id")
        if account.get("rakan_pembangun") is not True or type(uid) is not int or uid < 1:
            return jsonify(error="ZIP Word khas untuk Rakan Pembangun."), 403
        if posting and (request.content_length is None or request.content_length > 350):
            return jsonify(error="Pilihan tidak sah."), 400
        q = request.get_json(silent=True) if posting else request.args
        selection = tuple(q.get(k) for k in ("curriculum", "year", "subject")) if hasattr(q, "get") else ()
        pack = PACKS.get(selection) if all(isinstance(v, str) for v in selection) else None
        if pack is None:
            return (jsonify(error="Pilihan ZIP belum tersedia."), 404) if posting else jsonify(available=False)
        config = _config()
        if not isinstance(config, dict) or config.get("account_backend") != "supabase":
            return jsonify(error="ZIP Word belum tersedia."), 503
        try:
            if selection == _bright_drive.SELECTION and _bright_drive.enabled():
                state = _bright_drive.preparation(start=posting)
                if not posting:
                    # A catalogue preview must never wake or fetch the private relay.
                    return jsonify(available=state=="ready",
                                   preparation_available=state!="unavailable",
                                   word_count=pack[2], archive_bytes=_bright_drive.SIZE,
                                   teacher_guide=True)
                if state=="preparing":
                    return jsonify(preparing=True),202
                if state!="ready":
                    return jsonify(error="Fail sedang tidak tersedia. Sila cuba lagi kemudian."),503
                ready=True
            else:
                ready = pack_ready(config, selection)
            if not ready:
                return (jsonify(error="Bank RPH belum tersedia."), 404) if posting else jsonify(available=False)
            if not posting:
                guide = selection == _bright_drive.SELECTION and _bright_drive.enabled()
                return jsonify(available=True, word_count=pack[2], archive_bytes=_bright_drive.SIZE if guide else pack[3], teacher_guide=guide)
            (path, filename, count, size, archive_sha), layout = _layout_pack(config, selection, q.get("layout"))
            url = _signed(config, path, filename)
            ok = _post(config, "/rest/v1/rpc/cikgulaju_reserve_partner_word_zip", {"p_uid": uid})
            if ok is False:
                return jsonify(error="Had 5 muat turun ZIP hari ini sudah dicapai."), 429
            if ok is not True:
                raise ValueError("Unconfirmed limit")
            return jsonify(url=url, word_count=count, sha256=archive_sha, layout=layout)
        except (ValueError, OSError, TypeError, AttributeError, KeyError):
            return jsonify(error="ZIP Word belum dapat disediakan. Sila cuba semula."), 503
    from web.rph_zip_sales import make_sales_blueprint
    bp.register_blueprint(make_sales_blueprint(PACKS, pack_ready, _signed, retired=frozenset(RBT_YEARS) | {("kssr", "2", "PK_PPKI_ALL")}, layout_pack=_layout_pack))
    return bp

