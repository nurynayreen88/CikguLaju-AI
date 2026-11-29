"""Fail-closed source-backed PSV RPH adapter. NOT imported by production.

Staging preview is opt-in; production requires approval JSON, READY status
in both 210 RPH and RPT, and an explicit enabled switch. No DB writes.
"""
from __future__ import annotations
import csv
import hashlib
import io
import json
import os
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUBJECT = "Pendidikan Seni Visual"
FLAG = "CIKGULAJU_PSV_RPH_RELEASE_ENABLED"
YEAR = re.compile(r"^(?:tahun\s*)?([2-6])(?:\s*\(sk\))?$", re.I)
HEADER = re.compile(r"^# RPH Pendidikan Seni Visual Tahun ([2-6]) — PdP (\d{3})\s*$", re.M)
FIELD = re.compile(r"^\*\*([^*\n:]{1,80}):\*\*\s*(.*?)\s*$", re.M)
STEP = re.compile(
    r"^\*\*(Set induksi|Aktiviti 1|Aktiviti 2|Pengukuhan/Pentaksiran(?: PBD)?|Penutup)"
    r"[^*\n]*?:\*\*\s*(.+)$", re.M | re.I)
OBJECTIVE = re.compile(r"## Objektif dan kriteria kejayaan\s*\n(.*?)\n\s*## Langkah PdP", re.S)
EVIDENCE = re.compile(r"\b(?:Kriteria kejayaan|Bukti kejayaan|Evidens PBD|Evidens):\s*", re.I)
SP = re.compile(r"^\d+\.\d+\.\d+$")
SK = re.compile(r"^\d+\.\d+$")
STANDARD_DESCRIPTIONS = "rph_standalone/psv/kssr_standard_descriptions.json"


def _clean(value):
    return re.sub(r"\s+", " ", str(value or "").replace("**", "").replace(chr(96), "")).strip()


def _codes(value, pattern):
    values = [v.strip() for v in str(value or "").split(";") if v.strip()]
    return values if values and all(pattern.fullmatch(v) for v in values) else None


@lru_cache(maxsize=4)
def _standard_descriptions(root):
    return json.loads((Path(root) / STANDARD_DESCRIPTIONS).read_text(encoding="utf-8"))


def _year(value):
    if type(value) is int:
        return value if 2 <= value <= 6 else None
    m = YEAR.fullmatch(str(value or "").strip())
    return int(m[1]) if m else None


def _number(value):
    raw = str(value or "").strip()
    return int(raw) if raw.isascii() and raw.isdecimal() and 1 <= int(raw) <= 42 else None


@lru_cache(maxsize=5)
def _rpt(year, root):
    try:
        path = Path(root) / "rpt_2027" / "psv" / f"RPT_PSV_Tahun_{year}_2027_DRAF.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != 42:
            return None
        for n, row in enumerate(rows, 1):
            link = row.get("Fail RPH") if year < 6 else row.get("RPH")
            expected = f"rph_standalone/psv/year{year}/lesson_{n:03d}.md"
            if (row.get("PdP") != f"{n:03d}" or row.get("Tahun") != str(year)
                or link != expected or not _codes(row.get("SK"), SK)
                or not _codes(row.get("SP"), SP)
                or row.get("Status") not in ("DRAF_SEMAK", "READY")):
                return None
        return rows
    except (OSError, csv.Error, ValueError, UnicodeError):
        return None


def _candidate_content_hash(root):
    """Lock reviewed 210 RPH and five RPT CSVs to a specific immutable revision."""
    root = Path(root)
    digest = hashlib.sha256()
    digest.update(STANDARD_DESCRIPTIONS.encode("utf-8") + bytes([0]))
    digest.update((root / STANDARD_DESCRIPTIONS).read_bytes() + bytes([0]))
    for year in range(2, 7):
        source_paths = [
            Path("rpt_2027") / "psv" / f"RPT_PSV_Tahun_{year}_2027_DRAF.csv"
        ]
        source_paths += [
            Path("rph_standalone") / "psv" / f"year{year}" / f"lesson_{pdp:03d}.md"
            for pdp in range(1, 43)
        ]
        for relative in source_paths:
            digest.update(relative.as_posix().encode("utf-8"))
            digest.update(bytes([0]))
            digest.update((root / relative).read_bytes())
            digest.update(bytes([0]))
    return digest.hexdigest()


