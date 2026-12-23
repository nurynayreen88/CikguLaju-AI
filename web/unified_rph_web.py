"""Unified source-backed Web RPH preview after Year > Subject > Unit > Lesson/PdP.

Staging only. It never imports app.py, writes to databases, changes Telegram,
or treats a verified RPT row or a generic template as an approved RPH.

The catalog is built from explicit English SOW lesson identity, Moral crosswalk,
and PJPK 339-PdP manifest. Missing or contradictory source files fail closed.
For other subjects, keep existing database navigation; no invented preview.
"""
import csv
from datetime import date, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from uuid import UUID
import re
import unicodedata
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from flask import Blueprint, g, jsonify, request, send_file

from web import native_telegram_ppki_client as ppki
from web import kssr_bcsk_t2_reviewed as bcsk
from web import bm_y2_ordinary_release_20261206 as bm_release
from web import bm_y3_ordinary_review_pilot_20261207 as bm_y3_pilot
from web import bm_pkjr_catalogue_20261207 as bm_pkjr
from web import bm_y4_ordinary_release_20261207 as bm_y4
from web import bm_y5_ordinary_release_20261207 as bm_y5
from web import bm_y6_ordinary_release_20261207 as bm_y6
from web import psv_ordinary_release_20261207 as psv_reviewed
from web import science_y23_ordinary_web as science_y23
from web import english_y5_reviewed_web_20261207 as english_y5_web
from web import english_native_relayout_20261207 as english_native_relayout
from web import native_telegram_sjkc_math_client as sjkc
from web import native_telegram_sjkt_math_client as sjkt
from web.english_rpt_2027_http import _account, _has_paid_access
from web.english_y5_standalone_runtime import CHOICE_LESSONS, adapt_rows as year5_rows
from web.rph_teacher_reflection import clean_reflection
from web.pi_696_private_bundle import (UNIT as PI_PREMIUM_UNIT, PrivatePIRPHUnavailable,
                                        valid_pdp as valid_pi_pdp, request_private_document)

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "audits/english_primary_2_6_official_sow_index_20261103.json"
SUBJECT_LABELS = {
    "ENGLISH": "Bahasa Inggeris",
    "BM": "Bahasa Melayu",
    "MATH": "Matematik",
    "MATH_DPK3": "Matematik SK (DPK Edisi 3)",
    "MATH_DLP": "Mathematics (DLP)",
    "SCIENCE_DLP": "Science (DLP)",
    sjkc.SUBJECT: sjkc.LABEL,
    sjkt.SUBJECT: sjkt.LABEL,
    "SCIENCE": "Sains",
    "PI": "Pendidikan Islam",
    "PJPK": "PJPK",
    "MORAL": "Pendidikan Moral",
    "PSV": "Pendidikan Seni Visual",
    "SEJARAH": "Sejarah",
    "RBT": "Reka Bentuk dan Teknologi",
    "ARAB": "Bahasa Arab",
    "MUZIK": "Pendidikan Muzik",
    bcsk.SUBJECT: bcsk.LABEL,
    ppki.SUBJECT: "Pengurusan Kehidupan (PPKI)",
    ppki.ENGLISH_SUBJECT: ppki.ENGLISH_LABEL,
    ppki.MALAY_SUBJECT: ppki.MALAY_LABEL,
    ppki.MATH_SUBJECT: ppki.MATH_LABEL,
    ppki.MORAL_SUBJECT: ppki.MORAL_LABEL,
    **ppki.LOCAL_SUBJECT_LABELS,
}
SOURCE_SUBJECTS = frozenset(("ENGLISH", "MORAL", "PJPK", "PSV"))
MAX_TOKEN = 40
PPKI_DERIAKU_VIDEO = {
    "type": "video", "title": "Lagu Deriaku · Buku Teks hlm. 64",
    "url": "https://www.youtube.com/watch?v=QKYC5Eaz0d0", "action": "Mainkan Rakaman",
}
PPKI_SOURCE_VIDEOS = {
    (4, ppki.MANIPULATIVE_UNIT1, "043"): PPKI_DERIAKU_VIDEO,
    (4, ppki.MANIPULATIVE_UNIT1, "044"): PPKI_DERIAKU_VIDEO,
    (4, ppki.MANIPULATIVE_UNIT1, "045"): PPKI_DERIAKU_VIDEO,
    (4, ppki.MANIPULATIVE_UNIT2, "066"): {
        "type": "video", "title": "Iringan Hokey Cokey untuk Mari Bersenam · Buku Teks hlm. 85",
        "url": "https://www.youtube.com/watch?v=w8nwZiAxkuE", "action": "Mainkan Rakaman",
    },
}

def _drive_mp3(title, file_id):
    return {
        "type": "audio", "title": title, "action": "Muat Turun Audio",
        "url": f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t",
    }


ARAB_YEAR3_DAYS_AUDIO = _drive_mp3(
    "Sebutan tujuh nama hari · Zinou2go, CC BY-SA 3.0", "1MNsCyjEiy7tK1eu0O4H4xJioEQf0b2Qq"
)
ARAB_YEAR3_CLASS_AUDIO = _drive_mp3(
    "Sebutan lima perkataan peralatan kelas", "1EpHVsUWS5Kdlo4RptFQucqPIk4DkcOU5"
)
ARAB_YEAR3_CLOTHING_AUDIO = _drive_mp3(
    "Sebutan enam perkataan pakaian", "1eQBGbbeQS0y7V3VJW85D57txrtgqzRo6"
)
ARAB_YEAR3_COLOURS_AUDIO = _drive_mp3(
    "Sebutan enam nama warna", "1bCvWaPMJru3IpOI6oFe9HQinfjRgMVLH"
)
ARAB_YEAR3_TIME_VIDEO = {
    "type": "video", "title": "Waktu itu emas · Nyanyian Muallim Hazar · Buku Teks hlm. 87",
    "url": "https://www.youtube.com/watch?v=GLi9tLRQMw0", "action": "Mainkan Rakaman",
}
ARAB_YEAR3_MEDIA = {
    ("u01", "010"): (ARAB_YEAR3_CLASS_AUDIO, {
        "type": "video", "title": "Peralatan di dalam kelas · Nyanyian Muallim Hazar · Buku Teks hlm. 13–14",
        "url": "https://www.youtube.com/watch?v=3cfsR_2ADTU", "action": "Mainkan Rakaman",
    }),
    ("u02", "022"): (ARAB_YEAR3_CLOTHING_AUDIO,),
    ("u02", "023"): (ARAB_YEAR3_CLOTHING_AUDIO,),
    ("u02", "028"): ({
        "type": "video", "title": "Pakaian saya · Nyanyian NF Farhin · Buku Teks hlm. 55",
        "url": "https://www.youtube.com/watch?v=v5e3wECmYDo", "action": "Mainkan Rakaman",
    },),
    ("u03", "036"): (ARAB_YEAR3_COLOURS_AUDIO,),
    ("u03", "037"): (ARAB_YEAR3_COLOURS_AUDIO,),
    ("u03", "043"): (ARAB_YEAR3_COLOURS_AUDIO, {
        "type": "video", "title": "Warna di sekeliling kita · Nyanyian Nonie Maryana · Buku Teks hlm. 83",
        "url": "https://www.youtube.com/watch?v=QKsDg28oO14", "action": "Mainkan Rakaman",
    }),
    ("u04", "052"): (ARAB_YEAR3_DAYS_AUDIO, ARAB_YEAR3_TIME_VIDEO, {
        "type": "video", "title": "Lagu hari-hari dalam seminggu · Muallim Hazar",
        "url": "https://www.youtube.com/watch?v=bfU1oW4-VsQ", "action": "Mainkan Rakaman",
    }),
    ("u04", "054"): (ARAB_YEAR3_DAYS_AUDIO, ARAB_YEAR3_TIME_VIDEO),
}


PPKI_DOORBELL_AUDIO = _drive_mp3("Bunyi loceng pintu", "1d-vr96Ik_Jr6PttY2h7pou1wqeGNa92A")
PPKI_AIRPLANE_AUDIO = _drive_mp3("Bunyi kapal terbang melintas", "1Ig0seAVuGqHJhLwRjoZrL8tYEKM40gJK")
PPKI_BIRDS_AUDIO = _drive_mp3("Kicauan burung", "1HlKNJhtrp5ASu5NDaby9GUhMO9PnfWez")
PPKI_SURROUNDING_SOUNDS = (PPKI_AIRPLANE_AUDIO, PPKI_BIRDS_AUDIO, PPKI_DOORBELL_AUDIO)
PPKI_SITUATION_SOUNDS = (
    _drive_mp3("Bunyi ketukan pintu", "1PE_jh74ozM0dFQP7pgog0jKBCBxGSl5s"),
    _drive_mp3("Bunyi hujan", "1ciXKlkIhdD_0PcszWGIgRCDi6t9RqsDc"),
    PPKI_DOORBELL_AUDIO,
    PPKI_AIRPLANE_AUDIO,
)

PPKI_LESSON_MEDIA = {
    **{(2, ppki.UNIT3, f"{lesson:03d}"): ({
        "type": "audio", "title": "Rasa Sayang · Rakaman alternatif Syntax Media (CC0) · Buku Teks hlm. 23",
        "url": "https://drive.usercontent.google.com/download?id=19tKkCMYNtEd49dGOtnnA3338vQXRtY4C&export=download&confirm=t",
        "action": "Muat Turun Audio",
    },) for lesson in range(15, 19)},
    (2, ppki.MANIPULATIVE_UNIT1, "050"): ({
        "type": "audio", "title": "Sayang Kinabalu · Versi Reno di RIA Music Store · Buku Teks hlm. 45",
        "url": "https://www.riamusicstore.com/product/sayang-kinabalu/", "action": "Dengar Audio",
    },),
    (2, ppki.MANIPULATIVE_UNIT2, "055"): ({
        "type": "video", "title": "Labah-labah Kecil · Rakaman alternatif · Buku Teks hlm. 51",
        "url": "https://www.youtube.com/watch?v=afPw9Bry2rA", "action": "Mainkan Rakaman",
    },),
    (2, ppki.MANIPULATIVE_UNIT3, "064"): PPKI_SURROUNDING_SOUNDS,
    (2, ppki.MANIPULATIVE_UNIT3, "065"): (PPKI_DOORBELL_AUDIO,),
    (2, ppki.MANIPULATIVE_UNIT3, "066"): PPKI_SURROUNDING_SOUNDS,
    (3, ppki.UNIT3, "036"): ({
        "type": "audio", "title": "Can Mali Can · Contoh iringan Legato Music · Buku Teks hlm. 32",
        "url": "https://legatomusiconline.com/wp-content/uploads/2021/10/Chan-Mali-Chan-Flexi5-Sample-Sound.mp3",
        "action": "Dengar Audio",
    }, {
        "type": "video", "title": "Can Mali Can · Iringan alternatif Teacher Rey · Buku Teks hlm. 32",
        "url": "https://www.youtube.com/watch?v=HmPxwUhtehs", "action": "Mainkan Rakaman",
    }),
    (3, ppki.MANIPULATIVE_UNIT3, "062"): (
        _drive_mp3("Enam contoh bunyi kuat dan perlahan", "1ssu077B9Tm2ItgGvSYvAZLJXjlakdWjb"),
    ),
    (3, ppki.MANIPULATIVE_UNIT3, "063"): (*PPKI_SITUATION_SOUNDS, PPKI_BIRDS_AUDIO),
    (3, ppki.MANIPULATIVE_UNIT3, "064"): PPKI_SITUATION_SOUNDS,
    (6, ppki.MANIPULATIVE_UNIT3, "066"): (
        _drive_mp3("Tepukan isyarat larian · 80 dan 100 BPM", "1DOe-RuYGUKyaoymT_8BgMCfsYZBN5fj-"),
    ),
}

PPKI_SINGA_DAN_TIKUS = (
    {"type": "video", "title": "Singa dan Tikus · Cerita Dongeng hlm. 62",
     "url": "https://www.youtube.com/watch?v=llPhFm0J_yc", "action": "Mainkan Rakaman"},
    {"type": "audio", "title": "Singa dan Tikus · Audio dan bacaan (akaun percuma)",
     "url": "https://alamak.my/koleksi/fabel/singa-dan-tikus", "action": "Dengar Audio"},
)
PPKI_SI_TANGGANG = {
    "type": "audio", "title": "Si Tanggang · Audio SYOK untuk Cerita Mitos hlm. 64",
    "url": "https://traffic.megaphone.fm/SOODO8947423793.mp3?updated=1679475898",
    "action": "Dengar Audio",
}
PPKI_YEAR5_MEDIA = {
    (ppki.MANIPULATIVE_UNIT1, "046"): (*PPKI_SINGA_DAN_TIKUS, PPKI_SI_TANGGANG),
    (ppki.MANIPULATIVE_UNIT1, "047"): PPKI_SINGA_DAN_TIKUS,
    (ppki.MANIPULATIVE_UNIT1, "048"): (PPKI_SI_TANGGANG,),
    (ppki.MANIPULATIVE_UNIT1, "049"): ({
        "type": "audio", "title": "Sumpahan Mahsuri · Audio SYOK untuk aktiviti Cerita Legenda hlm. 63",
        "url": "https://traffic.megaphone.fm/SOODO5249040061.mp3?updated=1679475898",
        "action": "Dengar Audio",
    },),
    (ppki.MANIPULATIVE_UNIT2, "070"): tuple(
        {"type": "audio", "title": f"Dayung Sampan · {label} · Buku Teks hlm. 89",
         "url": f"https://drive.usercontent.google.com/download?id={file_id}&export=download&confirm=t",
         "action": "Muat Turun Audio"}
        for label, file_id in (
            ("Vokal", "1dy_n9xffN_5JGcfET6Np4ZZh96bvWX_5"),
            ("Instrumental", "12hO_DBeEuGZy8__JRqmHgar0paGUqCOa"),
            ("Instrumental dengan metronom", "16YdrFPMKkmYJjicDFQkQOTVpk_CPUBfp"),
        )
    ),
}

