"""Optional server-only Activity 3 revision for KP2027 Bright Minds SK Year 1."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import os
import re
from time import monotonic
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from docx import Document
from docx.text.paragraph import Paragraph

from web.kp2027_english_y1_v2_private import HOST, DIGEST, NoRedirect

FLAG = "CIKGULAJU_KP2027_BRIGHT_MINDS_A3_PIN"
TABLE = "kp2027_en_sk_activity3_revisions"
# One pinned, reviewed revision. The private approval row remains the live switch
# and can be reverted without a service redeploy. Preview and local stay off.
PRODUCTION_PIN = "dfe723400ffd91e5371afcbf2a1192deaeec9acfe2ece98382e452b0eddda6ed"
PRODUCTION_SERVICE_ID = "srv-dbm5go8u01pc738f40cg"
PRODUCTION_BRANCH = "production/cikgulaju-web-20261105"
LESSONS = tuple(n for n in range(1, 151) if n not in (16, 17, 18, 19))
LIMIT = 420_000
_HEX = re.compile(r"[0-9a-f]{64}")


def decode_payload(payload, pin):
    if not isinstance(payload, str) or len(payload) > 200_000:
        raise ValueError("Invalid overlay")
    if sha256(payload.encode("utf-8")).hexdigest() != pin:
        raise ValueError("Overlay integrity mismatch")
    data = json.loads(payload)
    if not isinstance(data, dict) or set(data) != {"archive_sha256", "lessons"} or data["archive_sha256"] != DIGEST:
        raise ValueError("Wrong source archive")
    rows = data["lessons"]
    if not isinstance(rows, list) or len(rows) != len(LESSONS):
        raise ValueError("Invalid coverage")
    specs = {}
    for n, row in zip(LESSONS, rows):
        if (not isinstance(row, list) or len(row) != 4 or type(row[0]) is not int or row[0] != n
                or not isinstance(row[1], str) or not _HEX.fullmatch(row[1])):
            raise ValueError("Invalid lesson identity")
        for i, value in enumerate(row[2:], 1):
            if (not isinstance(value, str) or not 8 <= len(value) <= 320 or not value.isprintable()
                    or not value.startswith(f"{i}. ") or value[3:] != value[3:].strip()):
                raise ValueError("Invalid numbered step")
        if row[2][3:].casefold() == row[3][3:].casefold():
            raise ValueError("Duplicate action")
        specs[n] = (row[1], row[2], row[3])
    return specs


@lru_cache(maxsize=8)
def _approved(base, key, pin, minute):
    """Coalesce repeated downloads per worker; refresh approval at least once per minute."""
    query = urlencode({"select": "payload", "revision_sha256": "eq." + pin,
                       "approval_status": "eq.approved", "limit": "1"})
    headers = {"apikey": key, "Accept": "application/json"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = "Bearer " + key
    req = Request(base + "/rest/v1/" + TABLE + "?" + query, headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=2) as r:
            if r.status != 200:
                return {}
            raw = r.read(LIMIT + 1)
        if len(raw) > LIMIT:
            return {}
        rows = json.loads(raw)
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            return {}
        return decode_payload(rows[0].get("payload"), pin)
    except (OSError, ValueError, TypeError, KeyError):
        return {}


def rollout_pin():
    override = os.environ.get(FLAG)
    if override is not None:
        return override
    if (os.environ.get("RENDER_SERVICE_ID") == PRODUCTION_SERVICE_ID
            and os.environ.get("RENDER_GIT_BRANCH") == PRODUCTION_BRANCH):
        return PRODUCTION_PIN
    return ""


def approved_revision(config, number):
    if type(number) is not int or number not in LESSONS:
        return None
    pin = rollout_pin()
    if not _HEX.fullmatch(pin):
        return None
    url, key = config.get("supabase_url"), config.get("supabase_key")
    if (not isinstance(url, str) or url.rstrip("/") != HOST or not isinstance(key, str)
            or len(key) < 30 or key.startswith("sb_publishable_")):
        return None
    return _approved(HOST, key, pin, int(monotonic() // 60)).get(number)


def apply_revision(word, original_sha256, record):
    """Edit only the one-step Activity 3 in the already personalized Word master."""
    if record is None or record[0] != original_sha256:
        return word, []
    d = Document(BytesIO(word))
    if tuple(len(t.rows) for t in d.tables) != (1, 9, 4, 2):
        return word, []
    sections = [r.cells[1] for t in d.tables for r in t.rows
                if len(r.cells) == 3 and r.cells[0].text == "Main Activities"]
    if len(sections) != 1:
        return word, []
    rows = sections[0].paragraphs
    expected = [(0, "Activity 1"), (1, "1. "), (2, "2. "), (3, "Activity 2"),
                (4, "1. "), (5, "2. "), (6, "3. "), (7, "Activity 3"), (8, "1. ")]
    if (len(rows) != len(expected) or any(not rows[i].text.startswith(p) for i, p in expected)
            or "Check that pupils" not in rows[8].text):
        return word, []
    last = rows[8]
    runs = last.runs
    if not runs or not runs[0].text or any(x.text for x in runs[1:]):
        return word, []
    runs[0].text = record[1]
    tail = deepcopy(last._p)
    last._p.addnext(tail)
    Paragraph(tail, last._parent).runs[0].text = record[2]
    output = BytesIO()
    d.save(output)
    return output.getvalue(), list(record[1:])
