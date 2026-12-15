"""Exact reviewed PPKI assets, gated by the existing Web account checks.

The repository is public: only ciphertext is checked in. The independently
generated key is held in the Web service. Pin the ciphertext before any
decryption and the plaintext before parsing. No Drive sharing or new route.
"""
from base64 import b64decode
from datetime import date
from functools import lru_cache
from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

from web.ppki_release_env import release_setting
from web.rph_teacher_reflection import clean_reflection, valid_teacher_fields

FLAG = "CIKGULAJU_PPKI_REVIEWED_YEAR2"
KEY = "CIKGULAJU_PPKI_REVIEWED_YEAR2_KEY"
FLAG3 = "CIKGULAJU_PPKI_REVIEWED_YEAR3"
KEY3 = "CIKGULAJU_PPKI_REVIEWED_YEAR3_KEY"
FLAG4 = "CIKGULAJU_PPKI_REVIEWED_YEAR4"
KEY4 = "CIKGULAJU_PPKI_REVIEWED_YEAR4_KEY"
FLAG5 = "CIKGULAJU_PPKI_REVIEWED_YEAR5"
KEY5 = "CIKGULAJU_PPKI_REVIEWED_YEAR5_KEY"
FLAG6 = "CIKGULAJU_PPKI_REVIEWED_YEAR6"
KEY6 = "CIKGULAJU_PPKI_REVIEWED_YEAR6_KEY"
SUBJECT = "PENGURUSAN_KEHIDUPAN_PPKI"
RANGES = {
    "u01-pengurusan-diri": range(30, 40), "u02-pengurusan-diri": range(1, 15),
    "u03-pengurusan-diri": range(15, 19), "u04-pengurusan-diri": range(19, 24),
    "u05-pengurusan-diri": range(24, 30), "u01-kemahiran-manipulatif": range(40, 54),
    "u02-kemahiran-manipulatif": range(54, 64), "u03-kemahiran-manipulatif": range(64, 72),
}
RANGES3 = {
    "u01-pengurusan-diri": range(1, 18), "u02-pengurusan-diri": range(18, 36),
    "u03-pengurusan-diri": range(36, 40), "u04-pengurusan-diri": range(40, 44),
    "u05-pengurusan-diri": range(44, 50), "u01-kemahiran-manipulatif": range(50, 56),
    "u02-kemahiran-manipulatif": range(56, 62), "u03-kemahiran-manipulatif": range(62, 74),
}
RANGES4 = {
    "u01-pengurusan-diri": range(1, 10), "u02-pengurusan-diri": range(10, 26),
    "u03-pengurusan-diri": range(26, 34), "u04-pengurusan-diri": range(34, 40),
    "u01-kemahiran-manipulatif": range(40, 55), "u02-kemahiran-manipulatif": range(55, 67),
    "u03-kemahiran-manipulatif": range(67, 79),
}
RANGES5 = {
    "u01-pengurusan-diri": range(1, 10), "u02-pengurusan-diri": range(10, 14),
    "u03-pengurusan-diri": range(14, 22), "u04-pengurusan-diri": range(22, 30),
    "u05-pengurusan-diri": range(30, 34), "u06-pengurusan-diri": range(34, 42),
    "u01-kemahiran-manipulatif": range(42, 62), "u02-kemahiran-manipulatif": range(62, 75),
    "u03-kemahiran-manipulatif": range(75, 85),
}
RANGES6 = {
    "u01-pengurusan-diri": range(1, 9), "u02-pengurusan-diri": range(9, 16),
    "u03-pengurusan-diri": range(16, 20), "u04-pengurusan-diri": range(20, 24),
    "u05-pengurusan-diri": range(24, 28), "u06-pengurusan-diri": range(28, 36),
    "u01-kemahiran-manipulatif": range(36, 54), "u02-kemahiran-manipulatif": range(54, 64),
    "u03-kemahiran-manipulatif": range(64, 70),
}
_DAYS = ("Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad")
_LOCK = {"cipher": "6fb863076ae0807670f8f7df69ae37246b0b53d02195d91e517421d8743b1792", "plain": "865ed9b2cb7b7d1e8b3cbce125890f1ede49614e98c23d72c154066e3e321e58", "size": 165360, "files": 71}