def _individual_source_audit_passed(root, expected_digest):
    """Require 210 named evidence records, not a self-declared approval JSON."""
    file = (Path(root) / "rph_standalone" / "psv" / "audits"
            / "psv_individual_210_review_20261105.csv")
    original = file.read_bytes()
    if not re.fullmatch(r"[a-f0-9]{64}", str(expected_digest or "")):
        return False
    if hashlib.sha256(original).hexdigest() != expected_digest:
        return False
    rows = list(csv.DictReader(io.StringIO(original.decode("utf-8-sig"))))
    if len(rows) != 210:
        return False
    by_id = {}
    for row in rows:
        try:
            year = int(row["Tahun"])
            pdp = int(row["PdP"])
            key = (year, pdp)
            expected_path = f"rph_standalone/psv/year{year}/lesson_{pdp:03d}.md"
            markers = set((row["Pemeriksaan_RPH_individu"] or "").split(";"))
            evidence = row["Bukti_buku"] or ""
            if (year not in range(2, 7) or pdp not in range(1, 43)
                or key in by_id or row["Fail_RPH"] != expected_path
                or row["Kelulusan_terbit"] != "PASSED"
                or not {"RPH_DIBACA", "BUKU_TEKS_VISUAL_SAH",
                        "DSKP_SEMANTIC_PASSED"}.issubset(markers)
                or not evidence.startswith("BUKU_TEKS_VISUAL_SAH:")
                or "https://" not in evidence or "ms " not in evidence.lower()
                or (row["Nota_semakan_terbuka"] or "").strip()):
                return False
            by_id[key] = True
        except (KeyError, ValueError, TypeError):
            return False
    return len(by_id) == 210


def _has_ready_status(source):
    """Only exact READY on one header line; never accept DRAF or READY suffixes."""
    return bool(re.search(r"(?m)^\*\*Status:\*\*\s*READY\s*$", source))


def _approved(root):
    """Fail closed unless source, audit ledger, and native runtime QA all agree."""
    try:
        root = Path(root)
        data = json.loads(
            (root / "rpt_2027" / "psv" / "psv_release_approval.json")
            .read_text(encoding="utf-8"))
        if not (data.get("approved") is True and data.get("rph_count") == 210
                and data.get("years") == [2, 3, 4, 5, 6]
                and data.get("source_review") == "INDIVIDUAL_TEXTBOOK_DSKP_PASSED"
                and data.get("runtime_staging") == "PASSED"
                and re.fullmatch(r"[a-f0-9]{40}",
                                 str(data.get("runtime_staging_commit") or ""))):
            return False
        if not _individual_source_audit_passed(root, data.get("audit_sha256")):
            return False
        if data.get("content_sha256") != _candidate_content_hash(root):
            return False
        # Every declared release lesson must be READY before installing the bridge.
        for year in range(2, 7):
            rows = _rpt(year, str(root.resolve()))
            if rows is None or any(row["Status"] != "READY" for row in rows):
                return False
            for pdp in range(1, 43):
                path = root / "rph_standalone" / "psv" / f"year{year}" / f"lesson_{pdp:03d}.md"
                if not _has_ready_status(path.read_text(encoding="utf-8")):
                    return False
        return True
    except (OSError, ValueError, TypeError, UnicodeError, csv.Error):
        return False