PPKI_YEAR6_AGENCY_VIDEOS = tuple(
    {"type": "video", "title": f"{title} · Buku Teks hlm. {page}",
     "url": f"https://www.youtube.com/watch?v={video}", "action": "Mainkan Rakaman"}
    for title, page, video in (
        ("Video korporat APM", 4, "99W3juDHrH4"),
        ("Video korporat ATM", 4, "6zxka0GIb6s"),
        ("Video korporat RELA", 5, "XlcwOJgC_2Q"),
        ("Sorotan perkhidmatan Imigresen Malaysia", 5, "QVV7qoEW_lQ"),
    )
)
PPKI_YEAR6_AGENCY_LESSONS = frozenset(("001", "002"))
PPKI_YEAR6_POETRY = (
    {"type": "video", "title": "Contoh lafaz pantun · latihan hlm. 62",
     "url": "https://www.youtube.com/watch?v=luTldCdJQLs", "action": "Mainkan Rakaman"},
    {"type": "video", "title": "Sajak Jiwa Merdeka · contoh deklamasi hlm. 63",
     "url": "https://www.youtube.com/watch?v=4vRHZ-dXtW8", "action": "Mainkan Rakaman"},
)
PPKI_YEAR6_POETRY_LESSONS = frozenset(("040", "041", "042"))

def _safe_text(value, limit=300):
    return isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip())

@lru_cache(maxsize=1)
def english_index():
    try:
        index = json.loads(INDEX.read_text(encoding="utf-8"))
        lessons = index["lessons"]
        if index.get("version") != "2026-11-03-source-table-2-6":
            return {}
        if any(sum(k.startswith(f"{year}/") for k in lessons) != 160 for year in range(2, 7)):
            return {}
        return lessons
    except (OSError, TypeError, ValueError, KeyError):
        return {}

@lru_cache(maxsize=1000)
def _english_page_reference(path):
    """Read only source-stated Student's/Pupil's Book pages; never derive them
    from a Lesson number, unit name, or a PDF page offset.
    """
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""
    refs = []
    for match in re.finditer(
        r"\b(?:Student(?:'s|’s)?\s+Book|Pupil(?:'s|’s)?\s+Book|SB|PB)\s+"
        r"pp?\.\s*(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?",
        content, re.I,
    ):
        start, end = int(match[1]), int(match[2] or match[1])
        if not 0 < start <= end <= 1000:
            continue
        label = str(start) + ("–" + str(end) if start != end else "")
        if label not in refs:
            refs.append(label)
    # Multiple references can be valid, but avoid potentially misleading
    # catch-all pages when a draft mentions many different activities.
    return "Student's Book m/s " + ", ".join(refs) if 0 < len(refs) <= 3 else ""


def _english_records(year):
    index = english_index()
    result = []
    for n in range(1, 161):
        rec = index.get(f"{year}/{n}")
        if not isinstance(rec, dict) or rec.get("n") != n:
            continue
        topic = str(rec.get("topic") or "").strip()
        focus = str(rec.get("focus") or "").strip()
        if not topic:
            topic = "Lesson pilihan guru"
        path = ROOT / "rph_standalone" / "english" / f"year{year}" / f"lesson_{n:03d}.md"
        if not path.is_file():
            continue
        record = {"unit": topic, "label": f"Lesson {n:03d} — {focus or topic}",
                  "lesson": n, "token": f"e-{year}-{n:03d}",
                  "path": path, "status": "PRATONTON BELUM MUKTAMAD"}
        textbook_ref = _english_page_reference(path)
        if textbook_ref:
            record["textbook_ref"] = textbook_ref
        result.append(record)
    # Normalize differences in SOW Unit letter case and whitespace only.
    # This keeps every original Lesson ID, text, token and file unchanged.
    canonical = {}
    for item in result:
        source_label = " ".join(item["unit"].split())
        item["unit"] = canonical.setdefault(source_label.casefold(), source_label)
    return result

def _moral_records(year):
    from web.moral_rpt_rph_source import VARIANT, load_plan
    entries = []
    for n in range(1, 97):
        plan = load_plan(year, n)
        if plan is not None:
            entries.append({
                "unit": plan["unit"], "label": plan["label"], "lesson": n,
                "token": f"m96-{year}-{n:03d}", "status": "DRAF UNTUK SEMAKAN GURU",
                "source_variant": VARIANT,
                "fields": [{"label": k, "value": v} for k, v in plan["fields"].items()],
            })
    return entries


def _legacy_moral_records(year):
    from web.pendidikan_moral_80_runtime import load_candidate
    crosswalk = ROOT / "rpt_2027" / "pendidikan_moral" / f"year{year}_crosswalk_DSKP.json"
    try:
        info = json.loads(crosswalk.read_text(encoding="utf-8"))
        if info.get("status") != "DRAF_SEMAK" or len(info["units"]) != 14:
            return []
    except (OSError, ValueError, TypeError, KeyError):
        return []
    entries = []
    for n in range(1, 43):
        candidate = load_candidate(year, n)
        if candidate is None:
            continue
        idx = (n-1)//3
        unit = info["units"][idx]
        if int(unit.get("unit", -1)) != idx + 1:
            continue
        title = str(unit.get("title") or "").strip()
        if not title:
            continue
        path = ROOT / "rph_standalone" / "pendidikan_moral" / f"year{year}" / f"lesson_{n:03d}.md"
        if not path.is_file():
            continue
        entries.append({"unit": f"Unit {idx+1:02d} — {title}",
                        "label": f"PdP {n:03d} — {candidate['title']}",
                        "lesson": n, "token": f"m-{year}-{n:03d}",
                        "path": path, "status": "PRATONTON BELUM MUKTAMAD"})
    return entries

# PJ only: the existing 2027 339-PdP source stores one *lesson title* per
# manifest row, NOT a canonical unit title. Group the unchanged PdP sequence
# against the printed PJ textbook unit contents (Years 2–6). Each tuple is
# (last inclusive PdP, printed unit number, printed unit title). Some units
# have no drafted PdP and must not be invented in the menu.
# The original RPH, SK/SP, page reference, and PdP token remain untouched.
PJ_TEXTBOOK_UNIT_SEGMENTS = {
    2: ((2, 1, "Cabaran Ruang"), (17, 2, "Mari Bersenam"),
        (19, 3, "Senamrobik"), (27, 4, "Sarkas"),
        (29, 6, "Santai Ria"), (30, 7, "Semangat Membara"),
        (37, 8, "Larian Cergas")),
    3: ((4, 1, "Gimnas Gemilang"), (6, 2, "Langkah Berirama"),
        (9, 3, "Serang Sampai Menang"), (13, 4, "Semangat Berjuang"),
        (16, 5, "Hebat Balingan, Hebat Pukulan"),
        (21, 6, "Olahragawan Harapan"), (23, 7, "Keyakinan di Air"),
        (28, 8, "Ceria dan Sihat"), (30, 9, "Cergas Teratur"),
        (38, 10, "Jom Senam untuk Sihat")),
    4: ((7, 1, "Gerak Gimnas"), (8, 2, "Gerak Kreatif Bertema"),
        (12, 3, "Johan Kategori Serangan"), (16, 4, "Sedia Bertarung"),
        (18, 5, "Pemukul Hebat Pemadang Cekap"),
        (24, 6, "Mengejar Juara"), (26, 7, "Keselamatan Diutamakan"),
        (28, 8, "Rekreasi Berilmu"), (34, 9, "Kecergasan Diri")),
    5: ((8, 1, "Jadi Yang Terbaik"), (10, 2, "Riang Ria di Dasar Lautan"),
        (14, 3, "Serang Menang"), (17, 4, "Handal Jaring"),
        (21, 5, "Rondas Kampung"), (27, 6, "Olahraga Asas"),
        (31, 8, "Permainan Warisan"), (32, 9, "Cergas Selalu"),
        (33, 10, "Cergas dan Sihat")),
    6: ((7, 1, "Gimnastik Asas"), (9, 2, "Pergerakan Berirama"),
        (12, 3, "Kategori Serangan"), (15, 4, "Kategori Jaring"),
        (19, 5, "Kategori Pukul dan Memadang"),
        (25, 6, "Olahraga Asas"), (28, 8, "Cabaran Rekreasi"),
        (29, 9, "Konsep Kecergasan"), (34, 10, "Kekal Aktif")),
}


def _pj_canonical_unit(year, pdp):
    """Return a published textbook unit, never an individual RPH title."""
    for last_pdp, number, title in PJ_TEXTBOOK_UNIT_SEGMENTS.get(year, ()):
        if pdp <= last_pdp:
            return f"Unit {number}: {title}"
    return None


def _pj_activity_title(title):
    """Move the title after an embedded UNIT prefix into the PdP choice."""
    if re.match(r"(?i)^\s*UNIT\s+\d+\b", title):
        found = re.search(r"(?i)\bTAJUK\s*:?\s*", title)
        if found and title[found.end():].strip():
            return title[found.end():].strip(" |:-")
    return title


# Pendidikan Kesihatan has nine DSKP domains, not one Unit per lesson.
# The RPT manifest contains separate *activity* titles for every PdP. Group
# choices by their actual SK domain, retaining every original lesson/title.
# Label as Bidang rather than inventing textbook Unit names.
PK_DSKP_DOMAINS = {
    1: "Pendidikan Kesihatan Reproduktif dan Sosial (PEERS)",
    2: "Penyalahgunaan Bahan",
    3: "Pengurusan Mental dan Emosi",
    4: "Kekeluargaan",
    5: "Perhubungan",
    6: "Penyakit",
    7: "Keselamatan",
    8: "Pemakanan",
    9: "Pertolongan Cemas",
}


def _pk_domain(candidate):
    sk_codes = candidate.get("sk")
    if not isinstance(sk_codes, list) or not sk_codes:
        return None
    domains = set()
    for code in sk_codes:
        match = re.fullmatch(r"([1-9])\.\d{1,2}", str(code or "").strip())
        if match is None:
            return None
        domains.add(int(match[1]))
    if len(domains) != 1:
        return None
    number = domains.pop()
    return f"Bidang {number}: {PK_DSKP_DOMAINS[number]}"


def _pjpk_records(year, component):
    if component not in ("PJ", "PK"):
        return []
    from web.pjpk_2027_preview_runtime import MAXIMUM, _source
    short = component.lower()
    entries = []
    if component == "PJ" and (
            not PJ_TEXTBOOK_UNIT_SEGMENTS.get(year)
            or PJ_TEXTBOOK_UNIT_SEGMENTS[year][-1][0] != MAXIMUM["pj"][year]):
        return []
    for n in range(1, MAXIMUM[short][year] + 1):
        candidate = _source(year, short, n, root=ROOT)
        if candidate is None:
            continue
        title = candidate["title"]
        path = ROOT / "rph_standalone" / "pjpk" / f"year{year}_{short}" / f"lesson_{n:03d}.md"
        if not path.is_file():
            continue
        unit = (_pj_canonical_unit(year, n) if component == "PJ"
                else _pk_domain(candidate))
        if not unit:
            continue
        activity = _pj_activity_title(title) if component == "PJ" else title
        entries.append({"unit": unit, "label": f"PdP {n:03d} — {activity}",
                        "lesson": n, "token": f"p-{year}-{component}-{n:03d}",
                        "standard_descriptions": candidate["standard_descriptions"],
                        "path": path, "status": "PRATONTON BELUM MUKTAMAD"})
    return entries

@lru_cache(maxsize=1)
def _psv_release_approved():
    """Do not release PSV merely because 210 draft source files exist."""
    try:
        from web.psv_2027_rph_release_bridge import _approved
        return _approved(ROOT) is True
    except Exception:
        return False


def _psv_records(year):
    path = ROOT / "rpt_2027" / "psv" / f"RPT_PSV_Tahun_{year}_2027_DRAF.csv"
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            lines = list(csv.DictReader(handle))
        if len(lines) != 42:
            return []
        rows = []
        for n, rec in enumerate(lines, 1):
            if rec.get("PdP") != f"{n:03d}" or rec.get("Tahun") != str(year) or rec.get("Status") not in ("DRAF_SEMAK", "READY"):
                return []
            title = (rec.get("Tajuk/aktiviti PdP") or rec.get("Tajuk karya cadangan") or "").strip()
            unit = (rec.get("Tajuk unit") or rec.get("Tajuk karya cadangan") or "").strip()
            if not title or not unit:
                return []
            approved = rec.get("Status") == "READY" and _psv_release_approved()
            candidate = ROOT / "rph_standalone" / "psv" / f"year{year}" / f"lesson_{n:03d}.md"
            release_path = candidate if approved and candidate.is_file() and not candidate.is_symlink() else None
            reviewed = psv_reviewed.plan(year, n, ROOT) if psv_reviewed.enabled() else None
            if reviewed and reviewed.get("artwork"):
                title = reviewed["artwork"]
            if reviewed and reviewed["focus"].casefold() != title.casefold():
                # Retain existing Unit/token identity and keep later sessions
                # within the same unit distinguishable by their actual focus.
                title = f"{title} • {reviewed['focus']}"
            rows.append({"unit": unit, "label": f"PdP {n:03d} — {title}",
                         "lesson": n, "token": f"v-{year}-{n:03d}",
                         "path": release_path, "reviewed_psv": bool(reviewed),
                         "textbook_ref": reviewed["book"] if reviewed else "",
                         "status": "READY" if release_path or reviewed else "RPH BELUM TERSEDIA"})
        return rows
    except (OSError, ValueError, csv.Error, KeyError):
        return []

def source_records(year, subject, component=None):
    if type(year) is int and year == 1 and subject == "ENGLISH" and component in (None, ""):
        from web.english_y1_kssr_rph import PLANS, UNIT
        return [
            {"unit": UNIT, "label": plan.title, "lesson": number,
             "token": f"e-1-{number:03d}", "status": "KSSR SEMAKAN 2017",
             "textbook_ref": plan.textbook_ref, "fields": plan.fields()}
            for number, plan in PLANS.items()
        ]
    if type(year) is not int or year not in range(2, 7):
        return []
    if subject == "ENGLISH" and component in (None, ""):
        return _english_records(year)
    if subject == "MORAL" and component in (None, ""):
        return _moral_records(year)
    if subject == "PJPK":
        return _pjpk_records(year, component)
    if subject == "PSV" and component in (None, ""):
        return _psv_records(year)
    return []

def unit_options(year, subject, component=None):
    records = source_records(year, subject, component)
    return [{"value": name, "label": name} for name in
            dict.fromkeys(row["unit"] for row in records)]