_LOCK3 = {"cipher": "876c90b9f04673e446b44e21f9ddcdacb5a468fdab6791a64647c43e8ecde3ba", "plain": "f6f2380c797f354d413777a4b5c36502b833e51ff4d39a0b6ac7d149540d4605", "size": 166528, "files": 73}
_LOCK4 = {"cipher": "8245b482d4faf5bed2d37e44d63060df884b61994ae129d31731b9c929093343", "plain": "1911b7b63371d1f70508f17605c56fdf4d08575beb13fabea4d45372e76bf7f7", "size": 176656, "files": 78}
_LOCK5 = {"cipher": "fa7699cd41dc08c68b138189452feb1da89cf5a56c7908e6d168b766578454e5", "plain": "51a9afb070ab0fc4982b7c960eac68a9a6bb3c9c460cc1c9bd2a9d1786d4b874", "size": 185696, "files": 84}
_LOCK6 = {"cipher": "a3111f38999e773f8b934e87a24fcaf79e7c8fbbded05ac8443767258fa99157", "plain": "6272a8602dca7e24e622e04075835a2c4f1a334c470e2445c176b260ca42c6be", "size": 157568, "files": 69}
ENGLISH_SUBJECT = "BAHASA_INGGERIS_PPKI"
FLAG_EN = "CIKGULAJU_PPKI_REVIEWED_ENGLISH_Y2"
KEY_EN = "CIKGULAJU_PPKI_REVIEWED_ENGLISH_Y2_KEY"
_RANGES_EN = {'1': range(1, 4), '2': range(4, 8), '3': range(8, 12), '4': range(12, 17), '5': range(17, 23), '6': range(23, 28), '7': range(28, 33), '8': range(33, 39), '9': range(39, 43), '10': range(43, 48), '11': range(48, 53), '12': range(53, 58)}
_LOCK_EN = {'cipher': '6875346c472df92b0bea9a391976d580cabcb0b4553c0e408b75ec11da59b3b2', 'plain': 'c12af406f49f3cf202f812749b4c87deb447ab3131cdb057aa7732ae79d478ad', 'size': 139888, 'files': 57}
_DAYS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MALAY_SUBJECT = "BAHASA_MELAYU_PPKI"
FLAG_BM = "CIKGULAJU_PPKI_REVIEWED_BM_Y2_FIRST"
KEY_BM = "CIKGULAJU_PPKI_REVIEWED_BM_Y2_FIRST_KEY"
_RANGES_BM = {"1": range(1,6), "2": range(6,12), "3": range(12,16), "4": range(16,21), "5": range(21,26), "6": range(26,32)}
_LOCK_BM = {"cipher": "e434a149263fe911b0293f8dc4201dc7d953fa1e29ab5ca068a6c128a7d170ba", "plain": "cb85aa374f724446fa6b68c6772de69d78cc690d65e5b040c9effa173133ae25", "size": 96864, "files": 31}
MATH_SUBJECT = "MATEMATIK_PPKI"
FLAG_MATH = "CIKGULAJU_PPKI_REVIEWED_MATH_Y2"
KEY_MATH = "CIKGULAJU_PPKI_REVIEWED_MATH_Y2_KEY"
_RANGES_MATH = {'1': (1, 2, 3, 4, 5, 6, 7, 8), '2': (9, 10, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22), '3': (23, 24, 25, 26, 27, 28, 29, 30, 31), '4': (32, 33, 34, 35, 36, 37, 38, 39, 40), '5': (41, 42, 43, 44, 45), '6': (46, 47, 48, 49, 50, 51)}
_LOCK_MATH = {"cipher": "8f9cd9287dda22536be1acee03973d0b4857c7ec1a0fc18c17351459e6139948", "plain": "7ded1c8b03025c6a1b180a7391bf9a1ade87f3c45495e5f203882ff23cd28084", "size": 134112, "files": 49}
FLAG_BMX = "CIKGULAJU_PPKI_REVIEWED_BM_Y2_TEMAS_3_6"
KEY_BMX = "CIKGULAJU_PPKI_REVIEWED_BM_Y2_TEMAS_3_6_KEY"
_RANGES_BMX = {'7': (32, 33, 34, 35, 36), '8': (37, 38, 39, 40, 41, 42), '9': (43, 44, 45, 46), '10': (47, 48, 49, 50, 51), '11': (52, 53, 54, 55, 56, 57), '12': (58, 59, 60, 61, 62, 63), '13': (64, 65, 66, 67, 68), '14': (69, 70, 71, 72, 73, 74), '15': (75, 76, 77, 78), '16': (79, 80, 81, 82, 83), '17': (84, 85, 86, 87, 88), '18': (89, 90, 91, 92, 93, 94, 95, 96, 97, 98)}
_LOCK_BMX = {"cipher": "76f53e3321e4f9265b27febfe11e021e682df2aab3e94bc12ce8e204fd7fdd1b", "plain": "995061a2385214c847d33403f97dee6bc8ee5486069e96cd33a757489aa721dc", "size": 168512, "files": 67}
_BMX_CATALOG_SHA256 = "adbd3c3b21b5d229d4457adef5a85fcb8f642d055590d56aa9c1b741bc9604ae"
MORAL_SUBJECT = "PENDIDIKAN_MORAL_PPKI"
FLAG_MORAL2 = "CIKGULAJU_PPKI_MORAL2_REVIEWED"
KEY_MORAL2 = FLAG_MORAL2 + "_KEY"
_RANGES_MORAL2 = {'1': (1, 2, 3), '2': (4, 5, 6), '3': (7, 8, 9), '4': (10, 11, 12), '5': (13, 14, 15), '6': (16, 17, 18)}
_CAT_MORAL2 = 'f68b26825f7659215e241d48eec45bc3a7837b6af6aa1733e7f7b687e4358545'
_LOCK_MORAL2 = {'cipher': 'a1881587a7833aa0b7215480945ffb61c4a9f5c80cd6207bc0b3e7045d3a70d6', 'plain': 'f54db05eaaf20220631877fa82359e2b6c65faf7515f412b38455ba733eadea1', 'size': 72096, 'files': 18}
FLAG_BM3 = "CIKGULAJU_PPKI_BM3_REVIEWED"
KEY_BM3 = FLAG_BM3 + "_KEY"
_RANGES_BM3 = {'1': (1, 2, 3, 4, 5), '2': (6, 7, 8, 9, 10, 11), '3': (12, 13, 14, 15, 16), '4': (17, 18, 19, 20, 21)}
_CAT_BM3 = 'b3e99cbd3134a69633830c7d1a825536c26725579267cbe6d9ded012c47014fd'
_LOCK_BM3 = {'cipher': 'abbe299f4a2ca3aed7dde71a58137138ac28bf3f10c3e9f931b3e347cc705750', 'plain': '2517060b450eb5db2511d4ba95fce7eb244de7ef7fc8eff2445de53152076744', 'size': 76592, 'files': 21}
FLAG_MORAL2X = "CIKGULAJU_PPKI_MORAL2X_REVIEWED"
KEY_MORAL2X = FLAG_MORAL2X + "_KEY"
_RANGES_MORAL2X = {'7': (19, 20, 21), '9': (25, 26, 27), '10': (28, 29, 30)}
_CAT_MORAL2X = 'f7e43758594482a4d19a4fb6f0185b74ab9df8de2011059aba75ca7561c5ac4c'
_LOCK_MORAL2X = {'cipher': '274397a74e346d6d8d0b5d1f330486d2cb5e7281e759375c0dac0adf3c3a111f', 'plain': 'e17cfa2543dcccfa4f5f7f41f7f5b11b1a8ba5c874d9465b9b639707e4014d46', 'size': 54272, 'files': 9}
FLAG_BM3X = "CIKGULAJU_PPKI_BM3X_REVIEWED"
KEY_BM3X = FLAG_BM3X + "_KEY"
_RANGES_BM3X = {'5': (22, 23, 24, 25, 26, 27), '6': (28, 29, 30, 31, 32, 33, 34)}
_CAT_BM3X = '5315500eea6ad492b9c2493cfe464a13df3d6a8ef4e394d0bc62da4035573b96'
_LOCK_BM3X = {'cipher': '5a5f53f8119e858d0315014e59904e604d500d4980fd756ed6929b6e03e0d1bd', 'plain': 'b17e8a116c072bfc5f80bb84f4e360e5b7c9c59ffaba10de2273a434ccb82a1b', 'size': 61616, 'files': 13}
FLAG_MORAL2Z = "CIKGULAJU_PPKI_MORAL2Z_REVIEWED"
KEY_MORAL2Z = FLAG_MORAL2Z + "_KEY"
_RANGES_MORAL2Z = {'11': (31, 32, 33), '12': (34, 35, 36)}
_CAT_MORAL2Z = '73f4f5c8953dfdc478fbc05a5c2bceff9aeb010d64a4eb3858cdde085a69fdd1'
_LOCK_MORAL2Z = {'cipher': '3ef9ec3340548cff25aea325b09112ca81081bff323870d96e88654d150438a1', 'plain': 'fe9449d47c51e77bfdc8e9dc0134d3466a2404bd317029d0a1b52c9bfe9e6a58', 'size': 48336, 'files': 6}
FLAG_MORAL2W = "CIKGULAJU_PPKI_MORAL2W_REVIEWED"
KEY_MORAL2W = FLAG_MORAL2W + "_KEY"
_RANGES_MORAL2W = {'13': (37, 38, 39), '14': (40, 41, 42)}
_CAT_MORAL2W = 'ea2dec40c1d448d7b3b43c3d4293b7f4af36098e364006af357fe4cc840d13fd'
_LOCK_MORAL2W = {'cipher': 'b441f17e506c340ee0a4979efc71e644c8610754f5a4fee34e4f13491d3f718b', 'plain': '30eba9e0be0d434771778001032ca365d6c26681d053de9064a74b39e2338e00', 'size': 48400, 'files': 6}
FLAG_BM3Z = "CIKGULAJU_PPKI_BM3Z_REVIEWED"
KEY_BM3Z = FLAG_BM3Z + "_KEY"
_RANGES_BM3Z = {'7': (35, 36, 37, 38, 39)}
_CAT_BM3Z = '07387dea14c98ea0851f7bd8b03b64c6b7179d644f7e3543cd504758b482c032'
_LOCK_BM3Z = {'cipher': 'c625309dcb8cb98eec9aa8e992c99b95bb3614e4c2e7b7eb267a70a79149c022', 'plain': '8c789b25487804ca4621bef3be46a0743b6b9c8e84f8b366c6330cfb9ecb2e6a', 'size': 117632, 'files': 5}
FLAG_BM3W = "CIKGULAJU_PPKI_BM3W_REVIEWED"
KEY_BM3W = FLAG_BM3W + "_KEY"
_RANGES_BM3W = {'8': (40, 41, 42, 43, 44, 45), '9': (46, 47, 48, 49, 50, 51)}
_CAT_BM3W = 'd6aaefe62d5ddd002a85b0fe86eed2a08612792c2053c449acb321e1da39e8e0'
_LOCK_BM3W = {'cipher': '9df6e9c4802f4de4c74d4e133f640a8812387481864b57293a7713bd8d4daed1', 'plain': '1e76ad2be1e347c41324f55246576254015b2a155a2318e6fce2dace2baa3bff', 'size': 508000, 'files': 12}
FLAG_BM3V = "CIKGULAJU_PPKI_BM3V_REVIEWED"
KEY_BM3V = FLAG_BM3V + "_KEY"
_RANGES_BM3V = {'10': (52, 53, 54, 55, 56)}
_CAT_BM3V = 'b6e919da23167d55a294cf9752a42dab74c62cbdb7fa9e17772b77b792206e86'
_LOCK_BM3V = {'cipher': '1d0df76d70355948134d1dcf994a593cd6477267ae2ce7aa4d546fc397815b95', 'plain': '7520a960c270861053e03cf63d949c5946f77569f1bf4ff1683ce9966c431689', 'size': 283040, 'files': 5}
FLAG_BM3U = "CIKGULAJU_PPKI_BM3U_REVIEWED"
KEY_BM3U = FLAG_BM3U + "_KEY"
_RANGES_BM3U = {'11': (57, 58, 59, 60, 61, 62), '12': (63, 64, 65, 66, 67)}
_CAT_BM3U = 'db9dfc94fe6dde6ae634792d42bc4b80ec317a9ed5cc629869f372c7459c01a2'
_LOCK_BM3U = {'cipher': '4fce95436d0a3634d74715de71514184af93b4f716a855e51dde5f2bf85f02cd', 'plain': '1619c85b13b8f2a49a46b3cae7e4e34754007d44c08aa4d7f8d01748828010c2', 'size': 420864, 'files': 11}
FLAG_BM3T = "CIKGULAJU_PPKI_BM3T_REVIEWED"
KEY_BM3T = FLAG_BM3T + "_KEY"
_RANGES_BM3T = {'13': (68, 69, 70, 71, 72)}
_CAT_BM3T = '793a2cf97b45a466d6145656bcd48086eece1907a262563939712e82ff3507f8'
_LOCK_BM3T = {'cipher': '539c599a22e23046196a587828e393eba994ba34066f6efc680ab00d6b58f369', 'plain': '5a2fc3068df62ad7f5f8af02fe748c4cc931d0d8a94d3b77dda5841a8e09cf13', 'size': 280784, 'files': 5}
FLAG_BM3S = "CIKGULAJU_PPKI_BM3S_REVIEWED"
KEY_BM3S = FLAG_BM3S + "_KEY"
_RANGES_BM3S = {'14': (73, 74, 75, 76, 77)}
_CAT_BM3S = '502eb6d4dc74c2c334863338a90e207c0fd3a76c74f31c70f14e6064215a78ef'
_LOCK_BM3S = {'cipher': 'dbcb74b2c3496a8a0834144ab9ddefccbe824ef277fe8f5af00374cebc934797', 'plain': '3d54851d0f8c2c99ee5d8138706087d919d1231c1f9619d6d5622ada3dc9105d', 'size': 345472, 'files': 5}
LOCAL_SUBJECT_LABELS = {'KEMAHIRAN_HIDUP_ASAS_PPKI': 'Kemahiran Hidup Asas (PPKI)', 'PENDIDIKAN_SENI_VISUAL_PPKI': 'Pendidikan Seni Visual (PPKI)', 'PENDIDIKAN_SAINS_SOSIAL_ALAM_SEKITAR_PPKI': 'Pendidikan Sains, Sosial dan Alam Sekitar (PPKI)', 'PENDIDIKAN_MUZIK_PPKI': 'Pendidikan Muzik (PPKI)', 'PENDIDIKAN_ISLAM_PPKI': 'Pendidikan Islam (PPKI)', 'PENDIDIKAN_JASMANI_PPKI': 'Pendidikan Jasmani (PPKI)', 'PENDIDIKAN_SENI_KREATIF_PPKI': 'Pendidikan Seni Kreatif (PPKI)', 'PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI': 'Pendidikan Teknologi Maklumat dan Komunikasi (PPKI)'}
_NEW_LOCAL_TWO_REFLECTION = ('4bm', '6bm', '4kha', '5bm', '6en', '5en', '4en', '3en', '5moral', '6kha', '5kha', '3psk', '6psv', '5psv', '6muz', '5muz', '6pssas', '5pssas', '4moral', '3bmr', '3bmq', '3bmp', '2pj', '2psk', '4ptmk', '2pi', '3moral', '5ptmk', '6ptmk', '3pj', '3math', '4muz')
FLAG_BM3R = "CIKGULAJU_PPKI_BM3R_REVIEWED"
KEY_BM3R = FLAG_BM3R + "_KEY"
_RANGES_BM3R = {'15': (78, 79, 80, 81, 82)}
_CAT_BM3R = 'bc9dcc1365a8750381f4e506b0f4f9dd24efb46e132cb6ede8096adee99dfad3'
_LOCK_BM3R = {'cipher': 'f7a2af3626dd7f0be3aec9f4cb113d70b7688e88e4f9ba804c326d1003ed8aa6', 'plain': 'fae99ee77e3cbaee33d78bd637d43129b9cb6a29b428234cf6b37a7c72230531', 'size': 347456, 'files': 5}
FLAG_BM3Q = "CIKGULAJU_PPKI_BM3Q_REVIEWED"
KEY_BM3Q = FLAG_BM3Q + "_KEY"
_RANGES_BM3Q = {'16': (83, 84, 85, 86, 87), '17': (88, 89, 90, 91, 92)}
_CAT_BM3Q = '517581afd4d537264f8832689692f53730b244d1acf0e1be6753c6c27f2b7edc'
_LOCK_BM3Q = {'cipher': '003a7cd6280b99a5d2c6513def4f08597d12ae441c43138c32d37f6cdf97d77a', 'plain': 'c0f5132e147187e51757e38d11e1a488ccaa05a013ef731118e318dcf35f7cb6', 'size': 630064, 'files': 10}
FLAG_BM3P = "CIKGULAJU_PPKI_BM3P_REVIEWED"
KEY_BM3P = FLAG_BM3P + "_KEY"
_RANGES_BM3P = {'18': (93, 94, 95, 96, 97, 98, 99, 100)}
_CAT_BM3P = '971024a8bb1b8c9b07112c2abd4e935a70b0a5285f9a33d7f3d3f4a683beec11'
_LOCK_BM3P = {'cipher': 'dc6bc5343e5cad1ce5fd3f48859ebed80f32a51ec4e1325af3c83449764666e2', 'plain': '0096066eb806174b7d5bcdd3d7f8cea24e96067c55d790e46fafa536906d12b5', 'size': 531728, 'files': 8}
FLAG_PJ2 = "CIKGULAJU_PPKI_PJ2_REVIEWED"
KEY_PJ2 = FLAG_PJ2 + "_KEY"
_RANGES_PJ2 = {'1': (1, 2, 3), '2': (4, 5), '3': (6, 7, 8, 9), '4': (10, 11), '5': (12, 13), '6': (14, 15), '7': (16, 17), '8': (18, 19)}
_CAT_PJ2 = '8c6caa7e7f0349a477525b762049cc871c79a773e79431d1e30f9311ce3beaab'
_LOCK_PJ2 = {'cipher': '15e0d7ac6e935ac1a7128a36d7bc3a0eb5518d6fbd922d7e573f4ef9b688e6b4', 'plain': '24c7291dd9da5a4fbdef125748aef31effa3287b1230894f6c6a6de37ed74501', 'size': 74704, 'files': 19}
FLAG_PSK2 = "CIKGULAJU_PPKI_PSK2_REVIEWED"
KEY_PSK2 = FLAG_PSK2 + "_KEY"
_RANGES_PSK2 = {'1': (1, 2, 3, 4, 5, 6), '2': (7, 8, 9), '3': (10,), '4': (11,), '5': (12, 13), '6': (14, 15), '7': (16, 17), '8': (18, 19)}
_CAT_PSK2 = 'b6cda6b59924e465c5bcf0c1ceb2cddde773779ea697da8085f19fa1c39c3228'
_LOCK_PSK2 = {'cipher': '3feeeb8b7c317c4f507396b045e32cfe725869078dc747c01a7cd7d11ed43cc4', 'plain': '3fed6adaeb3d96ec76b2ee3bd97bfebd753b156b16cf8621d5b2e4750e25e126', 'size': 75184, 'files': 19}
FLAG_PTMK4 = "CIKGULAJU_PPKI_PTMK4_REVIEWED"
KEY_PTMK4 = FLAG_PTMK4 + "_KEY"
_RANGES_PTMK4 = {'1': (1, 2, 3, 4, 5), '2': (6, 7, 8), '3': (9, 10, 11), '4': (12, 13, 14, 15, 16, 17, 18), '5': (19, 20, 21), '6': (22, 23, 24)}
_CAT_PTMK4 = 'd91ea764a4f85282c18b75348429a32785dec800798649fa7ed49fac54bdbe79'
_LOCK_PTMK4 = {'cipher': 'c3905053b9aac0cb85cb12331b81a35e73b366b7abbf18a383343d7839a6f325', 'plain': '8c336c23a1d429255a22c891d5b6ca93239d5448ff4ba61c85dbe2244a8e1eda', 'size': 83008, 'files': 24}
FLAG_PI2 = "CIKGULAJU_PPKI_PI2_REVIEWED"
KEY_PI2 = FLAG_PI2 + "_KEY"
_RANGES_PI2 = {'1': (1, 2, 3, 4), '2': (5, 6), '3': (7, 8), '4': (9, 10), '5': (11, 12), '6': (13, 14), '7': (15, 16), '8': (17, 18), '9': (19, 20), '10': (21, 22), '11': (23, 24), '12': (25, 26), '13': (27, 28), '14': (29,)}
_CAT_PI2 = 'e9b8fc11bb5b9bf8cb68046b5db2186cfa0ba710427cbde64f8015aaba5e867c'
_LOCK_PI2 = {'cipher': '64c32b4be9124bdd76cc62b455764260a09a1e929b74fb2740fe50c9985a588e', 'plain': '562b66296df45c35e9eb0b6b245c6ffab39ad9b2ccd21c1d880d6e17efd48ffd', 'size': 94976, 'files': 29}
FLAG_MORAL3 = "CIKGULAJU_PPKI_MORAL3_REVIEWED"
KEY_MORAL3 = FLAG_MORAL3 + "_KEY"
_RANGES_MORAL3 = {'1': (1, 2, 3), '2': (4, 5, 6), '3': (7, 8, 9), '4': (10, 11, 12), '5': (13, 14, 15), '6': (16, 17, 18), '7': (19, 20, 21), '8': (22, 23, 24), '9': (25, 26, 27), '10': (28, 29, 30), '11': (31, 32, 33), '12': (34, 35, 36), '13': (37, 38, 39), '14': (40, 41, 42)}
_CAT_MORAL3 = '496b352d0f81ea13361e32abc09ddedad3aa6f8acb1953409ea07d51fcb817b9'
_LOCK_MORAL3 = {'cipher': 'fbc1bf2198714f79f8fa7b867468fe3607a43e45fb33313ff4e54d45e875055b', 'plain': 'b52cff24a4231b1589a3222f460550bcbcc1b954844a6b0e03295e81741ef3bc', 'size': 114784, 'files': 42}
FLAG_PTMK5 = "CIKGULAJU_PPKI_PTMK5_REVIEWED"
KEY_PTMK5 = FLAG_PTMK5 + "_KEY"
_RANGES_PTMK5 = {'1': (1, 2, 3, 4), '2': (5, 6, 7, 8, 9), '3': (10, 11, 12, 13), '4': (14, 15, 16), '5': (17, 18, 19)}
_CAT_PTMK5 = 'c61f7f5682ce5bca0a09bf38debe6acb2f251748540497c3e356700655c2a393'
_LOCK_PTMK5 = {'cipher': 'acf69d484f0650a0a80783e7374e309a16a29188b07daccf07aa35c5a2a3b8b1', 'plain': 'afcc8d92815e00c239dc088e6144361f4cb2ff356e4139ef34bf095aeac81f92', 'size': 74048, 'files': 19}
FLAG_PTMK6 = "CIKGULAJU_PPKI_PTMK6_REVIEWED"
KEY_PTMK6 = FLAG_PTMK6 + "_KEY"
_RANGES_PTMK6 = {'1': (1, 2, 3), '2': (4, 5, 6, 7), '3': (8, 9, 10, 11), '4': (12, 13, 14), '5': (15, 16, 17)}
_CAT_PTMK6 = '62ec0d8442bc247001de612065bde17044945682b9b6a1272dd302a945486b6b'
_LOCK_PTMK6 = {'cipher': '30fb279854b48703cf9bb8185e344c60a6096edb4316c757beba48d81aae3c77', 'plain': 'cab6b21c659e64106ab7fcec3ec04aebdb5b7b4c88082b8c8372081df53d0913', 'size': 70192, 'files': 17}
FLAG_PJ3 = "CIKGULAJU_PPKI_PJ3_REVIEWED"
KEY_PJ3 = FLAG_PJ3 + "_KEY"
_RANGES_PJ3 = {'1': (1, 2, 3), '2': (4, 5), '3': (6, 7, 8), '4': (9, 10, 11, 12, 13), '5': (14, 15), '6': (16, 17), '7': (18, 19), '8': (20, 21)}
_CAT_PJ3 = 'c04c86bf36963ed393707e83e44993c3d693327d02a9da0a0cbbb3c76febb254'
_LOCK_PJ3 = {'cipher': 'd9dffc21dddefa99451b44b9c7a45cde3a5257d1aed36c105e2f2ede32d5a7fd', 'plain': '2194af15fe8d14120d4e1fb23938b776f949a299134b0f3f841c3d94a8a21cf6', 'size': 79168, 'files': 21}
FLAG_MATH3 = "CIKGULAJU_PPKI_MATH3_REVIEWED"
KEY_MATH3 = FLAG_MATH3 + "_KEY"
_RANGES_MATH3 = {'1': (1, 2, 3, 4, 5, 6, 7, 8, 9), '2': (10, 11, 12, 13, 14, 15, 16), '3': (17, 18, 19, 20, 21, 22), '4': (23, 24, 25, 26, 27, 28, 29, 30), '5': (31, 32, 33, 34, 35, 36, 37, 38)}
_CAT_MATH3 = 'fd5942d042574b9025b494494d8115fdb15312c99a56475f4c0364dd603d2fb0'
_LOCK_MATH3 = {'cipher': '7d549c46d36ee968972c145e74d23c953219cc722b0e2d2f304b906d88b07fb8', 'plain': 'ba3381c40762771b797a1277132132be3fdfa6c7d045025da80c4cfa4b4c9e64', 'size': 113056, 'files': 38}
FLAG_MUSIC4 = "CIKGULAJU_PPKI_MUSIC4_REVIEWED"
KEY_MUSIC4 = FLAG_MUSIC4 + "_KEY"
_RANGES_MUSIC4 = {'1': (1, 2, 3), '2': (4, 5, 6), '3': (7, 8), '4': (9, 10), '5': (11, 12), '6': (13, 14)}
_CAT_MUSIC4 = 'a5b8bb65e334f3b444069e222da31039b847a1f7155e8c0e3bb599825003bbbe'
_LOCK_MUSIC4 = {'cipher': '350657b8fe6b5eb261db0a832624f71cc2894fb6656446fb0b96ad1f93789a62', 'plain': '03846e7a5513168b20f5d170ea0ea2b293c62a8b8542965e8f132c5bd73c983c', 'size': 64672, 'files': 14}

