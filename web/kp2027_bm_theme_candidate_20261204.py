"""Draft-only BM thematic candidate catalogue, not imported by production routes.

Preserve the SHA-pinned ordinary source, archived B, 5P, quotas and dates.
Do not wire this module into production before coordinated approval.
"""
from functools import lru_cache
from hashlib import sha1
from pathlib import Path
import json
from web import kp2027_bm_rpt_aligned as bm

ROOT = Path(__file__).resolve().parents[1]
SPECS = (
    (1, 1, 33, "55abffa13aad19496103e2b0c519f0dd2fb7cbb0"),
    (2, 34, 67, "07cd847d4602409d263c1a17a1ac3b1b891cbfa2"),
    (3, 68, 100, "678d4a448ef360434ddeab24d0459ce0fcfd442e"),
    (4, 101, 129, "807eee912d57f72c2f3533d66b8d1ce59868512b"),
    (5, 130, 152, "8ac24d67f5702e014f0d198c9f7b008da4357994"),
    (6, 153, 178, "316cabef487d12fcbbe58d979c9900f3d2e3fa20"),
)
RPT_PATH = "audits/kp2027_bm_rpt_theme_aligned_common178_20261204.json"
RPT_BLOB = "80fc62cbf4fff6acf3376a47d2cef73473ead834"
CLOSURE_PATH = "audits/kp2027_bm_contextual_closure_candidates_178_20261204.json"
CLOSURE_BLOB = "aa27ab724ef5a49b868547f602b5f16d0f030b3d"
FIELDS = {"title", "objective", "induction", "activities", "criteria", "pbd",
          "material", "remedial", "extension", "closure"}
SKILLS = {"Mendengar", "Bertutur", "Membaca", "Menulis"}

def require(ok, message):
    if not ok:
        raise bm.Unavailable(message)

def read_pinned(path, expected):
    data = (ROOT / path).read_bytes()
    actual = sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    require(actual == expected, "Draft identity mismatch: " + path)
    return json.loads(data)

@lru_cache(maxsize=1)
def _records():
    rpt = read_pinned(RPT_PATH, RPT_BLOB)
    closures = read_pinned(CLOSURE_PATH, CLOSURE_BLOB)
    require(rpt["status"] == "DRAFT_RPT_ALIGNMENT_NOT_FOR_PUBLICATION"
            and closures["status"] == "DRAFT_NOT_FOR_PUBLICATION", "Not a draft")
    require([r["pdp"] for r in rpt["records"]] == list(range(1,179))
            and [r["pdp"] for r in closures["records"]] == list(range(1,179)),
            "Missing common PdP")
    source = bm.approved_source()
    result = {}
    for t, first, last, pin in SPECS:
        path = f"audits/kp2027_bm_theme0{t}_context_a{first:03d}_{last:03d}_20261204.json"
        theme = read_pinned(path, pin)
        require(theme["status"] == "DRAFT_NOT_FOR_PUBLICATION", "Unexpected theme status")
        require([r["pdp"] for r in theme["records"]] == list(range(first,last+1)),
                "Theme sequence mismatch")
        require({r["skill"] for r in theme["records"]} == SKILLS, "Missing theme skill")
        for row in theme["records"]:
            n = row["pdp"]
            original = source["A"][str(n)]
            base = bm.lesson("A",n)
            aligned = rpt["records"][n-1]
            close = closures["records"][n-1]
            require(all(row[k] == original[k] for k in ("sk_code","sk","sp_code","sp","week","stage"))
                    and row["skill"] == original["unit"], f"Source mismatch {n}")
            require(set(row["replacement"]) == FIELDS
                    and len(row["replacement"]["activities"]) == 3, f"Invalid fields {n}")
            record = {**base, **row["replacement"]}
            label = f'Tema {t}: {row["theme"]}'
            require(row["theme_no"] == close["theme_no"] == aligned["theme_no"] == t
                    and row["theme"] == aligned["theme"], f"Theme mismatch {n}")
            require(close["source_candidate_blob"] == pin
                    and close["review_status"] == "DRAFT_CONTEXT_REVIEW"
                    and close["title"] == record["title"]
                    and close["criteria"] == record["criteria"]
                    and close["skill"] == row["skill"]
                    and close["sp_code"] == record["sp_code"], f"Closure mismatch {n}")
            require(all(aligned[k] == record[k] for k in ("title","sk_code","sk","sp_code","sp"))
                    and aligned["activity_summary"] == record["activities"]
                    and aligned["assessment"] == record["pbd"], f"RPT mismatch {n}")
            record.update(unit=label+" — "+row["skill"], closure=close["closure"],
                          theme_label=label, theme_no=t, skill=row["skill"])
            result[n] = record
    require(list(result) == list(range(1,179)), "Missing PdP")
    require(len({r["closure"] for r in result.values()}) == 178, "Repeated closure")
    return result

def candidate_lesson(n):
    require(type(n) is int and 1 <= n <= 178, "Invalid draft PdP")
    from copy import deepcopy
    return deepcopy(_records()[n])

def candidate_catalogue():
    return [{"no": n, "unit": r["theme_label"], "tajuk": r["title"],
             "sp": r["sp_code"], "skill": r["skill"], "theme_no": r["theme_no"]}
            for n,r in _records().items()]
