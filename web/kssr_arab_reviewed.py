"""Private KSSR SK Arabic Y2–Y6 masters; absent control leaves prior paths unchanged."""
from datetime import date
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from time import monotonic
from urllib.request import Request, build_opener
from xml.dom import minidom
from zipfile import ZipFile

from web.native_telegram_rph_client import NativeRPHUnavailable
from web.ppki_pi_t3_teacher_fields import W, XML, children, text
from web.rph_teacher_reflection import clean_reflection, valid_teacher_fields
from web.rpt_kssr_bm_private_storage import NoRedirects, _server_settings

SOURCE = "kssr-arab-sk-reviewed-word-master"
YEARS = {2: 60, 3: 60, 4: 58, 5: 60, 6: 60}
BUCKET = "cikgulaju-materials"
_LABELS = ("الفصل:", "التاريخ:", "اليوم:", "الوقت:", "عدد التلاميذ:")
_DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")
_NUM = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

def _edition(year):
    return f"arab-sk-t{year}-kssr-2027-v1"

@lru_cache(maxsize=2)
def _bank(year):
    raw = Path(__file__).with_name(f"kssr_arab_t{year}_verified.json").read_bytes()
    d = json.loads(raw)
    if (d["edition"] != _edition(year) or set(d["units"]) != {f"u{i:02d}" for i in range(1, 5)}
            or list(d["items"]) != [f"{n:03d}" for n in range(1, YEARS[year] + 1)]
            or set(d["shards"]) != {_edition(year) + "-" + u + ".zip" for u in d["units"]}):
        raise ValueError("Invalid Arabic manifest")
    for item in d["items"].values():
        if (item["unit"] not in d["units"] or item["shard"] != _edition(year)+"-"+item["unit"]+".zip"
                or not (0 < len(item["title"]) <= 160) or not re.fullmatch(r"[123]\.\d\.\d", item["sp"])
                or set(item["assets"]) != {"docx", "pdf"}):
            raise ValueError("Invalid Arabic identity")
    return sha256(raw).hexdigest(), d