FLAG_MORAL4 = 'CIKGULAJU_PPKI_MORAL4_REVIEWED'
KEY_MORAL4 = FLAG_MORAL4 + "_KEY"
_RANGES_MORAL4 = {'1': (1, 2), '2': (3, 4), '3': (5, 6), '4': (7, 8), '5': (9, 10), '6': (11, 12), '7': (13, 14), '8': (15, 16), '9': (17, 18), '10': (19, 20), '11': (21, 22), '12': (23, 24), '13': (25, 26), '14': (27, 28)}
_CAT_MORAL4 = 'a9ffc001e1604ade5c09beb5e876ae0534f95c3b6e7ede8967597e5228dfd9a8'
_LOCK_MORAL4 = {'cipher': '30ce40b615f985c8e7f67d78ec8d306b39f155947557f4301112af35703bd4dd', 'plain': 'a9ed43c915ffd70a3c26917016fabcbbe1979fe3213ba29746a1ff7f3161a149', 'size': 92080, 'files': 28}

FLAG_PSSAS5 = 'CIKGULAJU_PPKI_PSSAS5_REVIEWED'
KEY_PSSAS5 = FLAG_PSSAS5 + "_KEY"
_RANGES_PSSAS5 = {'1': (1, 2, 3, 4), '2': (5, 6, 7, 8), '3': (9, 10, 11, 12), '4': (13, 14, 15, 16, 17), '5': (18, 19, 20, 21), '6': (22, 23, 24, 25), '7': (26, 27, 28, 29)}
_CAT_PSSAS5 = '3858e7f6a6053a6dd488ba6225950c2e5499e11ef93fe001b697445051caa125'
_LOCK_PSSAS5 = {'cipher': '7f2373831427473a955b85ca0da0bc9b06d8c2f4f9a2caa68e18960f32c94543', 'plain': 'c502f66f10acd9d7d77eea9a4c205b60e5b3aa7ca3970b8165a9433851f2cae2', 'size': 93712, 'files': 29}