def load_candidate(year, pdp, *, preview=False, root=ROOT):
    if type(year) is not int or not 2 <= year <= 6 or type(pdp) is not int or not 1 <= pdp <= 42:
        return None
    root = str(Path(root).resolve())
    rows = _rpt(year, root)
    if rows is None:
        return None
    row = rows[pdp - 1]
    if not preview and (not _approved(root) or row["Status"] != "READY"):
        return None
    try:
        text = (Path(root) / "rph_standalone" / "psv" / f"year{year}" / f"lesson_{pdp:03d}.md").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None
    header = HEADER.search(text)
    if header is None or (int(header[1]), int(header[2])) != (year, pdp):
        return None
    meta = {k.casefold(): v.strip() for k, v in FIELD.findall(text)}
    status = meta.get("status", "")
    if "DRAF" not in status and status != "READY":
        return None
    if not preview and status != "READY":
        return None
    sk = _codes(row.get("SK"), SK)
    sp = _codes(row.get("SP"), SP)
    if not sk or _codes(meta.get("sk"), SK) != sk:
        return None
    if not sp or _codes(meta.get("sp"), SP) != sp:
        return None
    try:
        indexed = _standard_descriptions(root)[str(year)]
        parents = indexed.get("sp_parent", {})
        if any(parents.get(code, code.rsplit(".", 1)[0]) not in sk for code in sp):
            return None
        overrides = indexed.get("pdp_overrides", {}).get(str(pdp), {})
        descriptions = {}
        for kind, codes in (("sk", sk), ("sp", sp)):
            parts = []
            for code in codes:
                value = overrides.get(code, indexed[kind][code]).strip()
                if not value:
                    return None
                parts.append(f"{code} {value}")
            descriptions[kind] = " · ".join(parts)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
    match = OBJECTIVE.search(text)
    if match is None:
        return None
    split = EVIDENCE.search(match[1])
    if split is None:
        return None
    objective = _clean(match[1][:split.start()]).rstrip(". ")
    evidence = _clean(match[1][split.end():]).rstrip(". ")
    if len(objective) < 20 or len(evidence) < 18:
        return None
    stages = {}
    for label, body in STEP.findall(text):
        key = label.casefold()
        if key.startswith("pengukuhan/"):
            key = "pbd"
        stages[key] = _clean(body)
    if any(len(stages.get(k, "")) < 20 for k in
           ("set induksi", "aktiviti 1", "aktiviti 2", "pbd", "penutup")):
        return None
    title = row.get("Tajuk karya cadangan") or row.get("Tajuk unit") or ""
    extra = row.get("Tajuk/aktiviti PdP") or ""
    if year == 6 and extra and extra != title:
        title += " — " + extra
    if len(title) < 5:
        return None
    materials = _clean(meta.get("bbm"))
    # Four project anchors already have individual visual textbook evidence.
    project_pages = {20: "4–5", 21: "4–5", 41: "46–49", 42: "46–49"}
    page = project_pages.get(pdp) if year == 5 else None
    if page and _codes(row.get("SK"), SK) == ["5.1"] and f"BT ms {page}" in meta.get("buku teks", ""):
        if not re.search(r"\b(?:BT|Buku Teks)\s+ms\s*\d", materials, re.I):
            materials = materials.rstrip(" .;") + f"; Buku Teks Tahun 5 ms {page}."
    return {
        "year": year, "pdp": pdp, "title": title, "sk": row["SK"],
        "sp": row["SP"], "objective": objective, "evidence": evidence,
        "standard_descriptions": descriptions,
        "stages": stages, "materials": materials,
        "differentiation": _clean(meta.get("pembezaan")),
        "safety": _clean(meta.get("keselamatan")),
    }


def _print_source_text(value):
    """Replace internal numbered cross-references without modifying source records."""
    return re.sub(r"\b(?:PdP|Lesson)\s*[:#.-]?\s*\d+(?:\s*[–-]\s*\d+)?\b",
                  "sesi berkaitan", value, flags=re.I)


