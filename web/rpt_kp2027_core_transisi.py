
"""Approved, private KP2027 SK transition masters for three existing RPTs."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from web.kp2027_pj_private_web import _settings, _headers, NoRedirects

PINS = {
    "bahasa_melayu": {
        "docx": [
            "03e340f0b32a02f58daf749731eaa838cd745f1e7ecb08bb20b482d2b557cea3",
            98934
        ],
        "pdf": [
            "b37d87ed2a0a65c94ed47558db442b74982f2c86de70e906e942406df6e1a65b",
            1246930
        ]
    },
    "matematik": {
        "docx": [
            "e5665e8ec5e774833ee06730523cd20ead4b1129d98803270ecb81a4f697ffcc",
            87451
        ],
        "pdf": [
            "d7398b858394fa8f36433ffbb138ba61b0bc89b81ea20472e564c9a0dc11e000",
            923033
        ]
    },
    "alam_dan_manusia": {
        "docx": [
            "bbe7710c5e57ed3392e437e5e87b6d666cd61cd9cb251a0fdf8739bc233dcbca",
            91388
        ],
        "pdf": [
            "82c631d1056724bc5c5ad1224b76f2c89ee22240ebfc5838436e7e1eddc4609a",
            780179
        ]
    }
}
PAGES = {"bahasa_melayu": 56, "matematik": 42, "alam_dan_manusia": 37}
TABLE = "kp2027_core_transisi_private_rpt"

REVISED_PINS = {
    "bahasa_inggeris_sk": {
        "docx": [
            "75dec31fd20bd7bc4796fd7fabfc89dfd7b623799becd2f1e7d8ca5a4ceab9f2",
            78245
        ],
        "pdf": [
            "825c847eea1de90dad37e951fbb9a0fb14592d19e2d8a2a79ed319dffbda722c",
            455744
        ]
    },
    "bahasa_arab": {
        "docx": [
            "c4aba84500fff2ec7076b0e5000d62df52518a22b3f3082c06a0754329890e03",
            74326
        ],
        "pdf": [
            "2618dec8cb32c6cd14c4450e233c900d9b00ff1326578547925ba9a82c60746d",
            417962
        ]
    },
    "pendidikan_islam": {
        "docx": [
            "b6e4392b901e18c458da754626baf5624b0a3810205b803998bf051df2bb82d8",
            75979
        ],
        "pdf": [
            "e83862862ccfd2946c129a2963f19434f0b9c2cb6c1533cf88c639f35b8bd76b",
            405006
        ]
    },
    "pendidikan_moral": {
        "docx": [
            "834e8bc8ea7e47a80d81f752fcdb7469cc008c822c6dd22fd50fd4f5cffc569e",
            76540
        ],
        "pdf": [
            "872249827130150fb306b50b7fe24e484c8e26286054b615eea4bfa7912a9f0c",
            370890
        ]
    }
}
PINS.update(REVISED_PINS)
PAGES.update({"bahasa_inggeris_sk":20,"bahasa_arab":20,"pendidikan_islam":15,"pendidikan_moral":15})
REVISED_TABLE = "kp2027_four_transisi_private_rpt"

SJKC_PINS = {
    "bm_sjkc": {
        "docx": [
            "1b0a912aca8e3cdbcb6ce01ef79b20f10eee0af94e8e7e96f2cba4150cb42825",
            102058
        ],
        "pdf": [
            "e8ca6721e56b1dd70988992dc940cc8ffb72ddcc9d5b7431cd304a40d7628ff8",
            947021
        ]
    },
    "bc_sjkc": {
        "docx": [
            "4141051e39354b14d00e25bddd1ded742dea5c7f32c556ae0e964430fbd54799",
            140577
        ],
        "pdf": [
            "8c6d7d4bb702766b927e7707c7aca83905b6046f62c0350a001fac240b7fddd0",
            1108718
        ]
    }
}
PINS.update(SJKC_PINS)
PAGES.update({"bm_sjkc":41,"bc_sjkc":37})
SJKC_TABLE = "kp2027_sjkc_transisi_private_rpt"
BC_BILINGUAL_TABLE = "kp2027_bc_bilingual_transisi_rpt"
SJKC_ORIGINAL_WORD = {
    "bm_sjkc": "e27ab06ebadbee6f017a7e164214de93b5031da64b1022fc119b3b179ad8ed4b",
    "bc_sjkc": "660cc13641dc1ed65a2ca9c6e52a8965d1ab6f75dad6bf3663413608171fcbef"
}



def _candidate_pair(config, subject, opener=None):
    pins = PINS[subject]
    base, key = _settings(config)
    params = dict(subject="eq." + subject, release_state="eq.approved",
                  select="format,sha256,payload_b64", limit="3")
    client = opener or build_opener(NoRedirects()).open
    limit = 2048 + sum(4 * ((n + 2) // 3) for _, n in pins.values())
    table = (BC_BILINGUAL_TABLE if subject == "bc_sjkc" else SJKC_TABLE if subject in SJKC_PINS
             else REVISED_TABLE if subject in REVISED_PINS else TABLE)
    request = Request(base + "/rest/v1/" + table + "?" + urlencode(params), headers=_headers(key))
    with client(request, timeout=8) as response:
        if response.status != 200:
            raise ValueError("Private RPT unavailable")
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise ValueError("Private RPT response exceeds verified size")
    rows = json.loads(payload)
    if not isinstance(rows, list) or len(rows) != 2:
        raise ValueError("Approved RPT pair unavailable")
    pair = {}
    for row in rows:
        fmt = row["format"]
        pin, size = pins[fmt]
        data = b64decode(row["payload_b64"], validate=True)
        signature = b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"
        if fmt in pair or row["sha256"] != pin or len(data) != size or not data.startswith(signature) or sha256(data).hexdigest() != pin:
            raise ValueError("Unverified approved RPT file")
        pair[fmt] = data
    return pair


def _personalize(pair, subject, fmt, fields):
    school, teacher, _, logo = fields
    if not (school or teacher or logo):
        return pair[fmt]
    import fitz
    from web.rpt_approved_cover_20261201 import _fill
    with fitz.open(stream=pair["pdf"], filetype="pdf") as doc:
        page = doc[0]
        if len(doc) != PAGES[subject] or abs(page.rect.width - 841.89) > 2 or abs(page.rect.height - 595.28) > 2:
            raise ValueError("Unexpected RPT cover geometry")
        if logo:
            mid = page.rect.width / 2
            page.draw_rect(fitz.Rect(mid-32, 73, mid+32, 145), color=None, fill=(1, 1, 1), overlay=True)
            page.insert_image(fitz.Rect(mid-32, 75, mid+32, 143), stream=logo, keep_proportion=True)
        _fill(page, (65, 149, page.rect.width-65, 181), school, 20, "center")
        _fill(page, (348, 406, 607, 433), teacher, 12, "left")
        if fmt == "pdf":
            return doc.tobytes(garbage=4, deflate=True)
        png = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).tobytes("png")
    from docx import Document
    from docx.oxml.ns import qn
    doc = Document(BytesIO(pair["docx"]))
    cover = doc.paragraphs[0]._p.xpath(".//a:blip")
    if len(cover) != 1:
        raise ValueError("Unexpected RPT Word cover")
    image = doc.part.related_parts[cover[0].get(qn("r:embed"))]
    if image.content_type != "image/png":
        raise ValueError("Unexpected RPT Word cover format")
    image._blob = png
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def document(config, subject, fmt, fields, *, opener=None):
    """Unavailable, draft or damaged candidates fall through to the old RPT."""
    if not isinstance(config, dict) or config.get("account_backend") != "supabase":
        return None
    if subject not in PINS or fmt not in PINS[subject]:
        return None
    if opener is None and subject in ("bahasa_melayu","matematik","alam_dan_manusia"):
        try:
            from web.rpt_kp2027_core_allocation import candidate
            pair = candidate(config, subject)
            if pair is not None:
                return _personalize(pair, subject, fmt, fields)
        except Exception:
            pass  # Older approved pair remains the fallback.
    try:
        return _personalize(_candidate_pair(config, subject, opener), subject, fmt, fields)
    except Exception:
        return None


def sjkc_document(config, subject, fmt, baseline_sha, identity=None, *, opener=None):
    """No candidate changes a different approved SJKC curriculum body."""
    if subject not in SJKC_ORIGINAL_WORD or baseline_sha != SJKC_ORIGINAL_WORD[subject]:
        return None
    try:
        from web.kp2027_year1_rpt_personalize import _identity_fields
        fields = _identity_fields(identity or {}) if subject == "bm_sjkc" else ("", "", "", None)
        return document(config, subject, fmt, fields, opener=opener)
    except Exception:
        return None