FLAG_PSSAS6 = 'CIKGULAJU_PPKI_PSSAS6_REVIEWED'
KEY_PSSAS6 = FLAG_PSSAS6 + "_KEY"
_RANGES_PSSAS6 = {'1': (1, 2, 3), '2': (4, 5, 6), '3': (7, 8, 9), '4': (10, 11, 12, 13), '5': (14, 15, 16, 17), '6': (18, 19, 20, 21), '7': (22, 23, 24, 25)}
_CAT_PSSAS6 = 'd0c8a33a562f5dc779790b71bd92cecd391b5a35ddc540fcb755286d7371544a'
_LOCK_PSSAS6 = {'cipher': 'b87798f4533ba625356007a4bb1baedc6999d3a548f2b52039c62b728d24e164', 'plain': '52b9602a1e98410e4ac54f0c80212ad83c519c230203a4b58619fa619125de05', 'size': 85664, 'files': 25}

FLAG_MUSIC5 = 'CIKGULAJU_PPKI_MUSIC5_REVIEWED'
KEY_MUSIC5 = FLAG_MUSIC5 + "_KEY"
_RANGES_MUSIC5 = {'1': (1, 2, 3, 4), '2': (5, 6, 7), '3': (8, 9), '4': (10, 11, 12), '5': (13, 14), '6': (15, 16)}
_CAT_MUSIC5 = 'ad3e093c008bf79f708ec31ea8260f36e550395e86da0117ee2d25acddbefbb0'
_LOCK_MUSIC5 = {'cipher': '46c3fbe0b51961b05b12285731724d1e4dc0aad4714d3d8d5ac2899c511f9512', 'plain': '0202bf6fedc14e3736002f8d5baa10af1ef1984b74d8d65854b73513afe76027', 'size': 68032, 'files': 16}

FLAG_MUSIC6 = 'CIKGULAJU_PPKI_MUSIC6_REVIEWED'
KEY_MUSIC6 = FLAG_MUSIC6 + "_KEY"
_RANGES_MUSIC6 = {'1': (1, 2, 3, 4, 5), '2': (6, 7, 8), '3': (9, 10, 11, 12), '4': (13, 14, 15), '5': (16, 17), '6': (18, 19)}
_CAT_MUSIC6 = '055bb8c88aba3d2b2beda0ea3dbc379aa811e707500fef47ec271ffb24d4fe36'
_LOCK_MUSIC6 = {'cipher': 'c28a548eb82594515331bd66d6abb7e316811c5695b66888ddf2a8a2dae8843a', 'plain': 'bb2ecfa0dc1c1e7c036be6fe074a5d786f09e58a775db89ec76e537a12ef7e59', 'size': 73904, 'files': 19}

FLAG_PSV5 = 'CIKGULAJU_PPKI_PSV5_REVIEWED'
KEY_PSV5 = FLAG_PSV5 + "_KEY"
_RANGES_PSV5 = {'1': (1, 2, 3), '2': (4, 5, 6), '3': (7, 8, 9), '4': (10, 11, 12), '5': (13, 14, 15), '6': (16, 17, 18), '7': (19, 20, 21)}
_CAT_PSV5 = 'b69f7c298f0e22089c5c432b4abb5ad98b847b128b7bcbda3ffaed5a9dba42f1'
_LOCK_PSV5 = {'cipher': 'f1c897b82437bee873d3ede22f7690a8c243b61669a864474bb97d959cebe854', 'plain': '448511c8c4233834b7ee462e2bb5ec5a20a78b742529771cd4aefd8fb2b07850', 'size': 75840, 'files': 21}

FLAG_PSV6 = 'CIKGULAJU_PPKI_PSV6_REVIEWED'
KEY_PSV6 = FLAG_PSV6 + "_KEY"
_RANGES_PSV6 = {'1': (1, 2, 3), '2': (4, 5, 6), '3': (7, 8, 9), '4': (10, 11, 12), '5': (13, 14, 15)}
_CAT_PSV6 = '43df5ee0f976ca475079d8b432c6392ec1b90c16456f68751da081d74df7daa6'
_LOCK_PSV6 = {'cipher': '2e353746ba5ee3263c4480476c82c12de75778e9f9ec3ca772a26869e05faa3a', 'plain': '5fdb5a6adc845d44cfecf023ab5d9edab0d4015eb150f462f41b8ccf91887761', 'size': 64416, 'files': 15}

FLAG_SK3 = 'CIKGULAJU_PPKI_SK3_REVIEWED'
KEY_SK3 = FLAG_SK3 + "_KEY"
_RANGES_SK3 = {'1': (1, 2, 3, 4, 5, 6), '2': (7, 8, 9, 10, 11), '3': (12, 13, 14), '4': (15, 16), '5': (17, 18, 19), '6': (20, 21), '7': (22, 23, 24), '8': (25,), '9': (26, 27)}
_CAT_SK3 = 'fa5248886f25d0fcdd4cc7bfd77afabc5a8cdbfa34324b737a390fda551e6b32'
_LOCK_SK3 = {'cipher': 'adc8108444e1f05ed66fef6ba0a683cdd9d19294ec33bfaa39b649a92df86e4c', 'plain': '72cdbc80ac5a2cb43e19e31941bdbd2a16b104b33e545bc4592bc374379aa2e7', 'size': 88336, 'files': 27}

FLAG_KHA5 = 'CIKGULAJU_PPKI_KHA5_REVIEWED'
KEY_KHA5 = FLAG_KHA5 + "_KEY"
_RANGES_KHA5 = {'1': (1, 2), '2': (3, 4, 5, 6), '3': (7, 8, 9), '4': (10, 11, 12, 13), '5': (14, 15, 16)}
_CAT_KHA5 = '0f93c37379afec72b6ab9de090aac1cfaa0f3f925b777b4e6b3af6feb936bd1e'
_LOCK_KHA5 = {'cipher': '4a0c98c2a154f451642e416fc7c359ef83964801439ba33b5ff2b2203a1f7c4c', 'plain': 'fbf648f17506a2df7f741bff1f3cf8dee4c2ce138efe5689398a7b1fe321ffb3', 'size': 67104, 'files': 16}

FLAG_KHA6 = 'CIKGULAJU_PPKI_KHA6_REVIEWED'
KEY_KHA6 = FLAG_KHA6 + "_KEY"
_RANGES_KHA6 = {'1': (1, 2, 3, 4, 5), '2': (6, 7, 8, 9), '3': (10, 11, 12, 13), '4': (14, 15, 16, 17)}
_CAT_KHA6 = '7721efeba699984bf0c5ba4e51bf4a0d1baebee0d293702d74695127ed858395'
_LOCK_KHA6 = {'cipher': '752054a4f2fe1552d41aa6b71077f9e94a2c4a25cff6042ef6cd76ed267593ff', 'plain': 'bec0256781bacec2dcae209fc1f86c61c4227720be1f3351d21f51c2d4369410', 'size': 69344, 'files': 17}

