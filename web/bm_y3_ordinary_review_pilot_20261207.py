"""Reviewed BM SK Year 3 ordinary RPH release; native choices remain intact."""
import os,re,json
from datetime import date
from io import BytesIO
from pathlib import Path

SOURCE="bm-y3-ordinary-reviewed"
FLAG="CIKGULAJU_BM_Y3_ORDINARY_RELEASE_ENABLED"
PREFIX="bm3rph-"
ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/"audits/bm_y3_ordinary_review_pilot_20261207.json").read_text())
APPROVED={r["pdp"]:r for r in d["records"]}
HELD=set(d["held"])
if (d["status"]!="EDITORIAL_CONTENT_PASS_ORDINARY" or len(d["records"])!=137 or set(APPROVED)!={1, 2, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33, 34, 36, 37, 38, 39, 41, 42, 43, 45, 46, 47, 48, 49, 51, 52, 53, 54, 55, 56, 57, 59, 60, 61, 62, 63, 64, 65, 67, 68, 69, 70, 71, 72, 73, 74, 76, 77, 78, 80, 81, 82, 83, 85, 86, 87, 88, 90, 91, 92, 93, 95, 97, 98, 99, 100, 102, 103, 104, 105, 106, 108, 109, 110, 111, 113, 114, 115, 117, 118, 119, 121, 122, 123, 124, 126, 127, 128, 129, 130, 131, 132, 133, 134, 135, 136, 137, 138, 140, 141, 142, 143, 144, 146, 147, 148, 149, 150, 152, 153, 154, 155, 156, 158, 159, 160, 161, 163, 164, 165}
        or len(HELD)!=28 or not HELD.isdisjoint(APPROVED)
        or any("pkjr" in r["title"].casefold() for r in APPROVED.values())):
    raise ValueError("BM Year 3 staging allowlist changed")
FONT="Carlito"
PINK="F4E6EB"
DARK="492635"
GREY="F7F6F7"
HEADS=("Set Induksi","Aktiviti 1","Aktiviti 2","Aktiviti 3","Penutup")
TIMES=(5,15,20,15,5)

def enabled():
    return os.environ.get(FLAG, "1") == "1"

def normalized(value):
    return " ".join(re.sub(r"^(?:tema|unit)\s+\d+\s*[:.\-–]?\s*", "", str(value).strip(), flags=re.I).casefold().split())

def matches(row, title):
    return any(normalized(row.get(key, "")) == normalized(title) for key in ("value", "label"))

def missing(rows, title):
    return not any(matches(row, title) for row in rows)

def distinct(values):
    return list(dict.fromkeys(values))

def candidates(theme=None, unit=None):
    return [r for r in APPROVED.values()
            if (theme is None or normalized(r["theme"]) == normalized(theme))
            and (unit is None or normalized(r["unit"]) == normalized(unit))]

def add_themes(source, year):
    old = source.list_bm_themes(year)
    if not enabled() or year != 3:
        return old
    return list(old) + [{"value":t,"label":t} for t in distinct(r["theme"] for r in APPROVED.values()) if missing(old,t)]

def _theme(source, theme):
    """A synthetic theme is valid solely when no authoritative equivalent exists."""
    matching = [r for r in source.list_bm_themes(3) if matches(r,theme)]
    if len(matching) > 1:
        raise ValueError("Ambiguous native theme")
    if matching:
        if matching[0]["value"] != theme:
            raise ValueError("Native theme key mismatch")
        return theme
    if theme not in distinct(r["theme"] for r in APPROVED.values()):
        raise ValueError("Unknown review theme")
    return None

def add_units(source, year, theme):
    if not enabled() or year != 3 or not candidates(theme):
        return source.list_bm_units(year,theme)
    native_theme = _theme(source,theme)
    old = source.list_bm_units(year,native_theme) if native_theme is not None else []
    return list(old) + [{"value":u,"label":u} for u in distinct(r["unit"] for r in candidates(theme)) if missing(old,u)]