def _get(base, key, name, cap, mime, timeout):
    headers = {"apikey": key, "Accept": mime, "Cache-Control": "no-store"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    url = f"{base}/storage/v1/object/authenticated/{BUCKET}/{name}"
    with build_opener(NoRedirects()).open(Request(url, headers=headers), timeout=timeout) as res:
        if res.status != 200:
            raise ValueError("Private Arabic source unavailable")
        data = res.read(cap+1)
    if not 0 < len(data) <= cap:
        raise ValueError("Invalid Arabic payload size")
    return data

@lru_cache(maxsize=8)
def _control(base, key, year, tick):
    # Additive opt-in keeps the tested preview selector intact. The live
    # marker is still written via the usual private Storage approval flow.
    try:
        live_raw = _get(base, key, _edition(year)+"-live.json", 512, "application/json", 3)
    except Exception:
        live_raw = None
    if live_raw is not None:
        try:
            live = json.loads(live_raw)
            if live == {"manifest_sha256": _bank(year)[0], "mode": "live"}:
                return ("live", None)
        except (ValueError, TypeError):
            pass
    try:
        raw = _get(base, key, _edition(year)+"-publication.json", 512, "application/json", 3)
        d = json.loads(raw)
        if type(d) is not dict or d.get("manifest_sha256") != _bank(year)[0]:
            return None
        if d.get("mode") == "live" and set(d) == {"manifest_sha256", "mode"}:
            return ("live", None)
        if (d.get("mode") == "preview" and set(d) == {"manifest_sha256", "mode", "reviewer_id"}
                and type(d["reviewer_id"]) is int and 0 < d["reviewer_id"] < 2**63):
            return ("preview", d["reviewer_id"])
    except Exception:
        pass
    return None

def ready(year, account, paid, cfg=None):
    if year not in YEARS or type(account) is not dict or not account.get("authenticated"):
        return False
    try:
        if cfg is None:
            from web_v1_telegram_auth_routes import _config
            cfg = _config()
        if not cfg or cfg.get("account_backend") != "supabase":
            return False
        if os.getenv(f"CIKGULAJU_ARAB_SK_Y{year}_PRIVATE_READY") not in (None, "1"):
            return False
        base, key = _server_settings(cfg)
        mode = _control(base, key, year, int(monotonic()/5))
        return mode is not None and (mode[0] == "live" or (
            paid is True and type(account.get("telegram_user_id")) is int
            and account["telegram_user_id"] == mode[1]))
    except Exception:
        return False

def selection(year, unit, lesson):
    item = _bank(year)[1]["items"].get(lesson)
    if item is None or item["unit"] != unit:
        raise NativeRPHUnavailable("Invalid Arabic PdP selection")
    return item

def choices(year, unit=None):
    d = _bank(year)[1]
    if unit is None:
        return [{"value": u, "label": l, "status": "READY", "has_ready_lessons": True}
                for u, l in d["units"].items()]
    if unit not in d["units"]:
        raise ValueError("Invalid Arabic unit")
    return [{"value": n, "label": f"PdP {n} — {v['title']}", "status": "READY",
             "formats": ["word", "pdf"]}
            for n, v in d["items"].items() if v["unit"] == unit]

def _matched(data, pin, magic):
    if len(data) != pin["bytes"] or sha256(data).hexdigest() != pin["sha256"] or not data.startswith(magic):
        raise ValueError("Arabic source fingerprint mismatch")
    return data

@lru_cache(maxsize=2)
def _archive(base, key, year, shard):
    pin = _bank(year)[1]["shards"][shard]
    if not 0 < pin["bytes"] <= 1_700_000:
        raise ValueError("Invalid Arabic archive cap")
    return _matched(_get(base, key, shard, pin["bytes"], "application/zip", 8), pin, b"PK\x03\x04")

def _asset(base, key, year, lesson, item, ext):
    pin = item["assets"][ext]
    if not 8000 <= pin["bytes"] <= 150_000:
        raise ValueError("Invalid Arabic document cap")
    with ZipFile(BytesIO(_archive(base, key, year, item["shard"]))) as z:
        info = z.getinfo(lesson+"."+ext)
        if info.file_size != pin["bytes"]:
            raise ValueError("Invalid Arabic member size")
        with z.open(info) as stream:
            data = stream.read(pin["bytes"]+1)
    return _matched(data, pin, b"PK\x03\x04" if ext == "docx" else b"%PDF-")

def _fill(raw, fields):
    note = clean_reflection(fields.get("reflection", ""))
    when = date.fromisoformat(fields["date"]) if fields["date"] else None
    values = (fields["class"], when.strftime("%d/%m/%Y") if when else "",
              _DAYS[when.weekday()] if when else "", fields["time"], fields["students"])
    docx = BytesIO()
    with ZipFile(BytesIO(raw)) as src:
        part = "word/document.xml"
        info = src.getinfo(part)
        if info.file_size > 450_000:
            raise ValueError("Unsupported Arabic document XML")
        xml = src.read(part)
        if b"<!DOCTYPE" in xml.upper():
            raise ValueError("Unsupported Arabic document XML")
        document = minidom.parseString(xml)
        tables = children(document.getElementsByTagNameNS(W, "body")[0], "tbl")
        if len(tables) != 4:
            raise ValueError("Unexpected Arabic layout")
        boxes = children(children(tables[0], "tr")[0], "tc")
        subject, klass = (children(box, "p") for box in boxes)
        heading_values = tuple(text(p).partition(":") for p in subject)
        subject_labels = tuple(label for label, _, _ in heading_values)
        if (len(subject_labels) != 4 or subject_labels[:2] != ("المادة", "الصف")
                or subject_labels[2] not in ("المحور", "الوحدة", "الوحدة الأولى",
                                             "الوحدة الثانية", "الوحدة الثالثة", "الوحدة الرابعة")
                or subject_labels[3] != "الموضوع"
                or not all(sep == ":" and value.strip() for _, sep, value in heading_values)
                or tuple(map(text, klass)) != ("بيانات الصف", *_LABELS)):
            raise ValueError("Unexpected Arabic teacher boxes")

        def node(parent, name):
            return document.createElementNS(W, f"{parent.prefix}:{name}")

        def append(run, value):
            e = node(run, "t")
            e.setAttributeNS(XML, "xml:space", "preserve")
            e.appendChild(document.createTextNode(value))
            run.appendChild(e)

        def main_run(para):
            runs = children(para, "r")
            if len(runs) != 1:
                raise ValueError("Unexpected Arabic text runs")
            for child in list(runs[0].childNodes):
                if child not in children(runs[0], "rPr"):
                    runs[0].removeChild(child)
            return runs[0]

        def header(para, label, value):
            pr, = children(para, "pPr")
            for old in children(pr, "tabs"):
                pr.removeChild(old)
            tabs = node(pr, "tabs")
            # Insert before spacing/alignment; keep the source's RTL and run style.
            later = next((child for child in pr.childNodes
                          if child.localName in ("bidi", "spacing", "ind", "jc", "rPr")), None)
            if later is None:
                pr.appendChild(tabs)
            else:
                pr.insertBefore(tabs, later)
            for spacing in children(pr, "spacing"):
                for attr, amount in (("before", "0"), ("after", "20"),
                                     ("line", "252"), ("lineRule", "auto")):
                    spacing.setAttributeNS(W, f"{spacing.prefix}:{attr}", amount)
            for pos in (1440, 1700):
                tab = node(tabs, "tab")
                tab.setAttributeNS(W, f"{tab.prefix}:val", "right")
                tab.setAttributeNS(W, f"{tab.prefix}:pos", str(pos))
                tabs.appendChild(tab)
            run = main_run(para)
            append(run, label)
            run.appendChild(node(run, "tab"))
            append(run, ":")
            if value:
                run.appendChild(node(run, "tab"))
                append(run, value)

        for para, (label, _, value) in zip(subject, heading_values, strict=True):
            header(para, label, value.strip())
        for para, label, value in zip(klass[1:], _LABELS, values, strict=True):
            header(para, label[:-1], value.translate(_NUM))

        rows = [children(row, "tc") for row in children(tables[1], "tr")]
        criteria = [" ".join(text(pair[1]).split()) for pair in rows
                    if text(pair[0]) == "معيار النجاح"]
        boxes = children(children(tables[-1], "tr")[-1], "tc")
        ps = children(boxes[1], "p")
        if text(boxes[0]) != "التأمل" or len(ps) != 2 or len(criteria) != 1 or not criteria[0]:
            raise ValueError("Unexpected Arabic reflection")
        run = main_run(ps[0])
        lines = note.splitlines() if note else (
            criteria[0],
            "عدد التلاميذ الذين حقّقوا المعيار:",
            "عدد التلاميذ الذين لم يحقّقوا المعيار:    المتابعة: أنشطة العلاج.",
        )
        for i, line in enumerate(lines):
            if i:
                run.appendChild(node(run, "br"))
            append(run, line)
        boxes[1].removeChild(ps[1])
        with ZipFile(docx, "w") as out:
            for item in src.infolist():
                out.writestr(item, document.toxml(encoding="utf-8") if item.filename == part else src.read(item))
    return docx.getvalue()

def document(selected, fmt):
    try:
        year = selected["year"]
        u, n, fields = selected["unit"], selected["lesson"], selected["teacher"]
        if (selected["source"], selected["subject"]) != (SOURCE, "ARAB") or fmt not in ("word", "pdf") or not valid_teacher_fields(fields):
            raise ValueError("Invalid Arabic document request")
        from web_v1_telegram_auth_routes import _config
        base, key = _server_settings(_config())
        item = selection(year, u, n)
        docx = _fill(_asset(base, key, year, n, item, "docx"), fields)
        if fmt == "word":
            return BytesIO(docx)
        from web.rpt_word_master_remote import convert
        try:
            pdf = convert(docx, 1, timeout=22 if year in (2, 3) else 16)
            import fitz
            with fitz.open(stream=pdf, filetype="pdf") as printed:
                if len(printed) != 1:
                    raise ValueError("Unexpected printed page count")
                bounds = printed[0].rect
                if abs(bounds.width - 595.28) > 2 or abs(bounds.height - 841.89) > 2:
                    raise ValueError("Unexpected printed page size")
            return BytesIO(pdf)
        except Exception as exc:
            if year in (2, 3):
                from logging import getLogger
                getLogger(__name__).warning("ARAB_SK_CUSTOM_PDF year=%s failure=%s", year, type(exc).__name__)
            raise
    except Exception as exc:
        raise NativeRPHUnavailable("Arabic Word master unavailable") from exc