FLAG_MORAL5 = 'CIKGULAJU_PPKI_MORAL5_REVIEWED'
KEY_MORAL5 = FLAG_MORAL5 + "_KEY"
_RANGES_MORAL5 = {'1': (1, 2), '2': (3, 4), '3': (5, 6), '4': (7, 8), '5': (9, 10), '6': (11, 12), '7': (13, 14), '8': (15, 16), '9': (17, 18), '10': (19, 20), '11': (21, 22), '12': (23, 24), '13': (25, 26), '14': (27, 28)}
_CAT_MORAL5 = 'b4fa3af4896ce234802b910ff3d181e22cffc4e17e6ca5c66baad5ea82d9f0fa'
_LOCK_MORAL5 = {'cipher': '4261871054af972a7dfaf7a57fb7472dd2bd794c966ba1bc5635ad75d41d0b80', 'plain': '4079775f8fb0b36431a4121a16e3e5bdf6db817290211b030fdf0a192ced6532', 'size': 88992, 'files': 28}

FLAG_EN3 = 'CIKGULAJU_PPKI_EN3_REVIEWED'
KEY_EN3 = FLAG_EN3 + "_KEY"
_RANGES_EN3 = {'1': (1, 2, 3, 4, 5, 6), '2': (7, 8, 9, 10, 11), '3': (12, 13, 14, 15, 16), '4': (17, 18, 19, 20, 21, 22), '5': (23, 24, 25, 26, 27, 28), '6': (29, 30, 31, 32, 33, 34, 35), '7': (36, 37, 38, 39, 40, 41), '8': (42, 43, 44, 45, 46), '9': (47, 48, 49, 50, 51), '10': (52, 53, 54, 55, 56), '11': (57, 58, 59, 60, 61), '12': (62, 63, 64, 65, 66, 67)}
_CAT_EN3 = '4dfbf807292e7e4d974de4e8b5e1c5e15089e2be108a4aaa1bf4b64f2b687ab8'
_LOCK_EN3 = {'cipher': 'cac41cc515559d2d5630acde0b461acd20a41c4ffd4f9efaf0020696650e5a09', 'plain': '3b2a21ec13bb07e70518980f30ab88eae20342720f7da72cd49b3d88befb462b', 'size': 142992, 'files': 67}

FLAG_EN4 = 'CIKGULAJU_PPKI_EN4_REVIEWED'
KEY_EN4 = FLAG_EN4 + "_KEY"
_RANGES_EN4 = {'1': (1, 2, 3, 4, 5, 6, 7), '2': (8, 9, 10, 11, 12, 13, 14), '3': (15, 16, 17, 18, 19, 20), '4': (21, 22, 23, 24, 25, 26), '5': (27, 28, 29, 30, 31, 32), '6': (33, 34, 35, 36, 37, 38), '7': (39, 40, 41, 42, 43, 44), '8': (45, 46, 47, 48, 49, 50), '9': (51, 52, 53, 54, 55, 56), '10': (57, 58, 59, 60, 61, 62), '11': (63, 64, 65, 66, 67, 68), '12': (69, 70, 71, 72, 73, 74)}
_CAT_EN4 = 'ad9a5e31087310d1d5fc03ac406b1a3ee2f13706f4b22146a2baf6e5375dace8'
_LOCK_EN4 = {'cipher': '3a4e7098b067956bdfc2fc6fdd78a8ca253d7aed85d67fcc4124816b8e37344e', 'plain': '22fa0d02d203c10bc5708847281320653b8a4143d605e381d4a908b03b2c4e13', 'size': 154016, 'files': 74}

FLAG_EN5 = 'CIKGULAJU_PPKI_EN5_REVIEWED'
KEY_EN5 = FLAG_EN5 + "_KEY"
_RANGES_EN5 = {'1': (1, 2, 3, 4, 5, 6, 7), '2': (8, 9, 10, 11, 12, 13), '3': (14, 15, 16, 17, 18, 19), '4': (20, 21, 22, 23, 24, 25), '5': (26, 27, 28, 29, 30, 31), '6': (32, 33, 34, 35, 36, 37), '7': (38, 39, 40, 41, 42, 43), '8': (44, 45, 46, 47, 48, 49), '9': (50, 51, 52, 53, 54, 55), '10': (56, 57, 58, 59, 60, 61), '11': (62, 63, 64, 65, 66, 67), '12': (68, 69, 70, 71, 72, 73)}
_CAT_EN5 = '253431b9ba4c3e5a644eeeeb3e23bb6b929547d30ad6a70966010a283ce49ff0'
_LOCK_EN5 = {'cipher': 'a6584e3c76744e8f5e16c8bfbb3ed07d634c421f8bef5f4153faf72272bb8a8e', 'plain': 'a89bb813274d5e6c85698b164b795c8da33977864cf35e02ed7dd2d7e8490d7d', 'size': 148880, 'files': 73}

FLAG_EN6 = 'CIKGULAJU_PPKI_EN6_REVIEWED'
KEY_EN6 = FLAG_EN6 + "_KEY"
_RANGES_EN6 = {'1': (1, 2, 3, 4, 5, 6), '2': (7, 8, 9, 10, 11, 12), '3': (13, 14, 15, 16, 17, 18, 19), '4': (20, 21, 22, 23, 24), '5': (25, 26, 27, 28, 29, 30), '6': (31, 32, 33, 34, 35, 36), '7': (37, 38, 39, 40, 41, 42), '8': (43, 44, 45, 46, 47, 48), '9': (49, 50, 51, 52, 53, 54), '10': (55, 56, 57, 58, 59, 60), '11': (61, 62, 63, 64, 65, 66), '12': (67, 68, 69, 70, 71, 72)}
_CAT_EN6 = '2a44dfc67f62eb31cb4819264928d642deeab5bfa424818d3880e39f68f63ff0'
_LOCK_EN6 = {'cipher': '3fd86f95fd50bc2fc0c309dd0bc770d08ce6d068007a0d3b87c2547e71f2a60e', 'plain': '6ba7247138ea188c71eaaa2605cedcd4d5f1e8c950e78e083f527c3e31d4db0c', 'size': 150416, 'files': 72}

FLAG_BM5 = 'CIKGULAJU_PPKI_BM5_REVIEWED'
KEY_BM5 = FLAG_BM5 + "_KEY"
_RANGES_BM5 = {'1': (1, 2, 3, 4, 5), '2': (6, 7, 8, 9, 10), '3': (11, 12, 13, 14, 15, 16), '4': (17, 18, 19, 20), '5': (21, 22, 23, 24, 25), '6': (26, 27, 28, 29, 30), '7': (31, 32, 33, 34, 35), '8': (36, 37, 38, 39), '9': (40, 41, 42, 43, 44), '10': (45, 46, 47, 48), '11': (49, 50, 51, 52, 53), '12': (54, 55, 56, 57, 58), '13': (59, 60, 61, 62), '14': (63, 64, 65, 66, 67), '15': (68, 69, 70, 71, 72, 73), '16': (74, 75, 76, 77, 78), '17': (79, 80, 81, 82, 83), '18': (84, 85, 86, 87)}
_CAT_BM5 = 'b31e395cfec9daca436d13af1dce055cca2518b8ddcc58591aed64a0c1a87b15'
_LOCK_BM5 = {'cipher': '91a4e347abd6505ffe50f78db531b414d6d21d45eccf798efe62224d2667b4cf', 'plain': '693951d23493323bd0e13d00f3bcb7c6ba7f4f99930b614ad374a4204e4b0b9c', 'size': 185120, 'files': 87}

FLAG_KHA4 = 'CIKGULAJU_PPKI_KHA4_REVIEWED'
KEY_KHA4 = FLAG_KHA4 + "_KEY"
_RANGES_KHA4 = {'1': (1, 2, 3, 4, 5, 36, 6), '2': (7, 8, 9, 10, 11, 12, 13, 14, 15, 16), '3': (17, 18, 19, 20, 21, 22, 23, 24), '4': (25, 26, 27, 28, 29), '5': (30, 31, 32, 33, 34, 35)}
_CAT_KHA4 = 'f73e42908ac60dd484fc4cec435c5e09e3e3e9b13a0d7d788db41e87a7c5a07a'
_LOCK_KHA4 = {'cipher': '98026c5a5c0d62f80420af3c069de5a401b99c7013f99ed7f6c2380e2895208f', 'plain': '6d9ad315766f634d6e626b4d7ed5979a7afbafe7ecead5b5d570b2d868a076d1', 'size': 100960, 'files': 36}

FLAG_BM6 = 'CIKGULAJU_PPKI_BM6_REVIEWED'
KEY_BM6 = FLAG_BM6 + "_KEY"
_RANGES_BM6 = {'1': (1, 2, 3, 4, 5, 6, 7), '2': (8, 9, 10, 11, 12, 13, 14, 15), '3': (16, 17, 18, 19, 20, 21, 22, 23), '4': (24, 25, 26, 27, 28, 29, 30, 31, 32), '5': (33, 34, 35, 36, 37, 38, 39), '6': (40, 41, 42, 43, 44, 45, 46, 47, 48), '7': (49, 50, 51, 52, 53, 54, 55), '8': (56, 57, 58, 59, 60, 61, 62, 63), '9': (64, 65, 66, 67, 68, 69, 70, 71, 72), '10': (73, 74, 75, 76, 77, 78, 79), '11': (80, 81, 82, 83, 84, 85, 86), '12': (87, 88, 89, 90, 91, 92, 93, 94), '13': (95, 96, 97, 98, 99, 100, 101, 102), '14': (103, 104, 105, 106, 107, 108, 109, 110), '15': (111, 112, 113, 114, 115, 116, 117, 118, 119), '16': (120, 121, 122, 123, 124, 125, 126), '17': (127, 128, 129, 130, 131, 132, 133, 134), '18': (135, 136, 137, 138, 139, 140, 141)}
_CAT_BM6 = '07edf19e8d4442c60d57d78241a00a63dd0c9388038a8db30e56fa91ebc7e397'
_LOCK_BM6 = {'cipher': '0441a3150deb368db91fd21bccb10ad36646cea9f13bf9aa7af1e141e75f8706', 'plain': '740e75c413f4f4a3721e599d0f8785af68b924c9df555fcb6212d37f1a91b431', 'size': 293760, 'files': 141}