def _reflection(state, plan, previous):
    """Keep teacher text verbatim; use lesson-specific evidence for auto reflection."""
    manual = state.get("rph_teacher_reflection")
    if isinstance(manual, str) and manual.strip():
        return manual
    if str(state.get("rph_reflection_mode") or "").casefold() == "manual":
        return ""
    old = str(previous or "").strip()
    if old and not re.search(r"murid (?:mencapai|menguasai) (?:objektif|kriteria kejayaan)", old, re.I):
        return old
    for value in (plan["evidence"], plan["objective"], plan["standard_descriptions"]["sp"]):
        text = " ".join(_print_source_text(value).split()).rstrip(". ")
        for candidate in [text] + re.split(r"\s+·\s+|\s*\|\s*|;\s+|(?<=\.)\s+(?=[A-Z])", text):
            target = re.sub(r"^\d+(?:\.\d+)+\s*[—–:-]?\s*", "", candidate).rstrip(". ")
            if 18 <= len(target) <= 145 and not re.search(r"mengikut SP|fokus pembelajaran|mencapai objektif", target, re.I):
                return "Pencapaian murid dinilai berdasarkan: " + target + "."
    return old


def adapt_rows(state, rows, *, preview=False, root=ROOT):
    if not isinstance(state, dict) or not isinstance(rows, dict):
        return rows
    if str(state.get("subject") or "").strip().casefold() not in ("pendidikan seni visual", "psv"):
        return rows
    year = _year(state.get("year") or state.get("year_label"))
    number = _number(state.get("lesson_no") or state.get("pdp_no") or state.get("lesson"))
    if year is None or number is None:
        return rows
    plan = load_candidate(year, number, preview=preview, root=root)
    if plan is None:
        return rows
    if state.get("sp_code") and str(state["sp_code"]).strip() not in _codes(plan["sp"], SP):
        return rows
    if state.get("sk_code") and str(state["sk_code"]).strip() not in _codes(plan["sk"], SK):
        return rows
    s = plan["stages"]
    result = dict(rows)
    result.update({
        "MATA PELAJARAN": SUBJECT,
        "TAHUN/TINGKATAN": f"Tahun {year}",
        "TAJUK": plan["title"],
        "STANDARD KANDUNGAN": plan["standard_descriptions"]["sk"],
        "STANDARD PEMBELAJARAN": plan["standard_descriptions"]["sp"].replace(" · ", "\n"),
        "OBJEKTIF PEMBELAJARAN": plan["objective"],
        "KRITERIA KEJAYAAN": plan["evidence"],
        "SET INDUKSI": _print_source_text(s["set induksi"]),
        "AKTIVITI UTAMA": "Aktiviti 1\n" + _print_source_text(s["aktiviti 1"]) + "\n\nAktiviti 2\n" + _print_source_text(s["aktiviti 2"]),
        "REFLEKSI": _reflection(state, plan, rows.get("REFLEKSI")),
        "PENTAKSIRAN": _print_source_text(s["pbd"]),
        "PENUTUP": _print_source_text(s["penutup"]),
        "BAHAN BANTU MENGAJAR": _print_source_text(plan["materials"]),
        "PEMULIHAN / PENGAYAAN": _print_source_text(plan["differentiation"]),
    })
    return result


def install(runtime, *, enabled=None, preview=False, root=ROOT):
    if enabled is None:
        enabled = os.environ.get(FLAG) == "1"
    if not enabled or (not preview and not _approved(str(Path(root).resolve()))):
        return False
    if getattr(runtime, "CIKGULAJU_PSV_RPH_BRIDGE_ACTIVE", False):
        return True
    original = getattr(runtime, "_rph_rows", None)
    if not callable(original):
        return False

    def wrapped(state, *args, **kwargs):
        old_rows = original(state, *args, **kwargs)
        try:
            return adapt_rows(state, old_rows, preview=preview, root=root)
        except Exception:
            return old_rows

    runtime._rph_rows = wrapped
    runtime.CIKGULAJU_PSV_RPH_BRIDGE_ACTIVE = True
    return True
