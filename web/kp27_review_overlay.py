"""Local candidate: apply one expressly approved teaching overlay to a pinned SK lesson."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from re import fullmatch
from docx import Document
from docx.text.paragraph import Paragraph

def _paragraph_text(p, value):
    runs = p.runs
    if not runs or not runs[0].text or any(r.text for r in runs[1:]):
        raise ValueError("Unexpected teaching paragraph")
    runs[0].text = value

def _append_after(p, value):
    element = deepcopy(p._p)
    p._p.addnext(element)
    _paragraph_text(Paragraph(element, p._parent), value)

def apply_overlay(personalized, original, lesson, spec, reflection_mode):
    """Return edited Word + new strings for print parity. An absent release uses old Word."""
    if spec is None:
        return personalized, []
    if (type(lesson) is not int or lesson != spec["lesson"]
            or spec["state"] != "approved"
            or sha256(original).hexdigest() != spec["source_sha256"]
            or reflection_mode not in ("auto", "manual")):
        raise ValueError("Unverified lesson overlay")
    phrases = [*spec["activity1"], *spec["activity3"], *spec["auto_reflection"]]
    if (any(len(spec[key]) != 2 for key in ("activity1", "activity3", "auto_reflection"))
            or any(not isinstance(s, str) or not 4 <= len(s) <= 220 or not s.isprintable()
                   for s in phrases)
            or len(set(phrases)) != len(phrases)):
        raise ValueError("Invalid overlay paragraphs")
    if not all(fullmatch(fr"{i % 2 + 1}\. .+", phrase) for i, phrase in enumerate(phrases[:4])):
        raise ValueError("Invalid activity numbering")
    doc = Document(BytesIO(personalized))
    cells = {}
    for t in doc.tables:
        for r in t.rows:
            if len(r.cells) >= 2 and r.cells[0].text in ("Main Activities", "Reflection"):
                label = r.cells[0].text
                if label in cells:
                    raise ValueError("Duplicate overlay section")
                cells[label] = r.cells[1]
    activity = cells["Main Activities"].paragraphs
    if (len(activity) != 9 or not all(activity[n].text.startswith(key) for n, key in
            [(0, "Activity 1"), (1, "1. "), (2, "2. "), (3, "Activity 2"),
             (4, "1. "), (5, "2. "), (6, "3. "), (7, "Activity 3"), (8, "1. ")])):
        raise ValueError("Unexpected activity layout")
    for n, phrase in zip((1, 2, 8), phrases[:3]):
        _paragraph_text(activity[n], phrase)
    _append_after(activity[8], phrases[3])
    if reflection_mode == "auto":
        reflection = cells["Reflection"].paragraphs
        if len(reflection) != 1 or reflection[0].text != spec["prior_reflection"]:
            raise ValueError("Unexpected automatic reflection")
        _paragraph_text(reflection[0], phrases[4])
        _append_after(reflection[0], phrases[5])
    out = BytesIO()
    doc.save(out)
    return out.getvalue(), phrases if reflection_mode == "auto" else phrases[:4]

# The single release is inactive unless the server-only row is approved.
# No lesson text or credentials are stored in the codebase.
import json
from urllib.parse import urlencode
from urllib.request import Request, build_opener

RELEASE = "bright-minds-sk-016-019-a"
TABLE = "kp2027_en_sk_review_release"
LESSONS = (16, 17, 18, 19)
PAYLOAD_SHA = "6aad9698a2082589300a92f5e545b1e5133c28ddd07106fe001f1c19cdb8933c"

def approved_spec(config, lesson, prior_reflection, opener=None):
    if lesson not in LESSONS:
        return None
    from web.kp2027_english_y1_v2_private import HOST, NoRedirect
    url, key = config.get("supabase_url"), config.get("supabase_key")
    if not isinstance(url, str) or url.rstrip("/") != HOST or not isinstance(key,str) or len(key)<30 or key.startswith("sb_publishable_"):
        return None
    hdr={"apikey":key, "Accept":"application/json"}
    if not key.startswith("sb_secret_"):
        hdr["Authorization"]="Bearer "+key
    query=urlencode({"select":"payload","edition":"eq."+RELEASE,"release_state":"eq.approved","limit":1})
    transport=opener or build_opener(NoRedirect()).open
    req=Request(f"{HOST}/rest/v1/{TABLE}?{query}",headers=hdr)
    try:
        with transport(req,timeout=2) as res:
            if res.status!=200:
                return None
            body=res.read(8193)
        if len(body)>8192:
            return None
        entries=json.loads(body)
        if not isinstance(entries,list) or len(entries)!=1 or not isinstance(entries[0],dict):
            return None
        payload=entries[0].get("payload")
        if not isinstance(payload,str) or sha256(payload.encode("utf-8")).hexdigest()!=PAYLOAD_SHA:
            return None
        specs=json.loads(payload)
        if tuple(s["lesson"] for s in specs)!=LESSONS:
            return None
        return dict(specs[lesson-LESSONS[0]],state="approved",prior_reflection=prior_reflection)
    except (OSError, ValueError, TypeError, KeyError):
        return None