FLAG_BM4 = 'CIKGULAJU_PPKI_BM4_REVIEWED'
KEY_BM4 = FLAG_BM4 + '_KEY'
_RANGES_BM4 = {'1': (1, 2, 3, 4, 5), '2': (6, 7, 8, 9, 10), '3': (11, 12, 13), '4': (14, 15, 16, 17), '5': (18, 19, 20, 21, 22, 23), '6': (24, 25, 26, 27, 28), '7': (29, 30, 31, 32), '8': (33, 34, 35, 36, 37), '9': (38, 39, 40, 41, 42), '10': (43, 44, 45, 46, 47), '11': (48, 49, 50, 51, 52, 53), '12': (54, 55, 56), '13': (57, 58, 59, 60, 61), '14': (62, 63, 64, 65, 66), '15': (67, 68, 69, 70), '16': (71, 72, 73, 74, 75), '17': (76, 77, 78, 79, 80), '18': (81, 82, 83, 84), '19': (85, 86, 87, 88), '20': (89, 90, 91, 92, 93), '21': (94, 95, 96)}
_CAT_BM4 = '7a9fb2c02574b33faf2a2be68fc3a57ebb3e61e47ada62fdcc364be73dd5da98'
_LOCK_BM4 = {'cipher': 'cb8b27be9ded73aff96495b67d2b2451769062f6ec0a38301c3c8c18a7f5a5e4', 'plain': 'eb9b32861565a5fef62e50e602770ec63e4a77b1fb157862afef4e86e90702d4', 'size': 210624, 'files': 96}

_RELEASES = { '2en010': ('CIKGULAJU_PPKI_EN2_SP322_REVIEWED', 'CIKGULAJU_PPKI_EN2_SP322_REVIEWED_KEY', {'3': (10,)}, {'size': 38128, 'cipher': 'b0bedbb58f9d2c3aa18d1feb201bfdc3a3fef08b26c3a1a17dad232c89ddcc00', 'plain': 'a6ca91341b98ba07c85e6b1cb11c1c55c639ce286326529acfa9caa06c332b3f', 'files': 1}),
     '2bmx086': ('CIKGULAJU_PPKI_BM2_SP324_REVIEWED', 'CIKGULAJU_PPKI_BM2_SP324_REVIEWED_KEY', {'17': (86,)}, {'size': 38032, 'cipher': '07bca81e604899342e03847aa778c666fc076084583594f2e755ffbc050fcc3b', 'plain': 'e33abd653bd73a43f9f1ea570ea9dab81907be86b59405e7e717affc1a780156', 'files': 1}),
    2: (FLAG, KEY, RANGES, _LOCK), 3: (FLAG3, KEY3, RANGES3, _LOCK3),
             4: (FLAG4, KEY4, RANGES4, _LOCK4), 5: (FLAG5, KEY5, RANGES5, _LOCK5),
             6: (FLAG6, KEY6, RANGES6, _LOCK6), "2en": (FLAG_EN, KEY_EN, _RANGES_EN, _LOCK_EN),
             "2bm": (FLAG_BM, KEY_BM, _RANGES_BM, _LOCK_BM),
             "2math": (FLAG_MATH, KEY_MATH, _RANGES_MATH, _LOCK_MATH),
             "2bmx": (FLAG_BMX, KEY_BMX, _RANGES_BMX, _LOCK_BMX),
             "2moral": (FLAG_MORAL2, KEY_MORAL2, _RANGES_MORAL2, _LOCK_MORAL2),
             "3bm": (FLAG_BM3, KEY_BM3, _RANGES_BM3, _LOCK_BM3),
             "2moralx": (FLAG_MORAL2X, KEY_MORAL2X, _RANGES_MORAL2X, _LOCK_MORAL2X),
             "3bmx": (FLAG_BM3X, KEY_BM3X, _RANGES_BM3X, _LOCK_BM3X),
             "2moralz": (FLAG_MORAL2Z, KEY_MORAL2Z, _RANGES_MORAL2Z, _LOCK_MORAL2Z),
             "2moralw": (FLAG_MORAL2W, KEY_MORAL2W, _RANGES_MORAL2W, _LOCK_MORAL2W),
             "3bmz": (FLAG_BM3Z, KEY_BM3Z, _RANGES_BM3Z, _LOCK_BM3Z),
             "3bmw": (FLAG_BM3W, KEY_BM3W, _RANGES_BM3W, _LOCK_BM3W),
             "3bmv": (FLAG_BM3V, KEY_BM3V, _RANGES_BM3V, _LOCK_BM3V),
             "3bmu": (FLAG_BM3U, KEY_BM3U, _RANGES_BM3U, _LOCK_BM3U),
             "3bmt": (FLAG_BM3T, KEY_BM3T, _RANGES_BM3T, _LOCK_BM3T),
             "3bms": (FLAG_BM3S, KEY_BM3S, _RANGES_BM3S, _LOCK_BM3S),
             "3bmr": (FLAG_BM3R, KEY_BM3R, _RANGES_BM3R, _LOCK_BM3R),
             "3bmq": (FLAG_BM3Q, KEY_BM3Q, _RANGES_BM3Q, _LOCK_BM3Q),
             "3bmp": (FLAG_BM3P, KEY_BM3P, _RANGES_BM3P, _LOCK_BM3P),
             "2pj": (FLAG_PJ2, KEY_PJ2, _RANGES_PJ2, _LOCK_PJ2),
             "2psk": (FLAG_PSK2, KEY_PSK2, _RANGES_PSK2, _LOCK_PSK2),
             "4ptmk": (FLAG_PTMK4, KEY_PTMK4, _RANGES_PTMK4, _LOCK_PTMK4),
             "2pi": (FLAG_PI2, KEY_PI2, _RANGES_PI2, _LOCK_PI2),
             "4kha": (FLAG_KHA4, KEY_KHA4, _RANGES_KHA4, _LOCK_KHA4),
             "5bm": (FLAG_BM5, KEY_BM5, _RANGES_BM5, _LOCK_BM5),
             "4bm": (FLAG_BM4, KEY_BM4, _RANGES_BM4, _LOCK_BM4),
             "6bm": (FLAG_BM6, KEY_BM6, _RANGES_BM6, _LOCK_BM6),
             "3moral": (FLAG_MORAL3, KEY_MORAL3, _RANGES_MORAL3, _LOCK_MORAL3),
             "5ptmk": (FLAG_PTMK5, KEY_PTMK5, _RANGES_PTMK5, _LOCK_PTMK5),
             "6ptmk": (FLAG_PTMK6, KEY_PTMK6, _RANGES_PTMK6, _LOCK_PTMK6),
             "3pj": (FLAG_PJ3, KEY_PJ3, _RANGES_PJ3, _LOCK_PJ3),
             "3math": (FLAG_MATH3, KEY_MATH3, _RANGES_MATH3, _LOCK_MATH3),
             "4muz": (FLAG_MUSIC4, KEY_MUSIC4, _RANGES_MUSIC4, _LOCK_MUSIC4),
             "3en": (FLAG_EN3, KEY_EN3, _RANGES_EN3, _LOCK_EN3),
             "4en": (FLAG_EN4, KEY_EN4, _RANGES_EN4, _LOCK_EN4),
             "5en": (FLAG_EN5, KEY_EN5, _RANGES_EN5, _LOCK_EN5),
             "6en": (FLAG_EN6, KEY_EN6, _RANGES_EN6, _LOCK_EN6),
             "5moral": (FLAG_MORAL5, KEY_MORAL5, _RANGES_MORAL5, _LOCK_MORAL5),
             "6kha": (FLAG_KHA6, KEY_KHA6, _RANGES_KHA6, _LOCK_KHA6),
             "5kha": (FLAG_KHA5, KEY_KHA5, _RANGES_KHA5, _LOCK_KHA5),
             "3psk": (FLAG_SK3, KEY_SK3, _RANGES_SK3, _LOCK_SK3),
             "6psv": (FLAG_PSV6, KEY_PSV6, _RANGES_PSV6, _LOCK_PSV6),
             "5psv": (FLAG_PSV5, KEY_PSV5, _RANGES_PSV5, _LOCK_PSV5),
             "6muz": (FLAG_MUSIC6, KEY_MUSIC6, _RANGES_MUSIC6, _LOCK_MUSIC6),
             "5muz": (FLAG_MUSIC5, KEY_MUSIC5, _RANGES_MUSIC5, _LOCK_MUSIC5),
             "6pssas": (FLAG_PSSAS6, KEY_PSSAS6, _RANGES_PSSAS6, _LOCK_PSSAS6),
             "5pssas": (FLAG_PSSAS5, KEY_PSSAS5, _RANGES_PSSAS5, _LOCK_PSSAS5),
             "4moral": (FLAG_MORAL4, KEY_MORAL4, _RANGES_MORAL4, _LOCK_MORAL4)}
