"""Private prebuilt RPH Word packs, with no per-request document assembly."""
from hashlib import sha256
from pathlib import Path
import json
import os
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener

from flask import Blueprint, jsonify, request, send_file
from web.english_rpt_2027_http import _account
from web_v1_telegram_auth_routes import _config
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
# PSV uses the already reviewed 42 Word lessons for each KSSR SK year.
# The private Storage object is pinned by its byte count and native upload ETag.
PSV_ZIP = {
    ("kssr", "2", "PSV"): ("kssr-pendidikan-seni-visual-sk-tahun-2-v1.zip", "CikguLaju_RPH_Pendidikan_Seni_Visual_SK_Tahun_2_KSSR_Word.zip",
        42, 1525520, "3d1d82e8ece5c8963b28b5e5b3c8c5c198e6ed37d9c317d2e78dc81d61e74250", "aee408c7884549f7b5197a3ba98eff20-1"),
    ("kssr", "3", "PSV"): ("kssr-pendidikan-seni-visual-sk-tahun-3-v1.zip", "CikguLaju_RPH_Pendidikan_Seni_Visual_SK_Tahun_3_KSSR_Word.zip",
        42, 1525568, "966c19ec1c45c762759a980a55ef8413ccda00e326229c7d621096854e5ab5fd", "95060c03dfd4d619d218983de3d26dda-1"),
    ("kssr", "4", "PSV"): ("kssr-pendidikan-seni-visual-sk-tahun-4-v1.zip", "CikguLaju_RPH_Pendidikan_Seni_Visual_SK_Tahun_4_KSSR_Word.zip",
        42, 1523305, "f8947a34c1cba1b6d72f01cec461e911dca269654ce43b76809dfbc6728e7163", "d5d8737867b35bf5e51f706a9c1b6f28-1"),
    ("kssr", "5", "PSV"): ("kssr-pendidikan-seni-visual-sk-tahun-5-v1.zip", "CikguLaju_RPH_Pendidikan_Seni_Visual_SK_Tahun_5_KSSR_Word.zip",
        42, 1522316, "6a19aeed0a2c45def355cf0424a24da0cbcbefbb0a647404cd1dddfcd5c37319", "b2cb40a1805855297b899e5bd834d5c0-1"),
    ("kssr", "6", "PSV"): ("kssr-pendidikan-seni-visual-sk-tahun-6-v1.zip", "CikguLaju_RPH_Pendidikan_Seni_Visual_SK_Tahun_6_KSSR_Word.zip",
        42, 1526044, "a095210dd9130d6aecaaecd42eb552c08faf7ae002e96e7c547d036671f161b0", "34f016298599739fec6c054964701971-1"),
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
       for selection, p in PSV_ZIP.items()},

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


def _psv_zip_ready(config, selection):
    from web.transisi_zip_sales import _verify_bucket, ProfileUnavailable
    name, _, _, size, _, expected_tag = PSV_ZIP[selection]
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


def pack_ready(config, selection):
    if selection in PSV_ZIP:
        return _psv_zip_ready(config, selection)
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
            ready = pack_ready(config, selection)
            if not ready:
                return (jsonify(error="Bank RPH belum tersedia."), 404) if posting else jsonify(available=False)
            path, filename, count, size, archive_sha = pack
            if not posting:
                return jsonify(available=True, word_count=count, archive_bytes=size)
            url = _signed(config, path, filename)
            ok = _post(config, "/rest/v1/rpc/cikgulaju_reserve_partner_word_zip", {"p_uid": uid})
            if ok is False:
                return jsonify(error="Had 5 muat turun ZIP hari ini sudah dicapai."), 429
            if ok is not True:
                raise ValueError("Unconfirmed limit")
            return jsonify(url=url, word_count=count, sha256=archive_sha)
        except (ValueError, OSError, TypeError, AttributeError, KeyError):
            return jsonify(error="ZIP Word belum dapat disediakan. Sila cuba semula."), 503
    from web.rph_zip_sales import make_sales_blueprint
    bp.register_blueprint(make_sales_blueprint(PACKS, pack_ready, _signed))
    return bp