def _native_topics(source, theme, unit):
    native_theme = _theme(source,theme)
    units = source.list_bm_units(3,native_theme) if native_theme is not None else []
    matching = [r for r in units if matches(r,unit)]
    if len(matching) > 1:
        raise ValueError("Ambiguous native unit")
    if matching:
        if matching[0]["value"] != unit:
            raise ValueError("Native unit key mismatch")
        return source.list_bm_topics(3,native_theme,unit), True
    if unit not in distinct(r["unit"] for r in candidates(theme)):
        raise ValueError("Unknown review unit")
    return [], False

TOPIC_PREFIX = "bm3premium-topic:"

def add_topics(year, theme, unit, rows):
    if not enabled() or year != 3:
        return rows
    extra = []
    for title in distinct(r["title"] for r in candidates(theme,unit)):
        if missing(rows,title):
            extra.append({"value":title,"label":title})
        else:
            # Keep the existing native topic exactly as-is; distinguish reviewed
            # premium selection so no legacy PdP or file is overwritten.
            extra.append({"value":TOPIC_PREFIX+title,"label":title+" — RPH Premium"})
    return list(rows) + extra

def topics(source, year, theme, unit):
    if not enabled() or year != 3 or not candidates(theme,unit):
        return source.list_bm_topics(year,theme,unit)
    old, _ = _native_topics(source,theme,unit)
    return add_topics(year,theme,unit,old)

def new_pdps(source, year, theme, unit, topic):
    if not enabled() or year != 3 or not candidates(theme,unit):
        return None
    old, native = _native_topics(source,theme,unit)
    premium = topic.startswith(TOPIC_PREFIX)
    selected = topic[len(TOPIC_PREFIX):] if premium else topic
    matched = [r for r in candidates(theme,unit) if r["title"] == selected]
    if matched and (missing(old,selected) if not premium else not missing(old,selected)):
        return [{"value":f"{PREFIX}{r['pdp']:03d}", "label":f"PdP {r['pdp']:03d} — {r['title']} • {r['skill']}",
                 "pdp_no":r["pdp"],"skill":r["skill"],"textbook_ref":f"BT{r['volume']} m/s {r['page']}" if r["page"] is not None else "",
                 "activitybook_ref":r.get("activitybook_ref","")} for r in matched]
    return None if native else []

def resolve(year, unit, token, source=None):
    if not enabled() or year != 3 or not isinstance(token,str) or not re.fullmatch(r"bm3rph-\d{3}",token):
        raise ValueError("Invalid release selection")
    n = int(token[len(PREFIX):])
    if n not in APPROVED or normalized(unit) != normalized(APPROVED[n]["unit"]):
        raise ValueError("Unreleased PdP")
    if source is None:
        from web.authoritative_http_source import AuthoritativeHttpCurriculumSource
        source = AuthoritativeHttpCurriculumSource(os.environ.get("CIKGULAJU_AUTHORITATIVE_API_URL","").strip(),
                                                   os.environ.get("CIKGULAJU_AUTHORITATIVE_API_TOKEN",""))
    item = APPROVED[n]
    themes = [r["value"] for r in source.list_bm_themes(3) if matches(r,item["theme"])]
    if len(themes)>1:
        raise ValueError("Ambiguous source theme")
    theme = themes[0] if themes else item["theme"]
    old,_ = _native_topics(source,theme,unit)
    # Premium token is an isolated namespace; native choices are not replaced.
    return n

def word(n,teacher):
    if not enabled() or type(n) is not int or n not in APPROVED:
        raise ValueError("BM Year 3 pilot held")
    teacher=dict(teacher)
    src=teacher.get("date")
    if src and re.fullmatch(r"\d{4}-\d{2}-\d{2}",src):
        actual=date.fromisoformat(src)
        teacher["date"]=actual.strftime("%d/%m/%Y")
        teacher["day"]=("Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad")[actual.weekday()]
    from web.bm_y3_format_20261207 import render_word
    output=BytesIO()
    render_word(APPROVED[n],output,teacher,release=True)
    return output.getvalue()

def document(n,fmt,teacher):
    raw=word(n,teacher)
    if fmt=="word":return BytesIO(raw)
    if fmt=="pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(raw,1,timeout=90))
    raise ValueError("Invalid document format")