_LOCAL_RELEASES = {(2, MORAL_SUBJECT): ("2moral", "2moralx", "2moralz", "2moralw"), (3, MALAY_SUBJECT): ("3bm", "3bmx", "3bmz", "3bmw", "3bmv", "3bmu", "3bmt", "3bms", "3bmr", "3bmq", "3bmp"), (2, 'PENDIDIKAN_JASMANI_PPKI'): ('2pj',), (2, 'PENDIDIKAN_SENI_KREATIF_PPKI'): ('2psk',), (4, 'PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI'): ('4ptmk',), (2, 'PENDIDIKAN_ISLAM_PPKI'): ('2pi',), (4, 'KEMAHIRAN_HIDUP_ASAS_PPKI'): ('4kha',), (4, 'BAHASA_MELAYU_PPKI'): ('4bm',), (5, 'BAHASA_MELAYU_PPKI'): ('5bm',), (6, 'BAHASA_MELAYU_PPKI'): ('6bm',), (3, MORAL_SUBJECT): ('3moral',), (5, 'PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI'): ('5ptmk',), (6, 'PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI'): ('6ptmk',), (3, 'PENDIDIKAN_JASMANI_PPKI'): ('3pj',), (3, MATH_SUBJECT): ('3math',), (4, 'PENDIDIKAN_MUZIK_PPKI'): ('4muz',), (3, 'BAHASA_INGGERIS_PPKI'): ('3en',), (4, 'BAHASA_INGGERIS_PPKI'): ('4en',), (5, 'BAHASA_INGGERIS_PPKI'): ('5en',), (6, 'BAHASA_INGGERIS_PPKI'): ('6en',), (5, 'PENDIDIKAN_MORAL_PPKI'): ('5moral',), (6, 'KEMAHIRAN_HIDUP_ASAS_PPKI'): ('6kha',), (5, 'KEMAHIRAN_HIDUP_ASAS_PPKI'): ('5kha',), (3, 'PENDIDIKAN_SENI_KREATIF_PPKI'): ('3psk',), (6, 'PENDIDIKAN_SENI_VISUAL_PPKI'): ('6psv',), (5, 'PENDIDIKAN_SENI_VISUAL_PPKI'): ('5psv',), (6, 'PENDIDIKAN_MUZIK_PPKI'): ('6muz',), (5, 'PENDIDIKAN_MUZIK_PPKI'): ('5muz',), (6, 'PENDIDIKAN_SAINS_SOSIAL_ALAM_SEKITAR_PPKI'): ('6pssas',), (5, 'PENDIDIKAN_SAINS_SOSIAL_ALAM_SEKITAR_PPKI'): ('5pssas',), (4, 'PENDIDIKAN_MORAL_PPKI'): ('4moral',)}
_LOCAL_CATALOG_SHA = {"2moral": _CAT_MORAL2, "3bm": _CAT_BM3,
                      "2moralx": _CAT_MORAL2X, "3bmx": _CAT_BM3X, "2moralz": _CAT_MORAL2Z, "2moralw": _CAT_MORAL2W, "3bmz": _CAT_BM3Z, "3bmw": _CAT_BM3W, "3bmv": _CAT_BM3V, "3bmu": _CAT_BM3U, "3bmt": _CAT_BM3T, "3bms": _CAT_BM3S, "3bmr": _CAT_BM3R, "3bmq": _CAT_BM3Q, "3bmp": _CAT_BM3P, "2pj": _CAT_PJ2, "2psk": _CAT_PSK2, "4ptmk": _CAT_PTMK4, "2pi": _CAT_PI2, "4kha": _CAT_KHA4, "5bm": _CAT_BM5, "4bm": _CAT_BM4, "6bm": _CAT_BM6, "3moral": _CAT_MORAL3, "5ptmk": _CAT_PTMK5, "6ptmk": _CAT_PTMK6, "3pj": _CAT_PJ3, "3math": _CAT_MATH3, "4muz": _CAT_MUSIC4, "3en": _CAT_EN3, "4en": _CAT_EN4, "5en": _CAT_EN5, "6en": _CAT_EN6, "5moral": _CAT_MORAL5, "6kha": _CAT_KHA6, "5kha": _CAT_KHA5, "3psk": _CAT_SK3, "6psv": _CAT_PSV6, "5psv": _CAT_PSV5, "6muz": _CAT_MUSIC6, "5muz": _CAT_MUSIC5, "6pssas": _CAT_PSSAS6, "5pssas": _CAT_PSSAS5, "4moral": _CAT_MORAL4}

def _release_id(selection):
    year = selection.get("year")
    if type(year) is not int:
        return None
    if selection.get("subject") == SUBJECT:
        return year
    if selection.get("subject") == ENGLISH_SUBJECT and year == 2:
        return "2en"
    if selection.get("subject") == MALAY_SUBJECT and year == 2:
        unit = selection.get("unit")
        return "2bmx" if isinstance(unit, str) and unit in _RANGES_BMX else "2bm"
    if selection.get("subject") == MATH_SUBJECT and year == 2:
        return "2math"
    subject = selection.get("subject")
    if not isinstance(subject, str) or not isinstance(selection.get("unit"), str):
        return None
    return next((ident for ident in _LOCAL_RELEASES.get((year, subject), ())
                 if selection["unit"] in _RELEASES[ident][2]), None)

def eligible(selection):
    lesson = selection.get("lesson")
    unit = selection.get("unit")
    year = _release_id(selection)
    return (year in _RELEASES
            and isinstance(lesson, str) and re.fullmatch(r"\d{3}", lesson) is not None
            and isinstance(unit, str) and int(lesson) in _RELEASES[year][2].get(unit, ()))

def enabled(selection):
    return eligible(selection) and release_setting(_RELEASES[_release_id(selection)][0]) == "1"

def math_catalog(year):
    if type(year) is int and year == 3:
        return local_catalog(year, MATH_SUBJECT)
    if type(year) is not int or year != 2 or release_setting(FLAG_MATH) != "1":
        return []
    return _math_catalog()


@lru_cache(maxsize=1)
def _math_catalog():
    rows = json.loads(Path(__file__).with_name("ppki_reviewed_math_catalog.json").read_text())
    if {u["value"]:tuple(int(r["value"]) for r in u["lessons"]) for u in rows} != _RANGES_MATH:
        raise ValueError("Wrong mathematics catalogue")
    return rows


def malay_extended_catalog(year):
    if type(year) is not int or year != 2 or release_setting(FLAG_BMX) != "1":
        return []
    return _malay_extended_catalog()


@lru_cache(maxsize=1)
def _malay_extended_catalog():
    raw = Path(__file__).with_name("ppki_reviewed_bm_extended_catalog.json").read_bytes()
    if sha256(raw).hexdigest() != _BMX_CATALOG_SHA256:
        raise ValueError("Wrong extended Malay catalogue")
    rows = json.loads(raw)
    if {u["value"]: tuple(int(r["value"]) for r in u["lessons"]) for u in rows} != _RANGES_BMX:
        raise ValueError("Wrong extended Malay lesson identities")
    return rows


def local_catalog(year, subject):
    if type(year) is not int:
        return []
    rows = []
    for ident in _LOCAL_RELEASES.get((year, subject), ()):
        flag, key, _, _ = _RELEASES[ident]
        if release_setting(flag) == "1" and re.fullmatch(r"[0-9a-f]{64}", release_setting(key, "")):
            rows.extend(_local_catalog(ident))
    return rows


@lru_cache(maxsize=21)
def _local_catalog(ident):
    raw = Path(__file__).with_name(f"ppki_reviewed_{ident}_catalog.json").read_bytes()
    limit = 42_000 if ident == "6bm" else 30_000
    if len(raw) > limit or sha256(raw).hexdigest() != _LOCAL_CATALOG_SHA[ident]:
        raise ValueError("Wrong local PPKI catalogue")
    rows = json.loads(raw)
    if {u["value"]: tuple(int(r["value"]) for r in u["lessons"]) for u in rows} != _RELEASES[ident][2]:
        raise ValueError("Wrong local PPKI lesson identities")
    return rows


@lru_cache(maxsize=30)
def _assets(year):
    _, env_key, _, lock = _RELEASES[year]
    key = release_setting(env_key, "")
    if not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError("Missing release key")
    source = Path(__file__).with_name(f"ppki_reviewed_y{year}.b64").read_bytes()
    if len(source) > {"4bm": 400_000, "6bm": 400_000, "3bmw": 820_000, "3bmv": 610_000, "3bmu": 650_000, "3bmt": 610_000, "3bms": 650_000, "3bmr": 700_000, "3bmq": 900_000, "3bmp": 900_000}.get(year, 320_000):
        raise ValueError("Source size exceeded")
    encrypted = b64decode(b"".join(source.split()), validate=True)
    if len(encrypted) != lock["size"] or sha256(encrypted).hexdigest() != lock["cipher"]:
        raise ValueError("Wrong encrypted release")
    for attempt in range(2):
        try:
            result = subprocess.run(
                ["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
                 "-md", "sha256", "-pass", "env:" + env_key],
                input=encrypted, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
                check=True, env={env_key: key, "PATH": os.defpath},
            ).stdout
            break
        except subprocess.TimeoutExpired:
            if attempt:
                raise
    if sha256(result).hexdigest() != lock["plain"]:
        raise ValueError("Wrong source release")
    limit = 5_250_000 if year in ("4bm", "6bm") else 4_000_000
    with GzipFile(fileobj=BytesIO(result)) as compressed:
        raw = compressed.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Source exceeds limit")
    a = json.loads(raw)
    expected = {f"{n:03d}" for ns in _RELEASES[year][2].values() for n in ns}
    if len(expected) != lock["files"] or set(a["docs"]) != expected:
        raise ValueError("Wrong release inventory")
    base = b64decode(a["base"], validate=True)
    return base, a["docs"], a.get("bbm", {})

_SP_REVISION = {('2bmx', '086'): '2bmx086', ('2en', '010'): '2en010'}

def _revision_id(release_id, lesson, unit):
    candidate = _SP_REVISION.get((release_id, lesson))
    if candidate:
        flag, key, ranges, _ = _RELEASES[candidate]
        if (release_setting(flag) == "1" and re.fullmatch(r"[0-9a-f]{64}", release_setting(key, ""))
                and int(lesson) in ranges.get(unit, ())):
            return candidate
    return release_id