def pdp_options(year, subject, unit, component=None):
    if not _safe_text(unit):
        raise ValueError("Invalid unit")
    choices = []
    for row in source_records(year, subject, component):
        if row["unit"] != unit:
            continue
        entry = {"value": row["token"], "label": row["label"],
                 "download_enabled": False, "standalone_rph_verified": False,
                 "lesson_no": row["lesson"]}
        if row.get("textbook_ref"):
            entry["textbook_ref"] = row["textbook_ref"]
        choices.append(entry)
    return choices

def _read_source(row, year, subject):
    path = row.get("path")
    if path is None or not path.is_file() or path.is_symlink():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    if len(text) < 400 or len(text) > 100000:
        return None
    n = row["lesson"]
    if subject == "ENGLISH":
        separator = r"[—–-] (?:Standalone RPH [—–-] )?"
        prefix = rf"English Year {year} {separator}"
        if year == 5:
            prefix = rf"(?:English Year 5 (?:{separator})?|Year 5 English )"
        heading = rf"(?m)^# {prefix}Lesson 0*{n}\b"
        if not re.search(heading, text):
            return None
    elif subject == "MORAL":
        if not text.startswith(f"# RPH Pendidikan Moral Tahun {year} — PdP {n:03d}"):
            return None
        if "DRAF" not in text[:200]:
            return None
    elif subject == "PJPK":
        component = row["token"].split("-")[2]
        suffix = "Jasmani" if component == "PJ" else "Kesihatan"
        if not text.startswith(f"# RPH Pendidikan {suffix} Tahun {year} — PdP {n:03d}"):
            return None
        if "DRAF" not in text[:300]:
            return None
    elif subject == "PSV":
        if not text.startswith(f"# RPH Pendidikan Seni Visual Tahun {year} — PdP {n:03d}"):
            return None
        if not re.search(r"(?m)^\*\*Status:\*\*\s*READY\s*$", text):
            return None
    return text

def _fields_from_markdown(raw):
    lines = raw.splitlines()
    result = []
    current_heading = "Maklumat RPH"
    block = []
    def flush():
        if block:
            value = "\n".join(block).strip()
            if value:
                result.append({"label": current_heading, "value": value})
            block.clear()
    ignore_technical_section = False
    for line in lines[1:]:
        if line.startswith("## "):
            flush()
            current_heading = line[3:].strip()
            ignore_technical_section = bool(re.match(
                r"^(?:Verified mapping and limits|Original book and audio access|"
                r"Original source access|Jejak audit|Bukti audit|Audit notes|"
                r"Source QA|QA checklist)", current_heading, re.I))
        elif not ignore_technical_section:
            # Do not erase valid Topic, SK/SP or duration when an inline
            # technical status appears at the beginning of a shared line.
            # This is used by English Year 5 standalone sources.
            cleanline = re.sub(
                r"\*\*(?:STATUS|QA(?: status)?|Resource status|Jejak audit|"
                r"Bukti visual buku teks|Non-textbook source rule):?\*\*"
                r"(?:(?!\*\*[^*]{1,90}:\*\*).)*",
                "", line, flags=re.I)
            if cleanline.strip():
                block.append(cleanline.rstrip())
    flush()
    return result

def verified_preview(year, subject, unit, token, component=None):
    """Every selection is bound to a known source catalog row, never an RPT ID guess."""
    if subject not in SUBJECT_LABELS or not _safe_text(unit) or not _safe_text(token, MAX_TOKEN):
        return None
    records = (_legacy_moral_records(year) if subject == "MORAL"
               and component in (None, "") and type(year) is int and 2 <= year <= 6
               and token.startswith("m-") else source_records(year, subject, component))
    matching = [row for row in records if row["token"] == token and row["unit"] == unit]
    if len(matching) != 1:
        return None
    row = matching[0]
    variant = row.get("source_variant")
    if subject == "PSV" and row.get("reviewed_psv"):
        plan = psv_reviewed.plan(year, row["lesson"], ROOT)
        if plan is None:
            return None
        fields = psv_reviewed.fields(plan)
    elif variant or (subject == "ENGLISH" and year == 1):
        fields = row["fields"]
    elif row["path"] is None:
        return None
    elif subject == "ENGLISH" and year == 5 and row["lesson"] in CHOICE_LESSONS:
        from web.english_y5_teacher_choice_runtime import adapt_rows as choice_rows

        state = {"subject": subject, "year": year, "lesson_no": row["lesson"]}
        fields = [{"label": label, "value": value} for label, value in choice_rows(state, {}).items()]
        if not fields:
            return None
    elif subject == "ENGLISH" and year == 6:
        # Same strict official SOW + overlay source already used by Web's
        # existing Year 6 RPH reader, not a generic RPT template.
        from web.english_y6_rph_2027_http import source_rows, FIELDS
        source = source_rows(row["lesson"])
        if source is None:
            return None
        fields = [{"label": label, "value": str(source.get(key) or "—")}
                  for key, label in FIELDS]
    else:
        raw = _read_source(row, year, subject)
        if raw is None:
            return None
        if subject == "PJPK":
            descriptions = row["standard_descriptions"]
            raw = re.sub(
                r"(?m)^\*\*(SK|SP):\*\*[^\n]*",
                lambda match: f"**{match[1]}:** {descriptions[match[1].lower()]}",
                raw,
            )
        if subject == "ENGLISH" and year == 5 and row["lesson"] not in CHOICE_LESSONS:
            state = {"subject": subject, "year": year, "lesson_no": row["lesson"]}
            fields = [{"label": label, "value": value}
                      for label, value in year5_rows(state, {}).items()]
        else:
            fields = _fields_from_markdown(raw)
        if not fields:
            return None
    result = {"year": year, "subject": subject, "unit": unit,
            "lesson": row["lesson"], "selection": token,
            "title": row["label"], "status": row["status"],
            "fields": fields, "source": "existing-standalone-rph",
            "notice": "Pratonton RPH daripada sumber CikguLaju; pastikan maklumat kelas, aktiviti dan rujukan sesuai sebelum cetak."}
    if row.get("reviewed_psv") and subject == "PSV":
        result["source"] = psv_reviewed.SOURCE
    if variant:
        result["source_variant"] = variant
    return result

def _selection(args=None):
    if args is None:
        args = request.args
    required = {"year", "subject", "unit", "lesson"}
    extras = {"teacher_class", "teacher_date", "teacher_time",
              "teacher_start", "teacher_end", "teacher_students"}
    keys = set(args)
    if not required.issubset(keys) or not keys.issubset(required | extras | {"component", "rph_context", "rph_variant"}):
        raise ValueError("Unexpected selection keys")
    if any(len(args.getlist(key)) != 1 for key in keys):
        raise ValueError("Ambiguous selection")
    raw_year = args["year"]
    if len(raw_year) != 1 or raw_year not in "123456":
        raise ValueError("Invalid year")
    year = int(raw_year)
    subject, unit, lesson = (args[key] for key in ("subject", "unit", "lesson"))
    component = args.get("component")
    if subject not in SUBJECT_LABELS or not _safe_text(unit) or not _safe_text(lesson, MAX_TOKEN):
        raise ValueError("Invalid subject or lesson")
    if subject == "PJPK" and component not in ("PJ", "PK"):
        raise ValueError("Missing PJPK component")
    if subject != "PJPK" and component is not None:
        raise ValueError("Unexpected component")
    if args.get("rph_context", "hari-ini") != "hari-ini":
        raise ValueError("Unexpected RPH context")
    if args.get("rph_variant") not in (None, "V2_DARAT"):
        raise ValueError("Invalid RPH variant")
    if args.get("rph_variant") == "V2_DARAT":
        from web.akuatik_v2_web_client import kssr_id
        if not kssr_id(year, subject, component, lesson):
            raise ValueError("V2 not available for this PdP")
    return year, subject, unit, lesson, component


def _teacher_context():
    """Strict printable teacher fields; no change to auth, Lesson or payment."""
    cls = request.args.get("teacher_class", "")
    dt = request.args.get("teacher_date", "")
    old_time = request.args.get("teacher_time", "")
    start = request.args.get("teacher_start", "")
    end = request.args.get("teacher_end", "")
    students = request.args.get("teacher_students", "")
    if any(not isinstance(x, str) for x in (cls, dt, old_time, start, end, students)):
        raise ValueError("Invalid printable fields")
    if request.args.get("subject") == sjkt.SUBJECT:
        allowed_class = all(c.isalnum() or c in "_ .-/()" or unicodedata.category(c).startswith("M")
                            for c in cls)
    else:
        allowed_class = bool(re.fullmatch(r"[\w .\-/()]+", cls, re.UNICODE))
    if cls and (len(cls) > 40 or not allowed_class or not cls.strip()):
        raise ValueError("Invalid class")
    if dt:
        if len(dt) != 10 or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}", dt):
            raise ValueError("Invalid date")
        parsed = date.fromisoformat(dt)
        if not 2025 <= parsed.year <= 2031:
            raise ValueError("Date outside supported range")

    def valid_clock(value):
        return bool(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value))

    # Existing clients still use teacher_time; new clients must supply both
    # start/end. Do not silently accept a single endpoint or inverted times.
    if old_time and (start or end):
        raise ValueError("Ambiguous time fields")
    if start or end:
        if not (valid_clock(start) and valid_clock(end) and start < end):
            raise ValueError("Start/end time must be a valid increasing range")
        tm = start + " - " + end
    else:
        tm = old_time
        if tm:
            parts = re.split(r"\s*-\s*", tm)
            if len(parts) not in (1, 2) or not all(valid_clock(piece) for piece in parts):
                raise ValueError("Invalid time")
            if len(parts) == 2:
                if parts[0] >= parts[1]:
                    raise ValueError("Invalid time range")
                tm = parts[0] + " - " + parts[1]
    if students:
        if not re.fullmatch(r"[1-9][0-9]{0,2}", students) or not 1 <= int(students) <= 200:
            raise ValueError("Invalid number of pupils")
    return {"class": cls.strip(), "date": dt, "time": tm, "students": students}


def _fill_roster_count(teacher, account):
    # Backup member identity is verified independently; do not query the legacy
    # pupil roster through it. Teachers may provide the count themselves.
    if account.get("native_verified_member") is True:
        return
    if teacher["students"] or not teacher["class"]:
        return
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from web.pbd_store import StorageError, roster_count, scope
    from web_v1_telegram_auth_routes import _config

    conf = _config()
    uid = account.get("telegram_user_id")
    if not conf or conf.get("account_backend") != "supabase" or type(uid) is not int or uid <= 0:
        return
    school_year = (date.fromisoformat(teacher["date"]).year if teacher["date"]
                   else datetime.now(ZoneInfo("Asia/Kuala_Lumpur")).year)
    try:
        count = roster_count(conf, uid, scope(teacher["class"], school_year))
    except StorageError:
        return
    if 1 <= count <= 200:
        teacher["students"] = str(count)


def _docx(data):
    """Word and browser print use the same Telegram three-table RPH layout."""
    from web.rph_table_layout import build_rph_table_docx
    return build_rph_table_docx(data, SUBJECT_LABELS)