def _word(selection):
    if not eligible(selection) or not valid_teacher_fields(selection.get("teacher")):
        raise ValueError("Unreviewed selection or invalid teacher fields")
    meta = selection["teacher"]
    release_id = _release_id(selection)
    english = release_id in ("2en", "3en", "4en", "5en", "6en")
    days = _DAYS_EN if english else _DAYS
    when = date.fromisoformat(meta["date"]) if meta["date"] else None
    values = {"CLASS": meta["class"], "DATE": when.strftime("%d/%m/%Y") if when else "",
              "DAY": days[when.weekday()] if when else "", "TIME": meta["time"], "STUDENTS": meta["students"]}
    base, docs, _ = _assets(_revision_id(release_id, selection["lesson"], selection["unit"]))
    xml = docs[selection["lesson"]]
    if type(release_id) is int and release_id in (2, 3):
        from web.ppki_life_activity3 import apply_reviewed
        xml = apply_reviewed(xml, release_id, selection["lesson"])
    for tag in values:
        if xml.count(f"__CL_{tag}__") != 1:
            raise ValueError("Template field mismatch")
    reflection = clean_reflection(meta.get("reflection", ""))
    for i in range(2 if release_id in ("2en", "2bm", "2math", "2bmx", "2moral", "3bm", "2moralx", "3bmx", "2moralz", "2moralw", "3bmz", "3bmw", "3bmv", "3bmu", "3bmt", "3bms") + _NEW_LOCAL_TWO_REFLECTION else 3):
        pat = rf"__CL_R{i}S__(.*?)__CL_R{i}E__"
        xml, count = re.subn(pat, lambda m: m.group(1) if not reflection else
                             (escape(" ".join(reflection.split())) if i == 0 else ""), xml, flags=re.S)
        if count != 1:
            raise ValueError("Reflection panel mismatch")
    xml = re.sub(r"__CL_(CLASS|DATE|DAY|TIME|STUDENTS)__",
                 lambda m: escape(str(values[m[1]] or "")), xml)
    out = BytesIO()
    with ZipFile(BytesIO(base)) as source, ZipFile(out, "w", ZIP_DEFLATED) as result:
        for name in source.namelist():
            result.writestr(name, source.read(name))
        result.writestr("word/document.xml", xml.encode("utf-8"))
    return out.getvalue()

def _pdf(word, *, timeout=18):
    from web.rpt_word_master_remote import convert
    return convert(word, 1, timeout=timeout)

def document(selection, fmt):
    if not enabled(selection) or fmt not in ("word", "pdf"):
        raise ValueError("Reviewed release is disabled")
    word = _word(selection)
    from web.rph_subject_palette import REVIEWED_PPKI, recolor_rph
    word = recolor_rph(word, selection.get("subject"), REVIEWED_PPKI)
    if fmt == "word":
        return BytesIO(word)
    # The two new cohorts use a slightly longer budget for the shared remote
    # converter. Preserve the existing budget for previously released cohorts.
    if _release_id(selection) in set(_NEW_LOCAL_TWO_REFLECTION) | {"2moral", "3bm", "2moralx", "3bmx", "2moralz", "2moralw", "3bmz", "3bmw", "3bmv", "3bmu", "3bmt", "3bms"}:
        return BytesIO(_pdf(word, timeout=29))
    return BytesIO(_pdf(word))



_BM_BBM = {
    ("7", "037"): ("3bmz", "Dua Sumber Bacaan"),
    ("8", "041"): ("3bmw", "Resipi dan Catatan"),
    ("8", "042"): ("3bmw", "Menu dan Label"),
    ("8", "043"): ("3bmw", "Menu dan Label"),
    ("8", "045"): ("3bmw", "Profil Rakan Rekaan"),
    ("9", "047"): ("3bmw", "Kad Perkataan Permainan"),
    ("9", "048"): ("3bmw", "Kad Frasa Permainan"),
    ("9", "049"): ("3bmw", "Kad Perkataan Permainan"),
    ("10", "052"): ("3bmv", "Kad Frasa Kebersihan"),
    ("10", "053"): ("3bmv", "Kad Model untuk Salinan"),
    ("10", "055"): ("3bmv", "Kad Watak Rekaan"),
    ("10", "056"): ("3bmv", "Kad Watak Rekaan"),
    ("11", "057"): ("3bmu", "Kad Bacaan dan Model Salinan"),
    ("11", "058"): ("3bmu", "Kad Bacaan dan Model Salinan"),
    ("11", "059"): ("3bmu", "Jalur Tulisan Frasa"),
    ("11", "060"): ("3bmu", "Jalur Tulisan Frasa"),
    ("11", "061"): ("3bmu", "Kad Jiran Rekaan"),
    ("11", "062"): ("3bmu", "Kad Jiran Rekaan"),
    ("12", "063"): ("3bmu", "Jalur Bacaan Frasa dan Ayat"),
    ("12", "064"): ("3bmu", "Jalur Bacaan Frasa dan Ayat"),
    ("12", "065"): ("3bmu", "Model Salinan Ayat Tunggal"),
    ("12", "066"): ("3bmu", "Model Salinan Ayat Tunggal"),
    ("12", "067"): ("3bmu", "Kad Potong Uji Minda"),
    ("13", "068"): ("3bmt", "Kad Frasa Rumah"),
    ("13", "069"): ("3bmt", "Jalur Ayat Bacaan"),
    ("13", "071"): ("3bmt", "Model Salinan Ayat"),
    ("13", "072"): ("3bmt", "Kad Jiran Rekaan"),
    ("14", "073"): ("3bms", "Kad Arahan Guru"),
    ("14", "074"): ("3bms", "Jalur Urutan Cerita"),
    ("14", "075"): ("3bms", "Jalur Bacaan Individu"),
    ("14", "076"): ("3bms", "Model Salinan Ayat"),
    ("14", "077"): ("3bms", "Kad Keluarga Jiran Rekaan"),
    ('15', '078'): ('3bmr', 'BBM Guru · Baca ayat tentang petugas beruniform'),
    ('15', '079'): ('3bmr', 'BBM Guru · Salin ayat tentang perbarisan'),
    ('15', '080'): ('3bmr', 'BBM Guru · Lengkapkan dan tulis ayat tentang petugas'),
    ('15', '081'): ('3bmr', 'BBM Guru · Tulis ayat daripada kata rangsangan'),
    ('15', '082'): ('3bmr', 'BBM Guru · Uji Minda: Bina ayat daripada gambar'),
    ('16', '083'): ('3bmq', 'BBM Guru · Ceritakan cara menjaga sungai'),
    ('16', '084'): ('3bmq', 'BBM Guru · Baca ayat tentang taman yang bersih'),
    ('16', '085'): ('3bmq', 'BBM Guru · Salin ayat tentang alam sekitar'),
    ('16', '087'): ('3bmq', 'BBM Guru · Ceritakan Maklumat Jiran Rekaan'),
    ('16', '086'): ('3bmq', 'BBM Guru · Lengkapkan ayat tentang lawatan'),
    ('17', '088'): ('3bmq', 'BBM Guru · Ceritakan langkah menanam'),
    ('17', '089'): ('3bmq', 'BBM Guru · Baca ayat tentang anak penyu'),
    ('17', '090'): ('3bmq', 'BBM Guru · Susun kata dan tulis ayat tentang tumbuhan'),
    ('17', '092'): ('3bmq', 'BBM Guru · Ceritakan Hobi Jiran Rekaan'),
    ('17', '091'): ('3bmq', 'BBM Guru · Tulis ayat daripada kata tanaman'),
    ('18', '093'): ('3bmp', 'BBM Guru · Ikut arahan mengasingkan bahan'),
    ('18', '094'): ('3bmp', 'BBM Guru · Baca ayat tentang hasil guna semula'),
    ('18', '095'): ('3bmp', 'BBM Guru · Salin ayat tentang sumbangan buku'),
    ('18', '096'): ('3bmp', 'BBM Guru · Padan kegunaan dan tulis ayat'),
    ('18', '097'): ('3bmp', 'BBM Guru · Tulis ayat tentang tindakan kitar semula'),
    ('18', '098'): ('3bmp', 'BBM Guru · Uji Minda: Cari kod dan tulis frasa'),
    ('18', '099'): ('3bmp', 'BBM Guru · Uji Minda: Baca kad ayat di stesen'),
    ('18', '100'): ('3bmp', 'BBM Guru · Uji Minda: Bina ayat tentang bilik bacaan'),
}


def bm_bbm_title(year, subject, unit, lesson):
    if type(year) is not int or (year, subject) != (3, MALAY_SUBJECT):
        return None
    item = _BM_BBM.get((unit, lesson))
    if not item:
        return None
    ident, title = item
    flag, key, _, _ = _RELEASES[ident]
    if release_setting(flag) == "1" and re.fullmatch(r"[0-9a-f]{64}", release_setting(key, "")):
        return title
    return None


def bm_kesenian_bbm_available(year, subject, unit, lesson):
    return bm_bbm_title(year, subject, unit, lesson) is not None


def bm_kesenian_bbm(year, subject, unit, lesson, fmt):
    if fmt not in {"word", "pdf"} or not bm_kesenian_bbm_available(year, subject, unit, lesson):
        raise ValueError("No reviewed PPKI teaching aid for this selection")
    ident, _ = _BM_BBM[(unit, lesson)]
    _, _, sources = _assets(ident)
    shared = {"058": "057", "060": "059", "062": "061", "064": "063", "066": "065"}
    asset = shared.get(lesson, lesson) if ident == "3bmu" else lesson
    source = sources if ident == "3bmz" else sources[asset]
    data = b64decode(source[fmt], validate=True)
    if not 8_000 <= len(data) <= 400_000 or not data.startswith(b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"):
        raise ValueError("Unexpected teaching aid format")
    return data