def create_blueprint():
    bp = Blueprint("unified_rph_preview", __name__)

    @bp.after_request
    def no_cache(resp):
        resp.headers["Cache-Control"] = "no-store, private"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Vary"] = "Cookie"
        return resp

    def generation_access_error(account, paid):
        if paid:
            return None
        credits = account.get("free_remaining") if isinstance(account, dict) else None
        if type(credits) is not int or not 0 <= credits <= 10:
            return jsonify({
                "error": "Baki janaan percuma belum dapat disahkan. Cuba Refresh.",
                "code": "RPH_TRIAL_BALANCE_UNAVAILABLE",
            }), 503
        if credits == 0:
            return jsonify({
                "error": "10 janaan RPH percuma telah habis. Aktifkan Rakan Pembangun untuk akses tanpa had.",
                "code": "FREE_TRIAL_EXHAUSTED", "remaining": 0,
            }), 403
        return None

    def materials_access_error():
        account, error = _account()
        if error is not None:
            return error
        return generation_access_error(account, _has_paid_access(account))

    def selected_rph(*, require_generation_access=True, for_download=False):
        """Authenticate every request; check quota only for actual paid/trial
        preview and document generation, not read-only source availability.
        No RPH content or file bytes leave the availability endpoint.
        """
        account, error = _account()
        if error is not None:
            return None, error
        # Free RPH uses the *same* ten-credit Supabase balance as Telegram.
        # A paid account is unlimited; a trial account needs a verified,
        # strictly typed positive balance. Do not provision credits here.
        paid = _has_paid_access(account)
        if require_generation_access:
            error = generation_access_error(account, paid)
            if error is not None:
                return None, error
        # Never add account/payment details to a returned preview JSON or
        # the server-to-server native Telegram document payload.
        g.cikgulaju_rph_account = account
        g.cikgulaju_rph_paid = paid
        try:
            year, subject, unit, token, component = _selection()
            teacher = _teacher_context()
        except (ValueError, TypeError):
            return None, (jsonify({"error": "Pilihan Tahun/Subjek/Unit/PdP tidak sah"}), 400)
        if for_download and request.method == "POST":
            body = request.get_json(silent=True) if (
                request.is_json and 0 < (request.content_length or 0) <= 8192
            ) else None
            try:
                if not isinstance(body, dict) or set(body) != {"reflection"}:
                    raise ValueError("Invalid reflection request")
                reflection = clean_reflection(body["reflection"])
            except ValueError:
                return None, (jsonify({
                    "error": "Semak refleksi. Hadnya 500 aksara dan 6 baris.",
                    "code": "INVALID_RPH_REFLECTION",
                }), 400)
            if reflection:
                teacher["reflection"] = reflection
        if for_download:
            _fill_roster_count(teacher, account)
        if (subject == "ENGLISH" and 2 <= year <= 6 and teacher["date"].startswith("2027-")
                and request.args.get("rph_context") == "hari-ini"):
            from web.native_telegram_integrated_english_client import (
                NativeRPHUnavailable, integrated_enabled, request_integrated,
            )
            if integrated_enabled():
                times = teacher["time"].split(" - ")
                if len(times) == 2:
                    start, end = (datetime.strptime(clock, "%H:%M") for clock in times)
                    if end - start == timedelta(hours=1):
                        from web.rph_hari_ini_web import integrated_pair
                        row = next((row for row in _english_records(year)
                                    if row["unit"] == unit and row["token"] == token), None)
                        expected = integrated_pair(year, row["lesson"]) if row else None
                        if expected:
                            candidate = {
                                "source": "telegram-integrated-english-2027",
                                "year": year, "subject": subject, "unit": unit,
                                "lesson": row["lesson"], "teacher": teacher,
                            }
                            try:
                                pair = request_integrated(candidate, "metadata")
                                if pair != expected:
                                    raise NativeRPHUnavailable("English pair disagrees with the RPT")
                            except NativeRPHUnavailable:
                                return None, (jsonify({
                                    "error": "Semakan RPH English bersepadu belum tersedia. Cuba semula.",
                                    "code": "TELEGRAM_ENGLISH_INTEGRATED_UNAVAILABLE",
                                }), 503)
                            return {**candidate, "lessons": pair, "status": "SEMAKAN GURU"}, None
        # BM's REAL Telegram flow uses verified_pdp_sequence, NOT rpt_entries.
        # Never reinterpret an opaque BM PdP token as an RPT row ID.
        if subject == "BM":
            if token.startswith(bm_pkjr.PREFIX):
                try:
                    n = bm_pkjr.resolve(year, unit, token)
                except ValueError:
                    return None, (jsonify({"error": "Pilihan PKJR tidak tersedia untuk tahun dan unit ini.", "code": "BM_PKJR_NOT_AVAILABLE"}), 503)
                return {"source": bm_pkjr.SOURCE, "year": year, "subject": subject,
                        "unit": unit, "lesson": n, "teacher": teacher}, None
            if token.startswith(bm_y6.PREFIX):
                from web.authoritative_curriculum_source import SharedSourceUnavailable
                try:
                    n = bm_y6.resolve(year, unit, token)
                except (SharedSourceUnavailable, ValueError):
                    return None, (jsonify({"error": "Pilihan BM Tahun 6 belum tersedia.", "code": "BM_Y6_RELEASE_NOT_AVAILABLE"}), 503)
                return {"source": bm_y6.SOURCE, "year": year, "subject": subject,
                        "unit": unit, "lesson": n, "teacher": teacher}, None
            if token.startswith(bm_y5.PREFIX):
                from web.authoritative_curriculum_source import SharedSourceUnavailable
                try:
                    n = bm_y5.resolve(year, unit, token)
                except (SharedSourceUnavailable, ValueError):
                    return None, (jsonify({"error": "Pilihan BM Tahun 5 belum tersedia.", "code": "BM_Y5_RELEASE_NOT_AVAILABLE"}), 503)
                return {"source": bm_y5.SOURCE, "year": year, "subject": subject,
                        "unit": unit, "lesson": n, "teacher": teacher}, None
            if token.startswith(bm_y4.PREFIX):
                from web.authoritative_curriculum_source import SharedSourceUnavailable
                try:
                    n = bm_y4.resolve(year, unit, token)
                except (SharedSourceUnavailable, ValueError):
                    return None, (jsonify({"error": "Pilihan BM Tahun 4 belum tersedia.", "code": "BM_Y4_RELEASE_NOT_AVAILABLE"}), 503)
                return {"source": bm_y4.SOURCE, "year": year, "subject": subject,
                        "unit": unit, "lesson": n, "teacher": teacher}, None
            if token.startswith(bm_y3_pilot.PREFIX):
                from web.authoritative_curriculum_source import SharedSourceUnavailable
                try:
                    n = bm_y3_pilot.resolve(year, unit, token)
                except (SharedSourceUnavailable, ValueError):
                    return None, (jsonify({"error": "PdP BM Tahun 3 ini belum tersedia.", "code": "BM_Y3_PILOT_NOT_AVAILABLE"}), 503)
                return {"source": bm_y3_pilot.SOURCE, "year": year, "subject": subject,
                        "unit": unit, "lesson": n, "teacher": teacher}, None
            if token.startswith(bm_release.PREFIX):
                from web.authoritative_curriculum_source import SharedSourceUnavailable
                try:
                    n = bm_release.resolve(year, unit, token)
                except (SharedSourceUnavailable, ValueError):
                    return None, (jsonify({"error": "PdP BM Tahun 2 ini belum tersedia.",
                                           "code": "BM_Y2_RELEASE_NOT_AVAILABLE"}), 503)
                return {"source": bm_release.SOURCE, "year": year, "subject": subject,
                        "unit": unit, "lesson": n, "teacher": teacher}, None
            from web.native_telegram_bm_rph_client import (
                verified_native_bm_available, NativeRPHUnavailable,
            )
            try:
                verified_native_bm_available(year, unit, token)
            except (NativeRPHUnavailable, ValueError):
                return None, (jsonify({
                    "error": "PdP Bahasa Melayu belum dapat disahkan menggunakan sumber Telegram sebenar.",
                    "code": "TELEGRAM_NATIVE_BM_RPH_NOT_READY",
                }), 503)
            return {
                "source": "telegram-native-bm-pdp",
                "year": year, "subject": subject, "unit": unit,
                "lesson": token, "teacher": teacher,
            }, None
        # The private 696 RPH collection is preserved for audited reference,
        # but cannot replace the original Telegram/verified-RPT Jawi RPH.
        # Old browser tabs must reselect a real PI Bidang without spending
        # any trial credit on archived content.
        if subject == "PI" and unit == PI_PREMIUM_UNIT:
            return None, (jsonify({
                "error": "Sila pilih semula Bidang Pendidikan Islam untuk RPH asal.",
                "code": "PI_ARCHIVE_OPTION_RETIRED",
            }), 400)
        # Pendidikan Islam still resolves its own exact native master RPT row.
        if subject == "PI":
            from web.native_verified_rpt_rph_client import (
                verified_rpt_available, NativeRPHUnavailable,
            )
            try:
                verified_rpt_available(year, subject, unit, token)
            except (NativeRPHUnavailable, ValueError):
                return None, (jsonify({
                    "error": "RPH Pendidikan Islam bagi PdP ini belum tersedia.",
                    "code": "TELEGRAM_RPT_RPH_NOT_READY",
                }), 503)
            return {
                "source": "telegram-verified-rpt-master",
                "year": year, "subject": subject, "unit": unit,
                "lesson": int(token), "teacher": teacher,
            }, None
        if subject in ("MATH", "SCIENCE", "MATH_DLP", "SCIENCE_DLP", "MATH_DPK3"):
            from web.native_telegram_sequence_rph_client import (
                verified_native_sequence_available, NativeRPHUnavailable,
            )
            try:
                if subject == "SCIENCE" and year in (2, 3):
                    ordinary = science_y23.resolve(year, subject, unit, token)
                    if ordinary is not None:
                        return {
                            "source": science_y23.SOURCE, "year": year, "subject": subject,
                            "unit": unit, "lesson": token, "teacher": teacher,
                        }, None
                if token.startswith(science_y23.PREFIX):
                    raise ValueError("Staged ordinary Science PdP not available")
                verified_native_sequence_available(year, subject, unit, token)
            except (NativeRPHUnavailable, ValueError):
                return None, (jsonify({
                    "error": "PdP Sains/Matematik belum dapat disahkan dengan enjin RPH Telegram.",
                    "code": "TELEGRAM_NATIVE_PDP_RPH_NOT_READY",
                }), 503)
            return {
                "source": "telegram-native-pdp-sequence",
                "year": year, "subject": subject, "unit": unit,
                "lesson": token, "teacher": teacher,
            }, None
        school = {sjkc.SUBJECT: sjkc, sjkt.SUBJECT: sjkt}.get(subject)
        if school is not None:
            try:
                pdp = school.verify(year, unit, token)
            except ValueError:
                return None, (jsonify({"error": f"Pilihan {school.LABEL} tidak sah"}), 400)
            except school.NativeRPHUnavailable:
                school_type = "SJKC" if school is sjkc else "SJKT"
                return None, (jsonify({
                    "error": f"PdP {school.LABEL} belum dapat disahkan melalui Telegram.",
                    "code": f"TELEGRAM_{school_type}_MATH_RPH_NOT_READY",
                }), 503)
            return {
                "source": school.SOURCE, "year": year, "subject": subject, "unit": unit,
                "lesson": pdp, "teacher": teacher,
            }, None
        if subject == bcsk.SUBJECT:
            from web.native_telegram_rph_client import NativeRPHUnavailable
            if year not in bcsk.YEARS or component not in (None, ""):
                return None, (jsonify({"error": "Bahasa Cina SK tersedia untuk Tahun 2 sahaja."}), 400)
            if not bcsk.ready(year):
                return None, (jsonify({"error": "Bahasa Cina SK Tahun 2 belum diterbitkan."}), 503)
            try:
                bcsk.selection(unit, token)
            except NativeRPHUnavailable:
                return None, (jsonify({"error": "Pilihan Unit/PdP Bahasa Cina SK tidak sah."}), 400)
            return {"source": bcsk.SOURCE, "subject": subject, "year": year, "unit": unit,
                    "lesson": token, "teacher": teacher, "status": "READY",
                    "formats": ["word", "pdf"]}, None
        if subject == "RBT":
            if year not in (4,5,6) or component not in (None,""):
                return None,(jsonify({"error":"RBT untuk Tahun 4–6 sahaja"}),400)
            from web import kssr_rbt_t4_reviewed as rbt4
            if rbt4.ready(year):
                try:
                    rbt4.selection(unit, token, year)
                except rbt4.NativeRPHUnavailable:
                    return None, (jsonify({"error": "Pilihan RBT tidak sah"}), 400)
                return {"source": rbt4.SOURCE, "year": year, "subject": subject,
                        "unit": unit, "lesson": token, "teacher": teacher, "status": "READY"}, None
            from web.native_telegram_rbt_2027_client import (
                rbt_available,NativeRPHUnavailable,
            )
            try:
                rbt_available(year,unit,token)
            except (NativeRPHUnavailable,ValueError):
                return None,(jsonify({
                    "error":"Sumber RBT Unit/PdP ini belum aktif dalam Telegram.",
                    "code":"TELEGRAM_RBT_SOURCE_UNAVAILABLE",
                }),503)
            return {
                "source":"telegram-native-rbt-2027",
                "year":year,"subject":subject,"unit":unit,
                "lesson":token,"teacher":teacher,
                "status":"DRAF UNTUK SEMAKAN GURU",
            },None
        if subject == "SEJARAH":
            if year not in (4,5,6) or component not in (None, ""):
                return None, (jsonify({"error":"Sejarah tersedia untuk Tahun 4–6 sahaja"}),400)
            from web.native_telegram_sejarah_2027_client import (
                sejarah_available, NativeRPHUnavailable,
            )
            try:
                sejarah_available(year, unit, token)
            except (NativeRPHUnavailable, ValueError):
                return None, (jsonify({
                    "error": "Sumber RPH Sejarah untuk Unit/PdP ini belum aktif pada Telegram.",
                    "code": "TELEGRAM_SEJARAH_SOURCE_UNAVAILABLE",
                }), 503)
            return {
                "source": "telegram-native-sejarah-2027",
                "year": year, "subject": subject,
                "unit": unit, "lesson": token, "teacher": teacher,
                "status": "DRAF CADANGAN",
            }, None
        if subject in ppki.SUBJECTS:
            try:
                row = ppki.validate_selection(year, subject, unit, token)
            except (ppki.NativeRPHUnavailable, ValueError):
                return None, (jsonify({"error": "RPH PPKI bagi PdP ini belum tersedia."}), 503)
            return {
                "source": ppki.SOURCE, "year": year, "subject": subject, "unit": unit,
                "lesson": token, "teacher": teacher, "status": "READY", "formats": row["formats"],
            }, None
        if subject in ("ARAB", "MUZIK"):
            if year not in range(2, 7) or component not in (None, ""):
                return None, (jsonify({"error":"Subjek ini hanya tersedia untuk Tahun 2–6"}),400)
            if subject == "ARAB":
                from web import kssr_arab_reviewed as arabic
                from web.native_telegram_rph_client import NativeRPHUnavailable
                if arabic.ready(year, account, paid):
                    try:
                        arabic.selection(year, unit, token)
                    except NativeRPHUnavailable:
                        return None, (jsonify({"error": "Pilihan Bahasa Arab tidak sah"}), 400)
                    return {"source": arabic.SOURCE, "year": year, "subject": subject,
                            "unit": unit, "lesson": token, "teacher": teacher, "status": "READY",
                            "formats": ["word", "pdf"]}, None
            # Reviewed SK Music extends to Years 2–6; each year stays on legacy until its own approval.
            if subject == "MUZIK":
                from web import kssr_muzik_reviewed as music
                if music.ready(year):
                    try:
                        music.selection(unit, token, year)
                    except music.NativeRPHUnavailable:
                        return None, (jsonify({"error": "Pilihan Pendidikan Muzik tidak sah"}), 400)
                    return {"source": music.SOURCE, "year": year, "subject": subject,
                            "unit": unit, "lesson": token, "teacher": teacher, "status": "READY",
                            "formats": ["word", "pdf"]}, None
            from web.native_telegram_other_draft_client import (
                draft_available, NativeRPHUnavailable,
            )
            try:
                formats, status = draft_available(year, subject, unit, token)
            except (NativeRPHUnavailable, ValueError):
                return None, (jsonify({
                    "error":"RPH bagi PdP ini belum tersedia.",
                    "code":"TELEGRAM_OTHER_DRAFT_SOURCE_UNAVAILABLE",
                }),503)
            return {
                "source":"telegram-provisional-subjects-2027",
                "year":year,"subject":subject,"unit":unit,
                "lesson":token,"teacher":teacher,
                "status":"READY" if status == "READY" else "DRAF UNTUK SEMAKAN GURU",
                "formats":list(formats),
            },None
        result = verified_preview(year, subject, unit, token, component)
        if result is None:
            return None, (jsonify({"error": "RPH tepat untuk Lesson/PdP ini belum tersedia di Web. Tiada RPH generik atau daripada tajuk lain digunakan.",
                                   "code": "RPH_SOURCE_NOT_VERIFIED"}), 503)
        if result.get("source") == psv_reviewed.SOURCE:
            result["teacher"] = teacher
            result["telegram_layout"] = {"header": [
                item for item in result["fields"] if item["label"] in
                {"Standard Kandungan", "Standard Pembelajaran", "Pentaksiran"}
            ]}
            return result, None
        if year == 5 and subject == "ENGLISH" and result["lesson"] not in CHOICE_LESSONS:
            try:
                reviewed = english_y5_web.descriptor(result["lesson"], unit, teacher)
            except (ValueError, TypeError, KeyError):
                return None, (jsonify({"error": "Format sumber English Year 5 perlu disemak.",
                                       "code": "ENGLISH_Y5_REVIEWED_LAYOUT_UNAVAILABLE"}), 503)
            if reviewed is not None:
                reviewed["selection"] = token
                reviewed["textbook_ref"] = result.get("textbook_ref")
                return reviewed, None
        from web.rph_shared_source_identity import source_fingerprint
        # Verify exact source/mapping bytes again at request time; the native
        # Telegram endpoint checks this same fingerprint against its own tree.
        variant = result.get("source_variant")
        digest = (source_fingerprint(year, subject, result["lesson"], component, variant=variant)
                  if variant else source_fingerprint(year, subject, result["lesson"], component))
        if digest is None:
            return None, (jsonify({"error": "RPH tidak dapat disahkan dengan sumber Telegram.",
                                   "code": "RPH_SOURCE_NOT_VERIFIED"}), 503)
        result["source_digest"] = digest
        if request.args.get("rph_variant") == "V2_DARAT":
            from web.akuatik_v2_web_client import kssr_id
            result["aquatics_v2_id"] = kssr_id(year, subject, component, token)
        if subject == "ENGLISH" and year == 5:
            from web.english_y5_fixed_draft_preview_runtime import preview_rows
            from web.english_y5_standalone_runtime import approved_for_telegram, verified_draft_for_web
            if not approved_for_telegram(result["lesson"]):
                if result["lesson"] not in CHOICE_LESSONS:
                    state = {"subject": subject, "year": year, "lesson_no": result["lesson"]}
                    draft = preview_rows(state, {}) if verified_draft_for_web(result["lesson"]) else {}
                    if not draft:
                        return None, (jsonify({
                            "error": "RPH English Year 5 ini belum diluluskan untuk penjana Telegram. Tiada RPH berbeza digunakan di Web.",
                            "code": "TELEGRAM_RPH_PARITY_NOT_READY"
                        }), 503)
                    result["fields"] = [{"label": label, "value": value} for label, value in draft.items()]
                result["status"] = "DRAF UNTUK SEMAKAN GURU"
        result["teacher"] = teacher
        try:
            from web.telegram_rph_parity import build_layout
            result["telegram_layout"] = build_layout(result, SUBJECT_LABELS)
            # Reuse the verified teacher-choice content and its DRAF state.
            # Only the individual Web Word/PDF design changes.
            if (subject == "ENGLISH" and year == 5 and english_y5_web.enabled()
                    and result["lesson"] in CHOICE_LESSONS):
                result["source"] = english_y5_web.SOURCE
                result["formats"] = ["word", "pdf"]
                main = result["telegram_layout"]["phases"][1]
                main["activity"] = main["activity"].removeprefix("AKTIVITI UTAMA:\n")
        except (ValueError, TypeError, KeyError):
            return None, (jsonify({
                "error": "Format RPH bagi Lesson/PdP ini belum lengkap. Sila pilih Lesson/PdP lain.",
                "code": "RPH_TELEGRAM_LAYOUT_INCOMPLETE"}), 503)
        return result, None

    @bp.get("/api/web/rph/availability")
    def availability():
        """Confirm a selected, paid RPH has a complete source-backed layout.

        This is a lightweight readiness check, not a preview: never send
        teaching content, server-side source paths, or download tokens.
        The real Word/PDF routes repeat all checks when the user downloads.
        """
        selected, err = selected_rph(require_generation_access=False)
        if err is not None:
            return err
        # This endpoint only confirms SOURCE readiness to the authenticated
        # account. It does not release material, alter quota or bypass payment.
        account = g.cikgulaju_rph_account
        credits = account.get("free_remaining")
        paid = bool(g.cikgulaju_rph_paid)
        valid_credits = type(credits) is int and 0 <= credits <= 10
        allowed = paid or (valid_credits and credits > 0)
        access = ("paid" if paid else
                  "trial" if valid_credits and credits > 0 else
                  "exhausted" if valid_credits and credits == 0 else
                  "unavailable")
        result={"available": True, "generator": (
                    "pi-premium-private" if selected.get("source") == "pi-696-private-bundle"
                    else "bm-y2-ordinary-reviewed" if selected.get("source") == bm_release.SOURCE
                    else "bm-y3-ordinary-reviewed" if selected.get("source") == bm_y3_pilot.SOURCE
                    else bm_pkjr.SOURCE if selected.get("source") == bm_pkjr.SOURCE
                    else bm_y4.SOURCE if selected.get("source") == bm_y4.SOURCE
                    else bm_y6.SOURCE if selected.get("source") == bm_y6.SOURCE
                    else bm_y5.SOURCE if selected.get("source") == bm_y5.SOURCE
                    else psv_reviewed.SOURCE if selected.get("source") == psv_reviewed.SOURCE
                    else english_y5_web.SOURCE if selected.get("source") == english_y5_web.SOURCE
                    else science_y23.SOURCE if selected.get("source") == science_y23.SOURCE
                    else "kssr-arab-sk-reviewed-word-master" if selected.get("source") == "kssr-arab-sk-reviewed-word-master"
                    else bcsk.SOURCE if selected.get("source") == bcsk.SOURCE
                    else "telegram-native"),
                "download_allowed": allowed, "access_status": access}
        # Preserve the existing JSON contract for English/BM/PI/other users.
        # Publish DRAF and format restrictions only for the new subjects.
        if selected.get("source") in ("telegram-native-rbt-2027", "kssr-rbt-t4-reviewed-files"):
            result.update({"status":selected["status"],"formats":["word","pdf"]})
        if selected.get("source") == english_y5_web.SOURCE:
            result.update({"status": selected["status"], "formats": ["word", "pdf"]})
        if selected.get("source") in ("telegram-provisional-subjects-2027", ppki.SOURCE, "kssr-muzik-t2-t3-reviewed-files", "kssr-arab-sk-reviewed-word-master"):
            result.update({"status": selected["status"],
                           "formats": selected["formats"]})
        if selected.get("source") == "telegram-integrated-english-2027":
            result.update({"status": selected["status"], "lessons": selected["lessons"]})
        if (selected.get("source") == "existing-standalone-rph"
                and selected.get("status") == "DRAF UNTUK SEMAKAN GURU"):
            result.update({"status": selected["status"], "formats": ["word", "pdf"]})
        return jsonify(result)

    @bp.get("/api/rpt/2027/bcsk/2/<fmt>")
    def bcsk_rpt_file(fmt):
        account, error = _account()
        if error is not None:
            return error
        if fmt not in bcsk.FORMATS:
            return jsonify({"error": "Format RPT tidak sah."}), 404
        if fmt == "word" and not _has_paid_access(account):
            return jsonify({"error": "Akses berbayar diperlukan untuk RPT Word."}), 403
        if not bcsk.ready(2):
            return jsonify({"error": "RPT Bahasa Cina SK belum diterbitkan."}), 404
        ext = bcsk.FORMATS[fmt]
        typ = ("application/pdf" if fmt == "pdf" else
               "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        try:
            body = bcsk.rpt_document(fmt)
        except Exception:
            return jsonify({"error": "Fail RPT Bahasa Cina SK tidak dapat disahkan."}), 503
        response = send_file(body, mimetype=typ, download_name=f"RPT_Cadangan_Bahasa_Cina_SK_Tahun_2_2027.{ext}",
                             as_attachment=True, conditional=False)
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @bp.get("/api/web/rph/pbd-context")
    def pbd_context():
        """Reuse only the assessment fields from an accessible RPH preview."""
        selected, err = selected_rph(require_generation_access=False)
        if err is not None:
            return err
        if not g.cikgulaju_rph_paid:
            return jsonify({})
        if selected.get("source") == "telegram-integrated-english-2027":
            from web.native_telegram_integrated_english_client import NativeRPHUnavailable, request_integrated
            try:
                return jsonify(request_integrated(selected, "pbd"))
            except NativeRPHUnavailable:
                return jsonify({"error": "Kriteria PBD RPH English belum tersedia."}), 503
        header = {item["label"]: item["value"]
                  for item in selected.get("telegram_layout", {}).get("header", [])}
        def field(*labels, limit):
            return " / ".join(header[label] for label in labels
                              if header.get(label) not in (None, "", "—"))[:limit]
        return jsonify({
            "sk": field("Main Content Standard", "Complementary Content Standard",
                        "Standard Kandungan", limit=200),
            "sp": field("Main Learning Standard", "Complementary Learning Standard",
                        "Standard Pembelajaran", limit=200),
            "criteria1": field("Assessment", "Pentaksiran", limit=450),
        })

    @bp.get("/api/web/rph/preview")
    def preview():
        selected, err = selected_rph()
        if err is not None:
            return err
        # Full RPH source JSON is a complete teaching artifact. A free
        # user must not bypass the one-use trial charge by reading preview.
        if not g.cikgulaju_rph_paid:
            return jsonify({
                "error": "Pratonton penuh bukan sebahagian percubaan. Gunakan Jana RPH Word atau PDF.",
                "code": "TRIAL_PREVIEW_UNAVAILABLE"}), 403
        return jsonify(selected)

    def _native_document(selected, fmt):
        """Render via Telegram first; charge trial atomically only afterwards.

        A failed renderer/invalid file never spends a credit. An authenticated
        paid user never spends credits. No browser may choose a quota reference.
        """
        from web import moral_m96_reviewed_reflection as moral_m96
        from web.native_telegram_rph_client import request_native_rph, NativeRPHUnavailable
        arabic_word_pdf = (fmt == "pdf" and selected.get("subject") == "ARAB"
                           and selected.get("source") == "telegram-provisional-subjects-2027")
        if arabic_word_pdf:
            from web.native_telegram_other_draft_client import arabic_pdf_enabled
            arabic_word_pdf = arabic_pdf_enabled(selected["year"])
        effective_fmt = "word" if arabic_word_pdf else fmt
        relaid_moral = False
        relaid_english = False
        reviewed_ppki = False
        try:
            school = {sjkc.SOURCE: sjkc, sjkt.SOURCE: sjkt}.get(selected.get("source"))
            if selected.get("aquatics_v2_id"):
                from web.akuatik_v2_web_client import request_document
                document = request_document(selected["year"], selected["aquatics_v2_id"], fmt, selected["teacher"])
            elif school is not None:
                document = school.request_document(selected, fmt)
            elif selected.get("source") in {bm_release.SOURCE,bm_y3_pilot.SOURCE,bm_pkjr.SOURCE,bm_y4.SOURCE,bm_y5.SOURCE,bm_y6.SOURCE}:
                try:
                    renderer = {bm_release.SOURCE: bm_release, bm_y3_pilot.SOURCE: bm_y3_pilot, bm_y4.SOURCE: bm_y4, bm_y5.SOURCE: bm_y5, bm_y6.SOURCE: bm_y6}.get(selected["source"])
                    if selected["source"] == bm_pkjr.SOURCE:
                        document = bm_pkjr.document(selected["year"], selected["lesson"], fmt, selected["teacher"])
                    else:
                        document = renderer.document(selected["lesson"], fmt, selected["teacher"])
                except Exception as exc:
                    raise NativeRPHUnavailable("Reviewed BM document unavailable") from exc
            elif selected.get("source") == science_y23.SOURCE:
                try:
                    ordinary = science_y23.records()[selected["lesson"]]
                    document = science_y23.document(ordinary, fmt, selected["teacher"])
                except Exception as exc:
                    raise NativeRPHUnavailable("Reviewed ordinary Science document unavailable") from exc
            elif selected.get("source") == psv_reviewed.SOURCE:
                try:
                    document = psv_reviewed.document(selected["year"], selected["lesson"], fmt,
                                                     selected["teacher"], root=ROOT)
                except Exception as exc:
                    raise NativeRPHUnavailable("Reviewed PSV document unavailable") from exc
            elif selected.get("source") == english_y5_web.SOURCE:
                try:
                    document = english_y5_web.document(selected, fmt)
                except Exception as exc:
                    raise NativeRPHUnavailable("Reviewed English Year 5 document unavailable") from exc
            elif selected.get("source") == "telegram-native-bm-pdp":
                from web.native_telegram_bm_rph_client import request_native_bm_rph
                document = request_native_bm_rph(selected, fmt)
            elif selected.get("source") == "pi-696-private-bundle":
                from web_v1_telegram_auth_routes import _config
                document = request_private_document(
                    selected["year"], selected["lesson"], fmt, selected["teacher"], _config())
            elif selected.get("source") == "telegram-verified-rpt-master":
                from web.native_verified_rpt_rph_client import request_verified_rpt_rph
                document = request_verified_rpt_rph(selected, fmt)
            elif selected.get("source") == "kssr-rbt-t4-reviewed-files":
                from web.kssr_rbt_t4_reviewed import document as rbt_document
                document = rbt_document(selected, effective_fmt)
            elif selected.get("source") == "telegram-native-rbt-2027":
                from web.native_telegram_rbt_2027_client import request_rbt_rph
                document=request_rbt_rph(selected,fmt)
            elif selected.get("source") == "telegram-native-sejarah-2027":
                from web.native_telegram_sejarah_2027_client import request_sejarah_rph
                document = request_sejarah_rph(selected, fmt)
            elif selected.get("source") == ppki.SOURCE:
                from web import ppki_reviewed_release
                if ppki_reviewed_release.enabled(selected):
                    try:
                        document = ppki_reviewed_release.document(selected, fmt)
                        reviewed_ppki = True
                    except Exception as exc:
                        raise NativeRPHUnavailable("Reviewed PPKI document unavailable") from exc
                else:
                    document = ppki.request_rph(selected, fmt)
            elif selected.get("source") == "kssr-arab-sk-reviewed-word-master":
                from web.kssr_arab_reviewed import document as arabic_document
                document = arabic_document(selected, effective_fmt)
            elif selected.get("source") == bcsk.SOURCE:
                document = bcsk.document(selected, effective_fmt)
            elif selected.get("source") == "kssr-muzik-t2-t3-reviewed-files":
                from web.kssr_muzik_reviewed import document as music_document
                document = music_document(selected, effective_fmt)
            elif selected.get("source") == "telegram-provisional-subjects-2027":
                from web.native_telegram_other_draft_client import request_draft_rph
                if fmt not in selected.get("formats", ()):
                    return None, (jsonify({
                        "error":"Format yang dipilih belum tersedia untuk PdP ini.",
                        "code":"DRAFT_RPH_FORMAT_NOT_VERIFIED",
                    }),503), None
                document = request_draft_rph(selected, effective_fmt)
            elif selected.get("source") == "telegram-native-pdp-sequence":
                from web.native_telegram_sequence_rph_client import request_native_sequence_rph, _selection as native_selection
                from web import universal_math_rph
                year, subject, lesson = selected["year"], selected["subject"], selected["lesson"]
                route, _ = native_selection(year, subject, selected["unit"], lesson)
                if universal_math_rph.enabled(year) and universal_math_rph.eligible(year, subject, lesson, route):
                    # selected_rph authenticated the teacher and verified the exact native PdP.
                    # Keep all existing quality checks and atomic quota handling below.
                    def allowed(key):
                        return (g.get("cikgulaju_rph_account") is not None
                                and generation_access_error(g.cikgulaju_rph_account,
                                                            g.cikgulaju_rph_paid) is None
                                and key in (f"kssr/sk/{year}/matematik/{lesson}/rph/word",
                                            f"kssr/sk/{year}/matematik/{lesson}/rph/pdf"))
                    try:
                        document = universal_math_rph.render(year, lesson, fmt, selected["teacher"],
                                                             authorize=allowed)
                    except Exception as exc:
                        raise NativeRPHUnavailable("Universal Mathematics master unavailable") from exc
                else:
                    document = request_native_sequence_rph(selected, fmt)
            elif selected.get("source") == "telegram-integrated-english-2027":
                from web.native_telegram_integrated_english_client import request_integrated
                document = request_integrated(selected, fmt)
            elif moral_m96.applicable(selected):
                native_word = request_native_rph(selected, "word")
                try:
                    document = moral_m96.reformat(native_word, selected)
                except ValueError:
                    document = native_word if fmt == "word" else request_native_rph(selected, fmt)
                else:
                    if fmt == "pdf":
                        try:
                            from web.rpt_word_master_remote import convert
                            document = BytesIO(convert(document.getvalue(), 1, timeout=90))
                        except Exception as exc:
                            raise NativeRPHUnavailable("Moral Word-to-PDF conversion unavailable") from exc
                    relaid_moral = True
            elif english_native_relayout.applicable(selected):
                native_word = request_native_rph(selected, "word")
                try:
                    document = english_native_relayout.reformat(native_word.getvalue(), selected)
                except (ValueError, KeyError, TypeError):
                    # No syllabus/credit change and no guessing if the native
                    # provider has changed shape. Preserve existing documents.
                    document = native_word if fmt == "word" else request_native_rph(selected, fmt)
                else:
                    if fmt == "pdf":
                        try:
                            from web.rpt_word_master_remote import convert
                            document = BytesIO(convert(document.getvalue(), 1, timeout=90))
                        except Exception as exc:
                            raise NativeRPHUnavailable("English Word-to-PDF conversion unavailable") from exc
                    relaid_english = True
            else:
                document = request_native_rph(selected, fmt)
        except (NativeRPHUnavailable, PrivatePIRPHUnavailable, ValueError):
            return None, (jsonify({
                "error": "Fail RPH bagi PdP ini belum boleh dimuat turun. Pilihan guru dikekalkan.",
                "code": "TELEGRAM_RPH_GENERATOR_UNAVAILABLE"
            }), 503), None
        # Matematik only: check clear defects in the REAL Telegram Word/PDF
        # before either paid delivery or a free-trial credit debit. Never
        # invent an objective, alter a source SK/SP, or change other subjects.
        if (selected.get("source") == "telegram-native-pdp-sequence"
                and selected.get("subject") == "MATH"):
            from web.math_rph_delivery_quality_20261110 import (
                MathQualityReadError, inspect_math_rph_document,
            )
            try:
                quality = inspect_math_rph_document(
                    selected, fmt, document.getvalue())
            except MathQualityReadError:
                return None, (jsonify({
                    "error": "Kualiti fail RPH Matematik tidak dapat disemak. Kredit percubaan tidak digunakan.",
                    "code": "MATH_RPH_QUALITY_CHECK_UNAVAILABLE",
                }), 503), None
            if quality["issues"]:
                return None, (jsonify({
                    "error": "RPH Matematik ini memerlukan pembetulan sebelum boleh dimuat turun. Kredit percubaan tidak digunakan.",
                    "code": "MATH_RPH_QUALITY_REVIEW_REQUIRED",
                }), 503), None
        # Existing activity titles may be bolded without changing any RPH
        # content, Word tables, SK/SP, teacher information or trial quota.
        # Unknown layouts always keep Telegram's original DOCX unchanged.
        if effective_fmt == "word" and not reviewed_ppki and not relaid_english and not relaid_moral and not selected.get("aquatics_v2_id") and selected.get("source") not in {bm_release.SOURCE,bm_y3_pilot.SOURCE,bm_pkjr.SOURCE,bm_y4.SOURCE,bm_y5.SOURCE,bm_y6.SOURCE,psv_reviewed.SOURCE,english_y5_web.SOURCE,science_y23.SOURCE,bcsk.SOURCE,"kssr-rbt-t4-reviewed-files","kssr-muzik-t2-t3-reviewed-files","kssr-arab-sk-reviewed-word-master"}:
            from web.rph_activity_heading_delivery import style_word_activity_titles
            document = style_word_activity_titles(document)
            # Visual-only KP2027-style palette/borders on verified KSSR native
            # Word. Source content, original RTL and unrelated PDF stay intact.
            # Skip the separately approved private PI archive entirely.
            if selected.get("source") != "pi-696-private-bundle":
                from web.rph_kp2027_word_polish import polish_kssr_word
                document = polish_kssr_word(document, selected.get("subject", ""))
        # Shared KSSR/PPKI/DLP/other-subject reflection policy; only edits a
        # verifiably matching document cell and never the private PI v2 source.
        # Run BEFORE charging any trial quota.
        from web.rph_reflection_universal import personalize_verified_document
        if not reviewed_ppki and not relaid_english and not relaid_moral and not selected.get("aquatics_v2_id") and selected.get("source") not in {bm_release.SOURCE,bm_y3_pilot.SOURCE,bm_pkjr.SOURCE,bm_y4.SOURCE,bm_y5.SOURCE,bm_y6.SOURCE,psv_reviewed.SOURCE,english_y5_web.SOURCE,science_y23.SOURCE,bcsk.SOURCE,"kssr-rbt-t4-reviewed-files","kssr-muzik-t2-t3-reviewed-files","kssr-arab-sk-reviewed-word-master"}:
            document = personalize_verified_document(document, effective_fmt, selected)
        if arabic_word_pdf:
            try:
                from web.arabic_kssr_word_pdf import convert_verified_word
                document = convert_verified_word(document)
            except Exception:
                return None, (jsonify({
                    "error": "PDF Bahasa Arab belum dapat disahkan. Kredit percubaan tidak digunakan.",
                    "code": "ARABIC_PDF_CONVERSION_UNAVAILABLE",
                }), 503), None
        if g.cikgulaju_rph_paid:
            return document, None, None
        from web.rph_delivery_quota import authorize_rendered_document
        from web_v1_telegram_auth_routes import _config
        config = _config()
        if not config or config.get("account_backend") != "supabase":
            return None, (jsonify({
                "error": "Sambungan baki janaan percuma belum tersedia.",
                "code": "RPH_TRIAL_SOURCE_UNAVAILABLE"}), 503), None
        account = g.cikgulaju_rph_account
        try:
            charged = authorize_rendered_document(
                account, account["telegram_user_id"], document.getvalue(),
                config["supabase_url"], config["supabase_key"])
        except Exception:
            # A transport timeout can be an uncertain RPC result, so do not
            # claim the balance was unchanged or automatically retry a debit.
            return None, (jsonify({
                "error": "Pengesahan baki janaan tidak berjaya. Refresh status akaun sebelum cuba lagi.",
                "code": "RPH_TRIAL_CHARGE_UNCONFIRMED"}), 503), None
        if not charged["allowed"]:
            return None, (jsonify({
                "error": "Baki janaan RPH percuma telah habis. Aktifkan Rakan Pembangun untuk akses tanpa had.",
                "code": "FREE_TRIAL_EXHAUSTED",
                "remaining": charged["remaining"]}), 403), None
        return document, None, charged["remaining"]

    @bp.route("/api/web/rph/word", methods=["GET", "POST"])
    def word():
        selected, err = selected_rph(for_download=True)
        if err is not None:
            return err
        document, error, trial_remaining = _native_document(selected, "word")
        if error is not None:
            return error
        lesson_tag = ("-".join(f"{n:03d}" for n in selected["lessons"]) if selected.get("lessons")
                      else f"{selected['lesson']:03d}" if type(selected["lesson"]) is int
                      else re.sub(r"[^A-Za-z0-9_-]", "_", selected["lesson"])[:80])
        if selected.get("source") == bm_pkjr.SOURCE:
            lesson_tag = f"PKJR_{int(selected['lesson']):02}"
        filename = f"CIKGULAJU_RPH_{selected['subject']}_TAHUN_{selected['year']}_{lesson_tag}{'_AKUATIK_V2' if selected.get('aquatics_v2_id') else ''}.docx"
        response = send_file(document,
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            as_attachment=True,download_name=filename,conditional=False)
        response.headers["X-RPH-Generator"] = (
            "pi-premium-private" if selected.get("source") == "pi-696-private-bundle"
            else "bm-y2-ordinary-reviewed" if selected.get("source") == bm_release.SOURCE
                    else "bm-y3-ordinary-reviewed" if selected.get("source") == bm_y3_pilot.SOURCE
                    else bm_pkjr.SOURCE if selected.get("source") == bm_pkjr.SOURCE
                    else bm_y4.SOURCE if selected.get("source") == bm_y4.SOURCE
                    else bm_y6.SOURCE if selected.get("source") == bm_y6.SOURCE
                    else bm_y5.SOURCE if selected.get("source") == bm_y5.SOURCE
                    else psv_reviewed.SOURCE if selected.get("source") == psv_reviewed.SOURCE
                    else english_y5_web.SOURCE if selected.get("source") == english_y5_web.SOURCE
                    else science_y23.SOURCE if selected.get("source") == science_y23.SOURCE
                    else "kssr-arab-sk-reviewed-word-master" if selected.get("source") == "kssr-arab-sk-reviewed-word-master"
                    else bcsk.SOURCE if selected.get("source") == bcsk.SOURCE
                    else "telegram-native")
        response.headers["X-RPH-Access-Mode"] = (
            "paid" if g.cikgulaju_rph_paid else "trial")
        if trial_remaining is not None:
            response.headers["X-RPH-Trial-Remaining"] = str(trial_remaining)
        return attach_bundle_receipt(response, document, "word")

    def attach_bundle_receipt(response, document, fmt):
        if request.args.get("rph_context") == "hari-ini":
            from web.rph_timetable_word_bundle import (
                WORD_RECEIPT_HEADER, pdf_receipt_signer, word_receipt_claim, word_receipt_signer,
            )
            from web_v1_telegram_auth_routes import _config
            config = _config()
            if config and config.get("CIKGULAJU_WEB_SESSION_SECRET"):
                header, factory = (("X-RPH-PDF-Receipt", pdf_receipt_signer) if fmt == "pdf"
                                   else (WORD_RECEIPT_HEADER, word_receipt_signer))
                signer = factory(config["CIKGULAJU_WEB_SESSION_SECRET"])
                uid = g.cikgulaju_rph_account["telegram_user_id"]
                response.headers[header] = signer.dumps(word_receipt_claim(uid, document.getvalue()))
        return response

    @bp.route("/api/web/rph/timetable/word-bundle", methods=["GET", "POST"], defaults={"fmt": "word"})
    @bp.route("/api/web/rph/timetable/pdf-bundle", methods=["GET", "POST"], defaults={"fmt": "pdf"})
    def timetable_bundle(fmt):
        from itsdangerous import BadSignature
        from web.rph_timetable_word_bundle import (
            MAX_BUNDLE_BYTES, MAX_SLOTS, WORD_MIME, compose_pdf_bundle, compose_word_bundle,
            pdf_receipt_signer, word_receipt_claim, word_receipt_signer,
        )
        from web.rph_weekly_quota import WeeklyQuotaUnavailable, weekly_usage
        from web_v1_telegram_auth_routes import _config

        account, error = _account()
        if error is not None:
            return error
        uid = account["telegram_user_id"]
        partner = account.get("rakan_pembangun") is True
        subscription = not partner and _has_paid_access(account)
        mode = "partner" if partner else "subscription" if subscription else "trial"
        config = _config()
        error_quota = {"error": "Baki RPH mingguan belum dapat disahkan. Cuba semula.",
                       "code": "RPH_WEEKLY_QUOTA_UNAVAILABLE"}
        if request.method == "GET":
            try:
                if fmt == "pdf":
                    from pypdf import PdfReader as composer
                else:
                    from docxcompose.composer import Composer as composer
                status = weekly_usage(config, uid) if subscription else {"available": callable(composer)}
            except ImportError:
                return jsonify({"error": "Format gabungan belum tersedia."}), 503
            except WeeklyQuotaUnavailable:
                return jsonify(error_quota), 503
            return jsonify({"access_mode": mode, **status})
        if request.headers.get("Origin") != "https://" + request.host:
            return jsonify({"error": "Asal permintaan tidak sah."}), 400
        export_id = None
        if subscription:
            raw = request.headers.get("X-RPH-Weekly-Export", "")
            try:
                export_id = UUID(raw)
                if raw != str(export_id) or export_id.version != 4:
                    raise ValueError("Invalid export UUID")
            except ValueError:
                return jsonify({"error": "Muat semula halaman untuk menyediakan RPH mingguan."}), 400
        if (request.mimetype != "multipart/form-data"
                or not 0 < (request.content_length or 0) <= MAX_BUNDLE_BYTES):
            return jsonify({"error": "Saiz dokumen terlalu besar. Gabungkan lebih sedikit slot."}), 413
        request.max_content_length = MAX_BUNDLE_BYTES
        request.max_form_parts = MAX_SLOTS * 2
        submitted = request.files.getlist("document")
        receipts = request.form.getlist("receipt")
        if (set(request.files) != {"document"} or set(request.form) != {"receipt"}
                or not 1 <= len(submitted) == len(receipts) <= MAX_SLOTS):
            return jsonify({"error": "Senarai fail RPH tidak sah."}), 400
        if not config or not config.get("CIKGULAJU_WEB_SESSION_SECRET"):
            return jsonify({"error": "Pengesahan fail RPH belum tersedia."}), 503
        signature, factory, compose, mime, extension = (
            (b"%PDF-", pdf_receipt_signer, compose_pdf_bundle, "application/pdf", "pdf") if fmt == "pdf"
            else (b"PK\x03\x04", word_receipt_signer, compose_word_bundle, WORD_MIME, "docx")
        )
        signer = factory(config["CIKGULAJU_WEB_SESSION_SECRET"])
        parts, hashes = [], []
        for upload, receipt in zip(submitted, receipts, strict=True):
            data = upload.read()
            try:
                approved = signer.loads(receipt, max_age=8 * 60 * 60)
            except BadSignature:
                approved = None
            claim = word_receipt_claim(uid, data)
            if not data.startswith(signature) or approved != claim:
                return jsonify({"error": "Fail ini belum dapat disahkan untuk gabungan RPH."}), 400
            parts.append(data)
            hashes.append(claim[1])
        try:
            bundle = compose(parts)
        except (ValueError, TypeError, KeyError, IndexError, OSError, ImportError):
            return jsonify({"error": "Gabungan RPH belum berjaya. Cuba semula."}), 503

        usage = None
        if subscription:
            # Formats share one allowance. A retry can replay only the same ordered parts.
            content_hash = sha256((fmt + ":" + "".join(hashes)).encode("ascii")).hexdigest()
            try:
                usage = weekly_usage(config, uid, export_id=export_id, content_hash=content_hash)
            except WeeklyQuotaUnavailable:
                return jsonify(error_quota), 503
            if not usage["available"]:
                return jsonify({"error": "Had dua muat turun RPH mingguan telah dicapai.",
                                "code": "RPH_WEEKLY_LIMIT", "access_mode": mode, **usage}), 429
        response = send_file(bundle, mimetype=mime, as_attachment=True,
                             download_name="CIKGULAJU_RPH_MINGGU_INI." + extension, conditional=False)
        if usage is not None:
            response.headers["X-RPH-Weekly-Remaining"] = str(usage["remaining"])
            response.headers["X-RPH-Weekly-Start"] = usage["usage_week_start"]
            response.headers["X-RPH-Weekly-End"] = usage["usage_week_end"]
        return response

    @bp.route("/api/web/rph/pdf", methods=["GET", "POST"])
    def pdf():
        selected, err = selected_rph(for_download=True)
        if err is not None:
            return err
        document, error, trial_remaining = _native_document(selected, "pdf")
        if error is not None:
            return error
        lesson_tag = ("-".join(f"{n:03d}" for n in selected["lessons"]) if selected.get("lessons")
                      else f"{selected['lesson']:03d}" if type(selected["lesson"]) is int
                      else re.sub(r"[^A-Za-z0-9_-]", "_", selected["lesson"])[:80])
        if selected.get("source") == bm_pkjr.SOURCE:
            lesson_tag = f"PKJR_{int(selected['lesson']):02}"
        filename = f"CIKGULAJU_RPH_{selected['subject']}_TAHUN_{selected['year']}_{lesson_tag}{'_AKUATIK_V2' if selected.get('aquatics_v2_id') else ''}.pdf"
        response = send_file(document,mimetype="application/pdf",
            as_attachment=True,download_name=filename,conditional=False)
        response.headers["X-RPH-Generator"] = (
            "pi-premium-private" if selected.get("source") == "pi-696-private-bundle"
            else "bm-y2-ordinary-reviewed" if selected.get("source") == bm_release.SOURCE
                    else "bm-y3-ordinary-reviewed" if selected.get("source") == bm_y3_pilot.SOURCE
                    else bm_pkjr.SOURCE if selected.get("source") == bm_pkjr.SOURCE
                    else bm_y4.SOURCE if selected.get("source") == bm_y4.SOURCE
                    else bm_y6.SOURCE if selected.get("source") == bm_y6.SOURCE
                    else bm_y5.SOURCE if selected.get("source") == bm_y5.SOURCE
                    else psv_reviewed.SOURCE if selected.get("source") == psv_reviewed.SOURCE
                    else english_y5_web.SOURCE if selected.get("source") == english_y5_web.SOURCE
                    else science_y23.SOURCE if selected.get("source") == science_y23.SOURCE
                    else "kssr-arab-sk-reviewed-word-master" if selected.get("source") == "kssr-arab-sk-reviewed-word-master"
                    else bcsk.SOURCE if selected.get("source") == bcsk.SOURCE
                    else "telegram-native")
        response.headers["X-RPH-Access-Mode"] = (
            "paid" if g.cikgulaju_rph_paid else "trial")
        if trial_remaining is not None:
            response.headers["X-RPH-Trial-Remaining"] = str(trial_remaining)
        return attach_bundle_receipt(response, document, "pdf")

    # Extra teaching resources require generation access without debiting credits.
    # Selection is still bound to the exact logged-in user's source catalog.
    # The Web never guesses an RPT ID, exposes Telegram credentials or
    # copies files from an unsynchronized Web-side legacy database.
    def _extra_selection(*, allow_paired=False):
        args = request.args.copy()
        if "paired" in args:
            if not allow_paired or args.getlist("paired") != ["1"] or args.get("subject") != "ENGLISH":
                raise ValueError("Invalid paired material request")
            args.pop("paired")
        if set(args) != {"year", "subject", "unit", "lesson"}:
            raise ValueError("Unexpected extra resource selection")
        year, sub, unit, lesson, component = _selection(args)
        if component is not None:
            raise ValueError("Unsupported extra resource component")
        if sub == "ENGLISH" and year in range(1, 7):
            found = [row for row in source_records(year, sub)
                     if row["unit"] == unit and row["token"] == lesson]
            if len(found) != 1:
                raise ValueError("English Lesson identity mismatch")
            return year, sub, unit, lesson, found[0]["lesson"]
        if sub == "MATH" and year in range(1, 7):
            from web.native_telegram_sequence_rph_client import _selection as math_selection
            math_selection(year, sub, unit, lesson)
            return year, sub, unit, lesson, None
        if sub == "BM" and year == 2 and re.fullmatch(r"b[a-f0-9]{24}", lesson):
            return year, sub, unit, lesson, None
        if sub == "MUZIK" and year in range(2, 7):
            return year, sub, unit, lesson, None
        if sub == "ARAB" and year == 3 and (unit, lesson) in ARAB_YEAR3_MEDIA:
            return year, sub, unit, lesson, None
        if sub == ppki.SUBJECT and ((year, unit, lesson) == (3, ppki.UNIT1, "003")
                                    or (year, unit, lesson) in PPKI_LESSON_MEDIA
                                    or (year, unit, lesson) in PPKI_SOURCE_VIDEOS
                                    or (year == 5 and (unit, lesson) in PPKI_YEAR5_MEDIA)
                                    or (year == 6 and unit == ppki.UNIT1 and lesson in PPKI_YEAR6_AGENCY_LESSONS)
                                    or (year == 6 and unit == ppki.MANIPULATIVE_UNIT1 and lesson in PPKI_YEAR6_POETRY_LESSONS)):
            return year, sub, unit, lesson, None
        if sub == ppki.MALAY_SUBJECT:
            from web.ppki_reviewed_release import bm_kesenian_bbm_available
            if bm_kesenian_bbm_available(year, sub, unit, lesson):
                return year, sub, unit, lesson, None
        if _reviewed_bbm_bank(sub, year, lesson):
            ppki.validate_selection(year, sub, unit, lesson)
            return year, sub, unit, lesson, None
        if sub == "SCIENCE":
            from web.native_textbook_references import SCIENCE_PAGES
            if year in SCIENCE_PAGES:
                return year, sub, unit, lesson, None
        raise ValueError("No verified source for optional resources")

    def _rpt_material_pair(year, number):
        from web.native_telegram_integrated_english_client import integrated_enabled
        from web.rph_hari_ini_web import integrated_pair

        return integrated_pair(year, number) if integrated_enabled() else None

    @bp.get("/api/web/rph/extra-materials")
    def extra_materials():
        if request.args.get("subject") == bcsk.SUBJECT:
            account, error = _account()
            if error is not None:
                return error
            try:
                year, _, unit, lesson, comp = _selection()
                if year != 2 or comp is not None:
                    raise ValueError("Invalid year or component")
                bcsk.selection(unit, lesson)
            except (ValueError, TypeError, bcsk.NativeRPHUnavailable):
                return jsonify({"error": "Pilihan bahan Bahasa Cina SK tidak sah."}), 400
            if not bcsk.ready(year):
                return jsonify({"error": "Bahan Bahasa Cina SK belum diterbitkan."}), 404
            entries = []
            if _has_paid_access(account):
                entries.append({"type":"rpt", "title":"RPT Bahasa Cina SK Tahun 2 (Cadangan, Word)",
                                "url":"/api/rpt/2027/bcsk/2/word", "action":"Muat Turun"})
            entries.append({"type":"rpt", "title":"RPT Bahasa Cina SK Tahun 2 (Cadangan, PDF)",
                            "url":"/api/rpt/2027/bcsk/2/pdf", "action":"Muat Turun"})
            return jsonify({"items": entries})
        error = materials_access_error()
        if error is not None:
            return error
        try:
            year, sub, unit, token, number = _extra_selection(allow_paired=True)
        except (ValueError, TypeError):
            return jsonify({"items": [], "status": "BELUM_TERSEDIA"})
        try:
            if sub == "MATH":
                from urllib.parse import urlencode
                from web.math_worksheet_complete_pdf import resolve_math, worksheet_parts
                record = resolve_math(year, unit, token)
                parts = worksheet_parts(record) if record is not None else []
                if not parts:
                    return jsonify({"items": [], "status": "BELUM_TERSEDIA"})
                params = urlencode({"year": year, "subject": sub, "unit": unit, "lesson": token})
                items = []
                for key, part in parts:
                    suffix = (" — " + part["title"]) if key else ""
                    shared = (" — latihan bersama PdP " + "–".join(p.rsplit("-", 1)[-1] for p in record["shared_pdp"])) if record.get("shared_worksheet") else ""
                    for kind, title in (("murid", "Lembaran Latihan Murid" + suffix + shared),
                                        ("skema", "Skema Jawapan Guru" + suffix)):
                        asset_kind = kind + ("-" + key if key else "")
                        items.append({"type": "worksheet", "title": title,
                                      "url": "/api/web/rph/math-worksheet-pdf/" + asset_kind + "?" + params,
                                      "action": "Download PDF"})
                return jsonify({"status": "SUMBER_DISAHKAN", "items": items})
            if sub == "BM":
                from urllib.parse import urlencode
                from web.bm_worksheet_complete_pdf import complete_bm_pdf
                if complete_bm_pdf(year, unit, token) is None:
                    return jsonify({"items": [], "status": "BELUM_TERSEDIA"})
                params = urlencode({"year": year, "subject": sub, "unit": unit, "lesson": token})
                return jsonify({"status": "SUMBER_DISAHKAN", "items": [{
                    "type": "worksheet", "title": "Latihan PdP — 3 aras + panduan guru",
                    "url": "/api/web/rph/worksheet-pdf?" + params, "action": "Download PDF"}]})
            if sub == ppki.MALAY_SUBJECT and year == 3:
                from urllib.parse import urlencode
                from web.ppki_reviewed_release import bm_bbm_title
                title = bm_bbm_title(year, sub, unit, token)
                if not title:
                    return jsonify({"items": [], "status": "BELUM_TERSEDIA"})
                params = urlencode({"year": year, "subject": sub, "unit": unit, "lesson": token})
                return jsonify({"status": "SUMBER_DISAHKAN", "items": [
                    {"type": "ppki-bbm", "title": "BBM " + title + " (" + label + ")",
                     "url": "/api/web/rph/ppki-bbm/" + fmt + "?" + params, "action": "Muat Turun " + label}
                    for fmt, label in (("word", "Word"), ("pdf", "PDF"))
                ]})
            bank = _reviewed_bbm_bank(sub, year, token)
            if bank:
                from urllib.parse import urlencode
                params = urlencode({"year": year, "subject": sub, "unit": unit, "lesson": token})
                return jsonify({"status": "SUMBER_DISAHKAN", "items": [
                    {"type": "ppki-bbm", "title": f"BBM Guru {bank.LABEL} Tahun {year} (" + label + ")",
                     "url": "/api/web/rph/ppki-bbm/" + fmt + "?" + params, "action": "Muat Turun " + label}
                    for fmt, label in (("word", "Word"), ("pdf", "PDF"))
                ]})
            if sub == "ARAB":
                from web.native_telegram_other_draft_client import draft_available

                draft_available(year, sub, unit, token)
                return jsonify({"status": "PAUTAN_RAKAMAN", "items": ARAB_YEAR3_MEDIA[(unit, token)]})
            if sub == ppki.SUBJECT:
                ppki.validate_selection(year, sub, unit, token)
                items = PPKI_LESSON_MEDIA.get((year, unit, token))
                if items:
                    return jsonify({"status": "PAUTAN_RAKAMAN", "items": items})
                if year == 6:
                    items = PPKI_YEAR6_AGENCY_VIDEOS if unit == ppki.UNIT1 else PPKI_YEAR6_POETRY
                    return jsonify({"status": "PAUTAN_RAKAMAN", "items": items})
                if year == 5:
                    items = PPKI_YEAR5_MEDIA[(unit, token)]
                    return jsonify({"status": "PAUTAN_RAKAMAN", "items": items})
                source_video = PPKI_SOURCE_VIDEOS.get((year, unit, token))
                if source_video:
                    return jsonify({"status": "PAUTAN_RAKAMAN", "items": [source_video]})
                return jsonify({"status": "SUMBER_ASAL", "items": [{
                    "type": "video", "title": "Video lagu Boneka Jari · Buku Teks hlm. 17",
                    "url": "https://drive.usercontent.google.com/download?id=1oU6Nvp2LpwkI-zgBCZFgM7mkcwUV2q_u&export=download&confirm=t",
                    "action": "Muat Turun Video",
                }, {
                    "type": "audio", "title": "Audio lagu Boneka Jari · Buku Teks hlm. 17",
                    "url": "https://drive.usercontent.google.com/download?id=1uQtgQqy2mSFBRjENMi_NXmZc3M6T9x7b&export=download&confirm=t",
                    "action": "Muat Turun Audio",
                }]})
            from web.native_telegram_extra_materials_20261106 import (
                english_workbook_metadata, music_source_links,
                english_student_book_metadata, english_audio_tracks,
            )
            if sub == "ENGLISH":
                from urllib.parse import urlencode
                from web.english_book_view_links import english_book_view_link

                params = urlencode({"year": year, "subject": sub,
                                    "unit": unit, "lesson": token})
                pair_note = ""
                book_lessons = (number,)
                if request.args.get("paired") == "1":
                    from web.native_telegram_extra_materials_20261106 import english_paired_materials

                    pair = _rpt_material_pair(year, number)
                    if pair is None:
                        return jsonify({"items": [], "status": "BELUM_TERSEDIA"}), 404
                    book_lessons = pair
                    types = {"student-book": "textbook", "workbook": "workbook"}
                    paired_items = english_paired_materials(year, pair)
                    if paired_items is not None:
                        items = [
                            {"type": types.get(item["id"], "audio"), "title": item["title"],
                             "url": f"/api/web/rph/english-paired-material/{item['id']}?{params}",
                             "action": "Download"}
                            for item in paired_items
                        ]
                        book = english_book_view_link(year, book_lessons, {item["type"] for item in items})
                        if book:
                            items.append(book)
                        return jsonify({"lessons": pair, "status": "SUMBER_ASAL", "items": items})
                    pair_note = f"Bahan gabungan belum tersedia. Senarai ini untuk Lesson {number:03d}."
                items, missing = [], []
                # The complete worksheet is an independent, source-matched PDF.
                # Do not attach a single Lesson worksheet to a paired session.
                if request.args.get("paired") != "1":
                    try:
                        from web.worksheet_complete_pdf import complete_pdf
                        if complete_pdf(year, number, unit) is not None:
                            items.append({"type": "worksheet",
                                          "title": "Latihan PdP — 3 aras + panduan guru",
                                          "url": "/api/web/rph/worksheet-pdf?" + params,
                                          "action": "Download PDF"})
                    except Exception:
                        missing.append("Latihan PdP")
                # Each verified Workbook uses the existing Telegram route.
                try:
                    label = english_workbook_metadata(year, number)
                    if label:
                        items.append({"type": "workbook", "title": label,
                                      "url": "/api/web/rph/english-workbook?" + params,
                                      "action": "Download"})
                except Exception:
                    missing.append("Workbook")
                if year in range(1, 7):
                    # The additional APIs are optional until Telegram deploys
                    # them. A missing new route must not hide existing Workbook.
                    try:
                        label = english_student_book_metadata(year, number)
                        if label:
                            items.insert(0, {"type": "textbook", "title": label,
                                             "url": "/api/web/rph/english-student-book?" + params,
                                             "action": "Download"})
                    except Exception:
                        missing.append("Student Book")
                    try:
                        tracks = english_audio_tracks(year, number)
                        for track in tracks:
                            items.append({
                                "type": "audio", "title": track["title"],
                                "url": "/api/web/rph/english-audio/" +
                                       str(track["index"]) + "?" + params,
                                "action": "Download",
                            })
                    except Exception:
                        missing.append("Audio")
                book = english_book_view_link(year, book_lessons, {item["type"] for item in items})
                if book:
                    items.append(book)
                if missing and not items:
                    return jsonify({"items": [], "error":
                                    "Sumber bahan English Telegram belum dapat disahkan."}), 503
                note = ("Bahan mengikut halaman dan trek Lesson asal; tiada janaan RPH digunakan."
                        + (" Sumber lain belum dapat disahkan: " + ", ".join(missing)
                           if missing else ""))
                return jsonify({"items": items, "status": "SUMBER_ASAL", "note": note,
                                **({"pair_note": pair_note} if pair_note else {})})
            if sub == "SCIENCE":
                from urllib.parse import urlencode
                from web.native_textbook_references import local_science_copy, private_textbook_pdf, textbook_reference
                selection = textbook_reference(year, unit, token)
                if not selection:
                    return jsonify({"items": [], "status": "BELUM_TERSEDIA"})
                pages, path = selection
                try:
                    stored = path and private_textbook_pdf(path, metadata_only=True)
                except (OSError, ValueError):
                    stored = False
                if stored:
                    params = urlencode({"year": year, "subject": sub, "unit": unit, "lesson": token})
                    return jsonify({"items": [{"type": "textbook",
                        "title": f"Buku Teks Sains Tahun {year} • m/s {pages}",
                        "url": "/api/web/rph/science-textbook?" + params,
                        "action": "Download"}], "status": "SUMBER_ASAL"})
                return jsonify({"items": [local_science_copy(year, token, pages)], "status": "SUMBER_ASAL"})
            items = music_source_links(year, unit, token)
        except Exception:
            return jsonify({"items": [], "error":
                            "Sumber bahan tambahan Telegram belum dapat disahkan."}), 503
        verified = bool(items) and all(item.get("content_verified") is True for item in items)
        if items and all(item.get("action") == "Muat Turun Audio" for item in items):
            note = "Fail audio dimuat turun daripada Google Drive sumber asal."
        else:
            note = ("Rakaman sepadan dengan skor buku teks. Pautan membuka audio pada sumber asal."
                    if verified else "Pautan audio luar: akses, kandungan dan hak edar belum disahkan.")
        return jsonify({"items": items, "status": "SUMBER_ASAL", "note": note})

    @bp.get("/api/web/rph/science-textbook")
    def science_textbook():
        error = materials_access_error()
        if error is not None:
            return error
        try:
            year, sub, unit, lesson, _ = _extra_selection()
            if sub != "SCIENCE":
                raise ValueError("Wrong textbook source")
            from web.native_textbook_references import private_textbook_pdf, textbook_reference
            selection = textbook_reference(year, unit, lesson)
            content = private_textbook_pdf(selection[1]) if selection and selection[1] else None
        except (ValueError, TypeError):
            return jsonify({"error": "Pilihan PdP Buku Teks tidak sah"}), 400
        except Exception:
            return jsonify({"error": "Fail Buku Teks belum dapat dicapai"}), 503
        if content is None:
            return jsonify({"error": "Halaman Buku Teks belum tersedia"}), 404
        pages = selection[0].replace("–", "-")
        return send_file(BytesIO(content), mimetype="application/pdf",
                         as_attachment=True, conditional=False,
                         download_name=f"CikguLaju_Sains_T{year}_{lesson}_Buku_Teks_ms_{pages}.pdf")

    @bp.get("/api/web/rph/english-paired-material/<asset>")
    def english_paired_material(asset):
        error = materials_access_error()
        if error is not None:
            return error
        from web.native_telegram_extra_materials_20261106 import (
            PAIRED_ASSET, english_paired_download,
        )

        try:
            year, sub, _, _, number = _extra_selection()
            pair = _rpt_material_pair(year, number) if sub == "ENGLISH" else None
        except (ValueError, TypeError):
            pair = None
        if pair is None or not PAIRED_ASSET.fullmatch(asset):
            return jsonify({"error": "Pilihan bahan English gabungan tidak sah."}), 404
        try:
            result = english_paired_download(year, pair, asset)
        except Exception:
            return jsonify({"error": "Bahan English gabungan belum dapat dihubungi."}), 503
        if result is None:
            return jsonify({"error": "Bahan English gabungan belum tersedia."}), 404
        data, mime, extension = result
        name = f"CikguLaju_English_Y{year}_L{pair[0]:03d}-{pair[1]:03d}_{asset}.{extension}"
        return send_file(BytesIO(data), mimetype=mime, as_attachment=True,
                         conditional=False, download_name=name)

    @bp.get("/api/web/rph/math-worksheet-pdf/<kind>")
    def math_worksheet_pdf(kind):
        error = materials_access_error()
        if error is not None:
            return error
        try:
            year, sub, unit, token, _ = _extra_selection()
            if sub != "MATH" or not re.fullmatch(r"(murid|skema)(-[a-z]{1,16})?", kind):
                raise ValueError("Wrong worksheet source")
            from web.math_worksheet_complete_pdf import complete_math_pdf
            result = complete_math_pdf(year, unit, token, kind)
        except (ValueError, TypeError):
            return jsonify({"error":"Pilihan latihan tidak sah"}), 404
        except Exception:
            return jsonify({"error":"Fail latihan belum dapat dicapai"}), 503
        if result is None:
            return jsonify({"error":"Latihan belum tersedia"}), 404
        data, filename = result
        return send_file(BytesIO(data), mimetype="application/pdf",
                         as_attachment=True, conditional=False, download_name=filename)

    def _reviewed_bbm_bank(subject, year, lesson):
        if (subject not in ppki.LOCAL_SUBJECT_LABELS and subject not in (ppki.MORAL_SUBJECT, ppki.MATH_SUBJECT)
                and not (subject == ppki.ENGLISH_SUBJECT and year in (3, 4, 5, 6))
                and not (subject == ppki.MALAY_SUBJECT and year in (4, 5, 6))):
            return None
        from web.rpt_ppki_reviewed_banks import REVIEWED_RPT_BANKS
        bank = REVIEWED_RPT_BANKS.get(subject.lower())
        return bank if bank and bank.bbm_available(year, lesson) else None

    @bp.get("/api/web/rph/ppki-bbm/<fmt>")
    def ppki_bbm(fmt):
        error = materials_access_error()
        if error is not None:
            return error
        try:
            from web.ppki_reviewed_release import bm_kesenian_bbm
            year, sub, unit, token, _ = _extra_selection()
            bank = _reviewed_bbm_bank(sub, year, token)
            if bank:
                if fmt not in {"word", "pdf"}:
                    raise ValueError("Invalid BBM format")
                data, _digest, mime, name = bank.bbm_document(year, "docx" if fmt == "word" else "pdf", token)
                response = send_file(BytesIO(data), mimetype=mime, as_attachment=True,
                                     conditional=False, download_name=name)
                response.headers["Cache-Control"] = "private, no-store"
                return response
            data = bm_kesenian_bbm(year, sub, unit, token, fmt)
        except (ValueError, TypeError):
            return jsonify({"error": "BBM belum tersedia untuk PdP ini"}), 404
        except Exception:
            return jsonify({"error": "Fail BBM belum dapat dicapai"}), 503
        suffix = "docx" if fmt == "word" else "pdf"
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if fmt == "word" else "application/pdf"
        response = send_file(BytesIO(data), mimetype=mime,
                             as_attachment=True, conditional=False,
                             download_name="BBM-BM-PPKI-T3-PdP-" + token + "." + suffix)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @bp.get("/api/web/rph/worksheet-pdf")
    def worksheet_pdf():
        error = materials_access_error()
        if error is not None:
            return error
        try:
            year, sub, unit, token, number = _extra_selection()
            if sub == "BM":
                from web.bm_worksheet_complete_pdf import complete_bm_pdf
                result = complete_bm_pdf(year, unit, token)
                data, filename = result if result is not None else (None, "")
            elif sub == "ENGLISH":
                from web.worksheet_complete_pdf import complete_pdf
                data = complete_pdf(year, number, unit)
                filename = f"CIKGULAJU_LATIHAN_EN_Y{year}_L{number:03d}.pdf"
            else:
                raise ValueError("Wrong worksheet source")
        except (ValueError, TypeError):
            return jsonify({"error": "Pilihan latihan tidak sah atau fail belum disahkan"}), 404
        except Exception:
            return jsonify({"error": "Fail latihan belum dapat dicapai"}), 503
        if data is None:
            return jsonify({"error": "Latihan belum tersedia untuk Lesson ini"}), 404
        return send_file(BytesIO(data), mimetype="application/pdf",
                         as_attachment=True, conditional=False,
                         download_name=filename)

    @bp.get("/api/web/rph/english-workbook")
    def english_workbook():
        error = materials_access_error()
        if error is not None:
            return error
        try:
            year, sub, unit, token, number = _extra_selection()
            if sub != "ENGLISH":
                raise ValueError("Wrong resource")
        except (ValueError, TypeError):
            return jsonify({"error": "Pilihan Lesson Buku Aktiviti tidak sah"}), 400
        try:
            from web.native_telegram_extra_materials_20261106 import english_workbook_pdf
            content = english_workbook_pdf(year, number)
        except Exception:
            return jsonify({"error": "Fail Buku Aktiviti dari Telegram belum tersedia"}), 503
        return send_file(BytesIO(content), mimetype="application/pdf",
                         as_attachment=True, conditional=False,
                         download_name=f"CikguLaju_English_Y{year}_Lesson_{number:03d}_Workbook.pdf")

    @bp.get("/api/web/rph/english-student-book")
    def english_student_book():
        error = materials_access_error()
        if error is not None:
            return error
        try:
            year, sub, unit, token, number = _extra_selection()
            if sub != "ENGLISH" or year not in range(1, 7):
                raise ValueError("Wrong Student Book source")
        except (ValueError, TypeError):
            return jsonify({"error": "Pilihan Student Book tidak sah"}), 400
        try:
            from web.native_telegram_extra_materials_20261106 import english_student_book_pdf
            data = english_student_book_pdf(year, number)
        except Exception:
            return jsonify({"error": "Halaman Student Book belum tersedia"}), 503
        return send_file(BytesIO(data), mimetype="application/pdf",
                         as_attachment=True, conditional=False,
                         download_name=f"CikguLaju_English_Y{year}_Lesson_{number:03d}_Student_Book.pdf")

    @bp.get("/api/web/rph/english-audio/<int:track>")
    def english_audio(track):
        error = materials_access_error()
        if error is not None:
            return error
        try:
            year, sub, unit, token, number = _extra_selection()
            if sub != "ENGLISH" or year not in range(1, 7) or not 1 <= track <= 4:
                raise ValueError("Invalid track")
        except (ValueError, TypeError):
            return jsonify({"error": "Pilihan trek audio tidak sah"}), 400
        try:
            from web.native_telegram_extra_materials_20261106 import english_audio_mp3, english_audio_wma
            if year in (1, 2):
                data = english_audio_wma(number, track, year=year)
                mime, extension = "audio/x-ms-wma", "wma"
            else:
                data = english_audio_mp3(year, number, track)
                mime, extension = "audio/mpeg", "mp3"
        except Exception:
            return jsonify({"error": "Trek audio belum disahkan atau tidak tersedia"}), 503
        return send_file(BytesIO(data), mimetype=mime,
                         as_attachment=True, conditional=False,
                         download_name=f"CikguLaju_English_Y{year}_Lesson_{number:03d}_Track_{track}.{extension}")

    return bp

