"""Visual-only, subject-keyed RPH backgrounds. No file or access mutations."""
import os
import re
from io import BytesIO
from zipfile import ZipFile

FLAG = "CIKGULAJU_RPH_SUBJECT_PALETTE"
SUBJECT_COLORS = {
    "BM": "E7EFF7",
    "ENGLISH": "DDF1EF",
    "MATH": "EAE5F8",
    "SCIENCE": "E4F1E5",
    "PI": "F8ECDD",
    "ARAB": "F5E7D1",
    "SEJARAH": "EEE7D8",
    "MORAL": "F6E6EF",
    "PJ": "F3F0D8",
    "PK": "E6F3F5",
    "PSV": "F2EAF6",
    "MUSIC": "E7E4FA",
    "RBT": "E7EDF0",
    "ALAM": "EBF1D9",
    "PENGURUSAN_KEHIDUPAN": "F1EBFA",
    "KEMAHIRAN_MANIPULATIF": "F2E2F0",
    "PENGURUSAN_DIRI": "EBF3E0",
    "KHA": "F7E6DA",
    "PSSAS": "E4EFDF",
    "PTMK": "DEEAF6",
    "SENI_KREATIF": "F8E2E9",
    "BAHASA_CINA": "F8E0DE",
    "BAHASA_TAMIL": "F4E5CE",
    "BAHASA_IBAN": "E6EDEA",
    "BAHASA_KADAZANDUSUN": "F0EAD0",
    "BAHASA_SEMAI": "EDF2CE",
    "TRANSISI": "F3F7FA",
    "AKUATIK": "DBEEF3",
}
ALIASES = {
    "BAHASA_MELAYU": "BM", "BM_SJK": "BM",
    "BAHASA_INGGERIS": "ENGLISH", "BAHASA_INGGERIS_SK": "ENGLISH",
    "BAHASA_INGGERIS_SJK": "ENGLISH", "BI": "ENGLISH",
    "MATEMATIK": "MATH", "MATHEMATICS": "MATH", "DLP_MATH": "MATH", "MATH_DLP": "MATH",
    "SAINS": "SCIENCE", "DLP_SCIENCE": "SCIENCE", "SCIENCE_DLP": "SCIENCE",
    "PENDIDIKAN_ISLAM": "PI", "BAHASA_ARAB": "ARAB",
    "PENDIDIKAN_MORAL": "MORAL",
    "PENDIDIKAN_JASMANI": "PJ", "PENDIDIKAN_JASMANI_DAN_PENDIDIKAN_KESIHATAN": "PJ",
    "PENDIDIKAN_JASMANI_DAN_KESIHATAN": "PJ", "PENDIDIKAN_JASMANI_KESIHATAN": "PJ",
    "PENDIDIKAN_KESIHATAN": "PK", "PJPK": "PJ",
    "PENDIDIKAN_SENI_VISUAL": "PSV", "MUZIK": "MUSIC", "PENDIDIKAN_MUZIK": "MUSIC",
    "REKA_BENTUK_DAN_TEKNOLOGI": "RBT", "ALAM_DAN_MANUSIA": "ALAM",
    "PPKI": "PENGURUSAN_KEHIDUPAN", "KEMAHIRAN_HIDUP_ASAS": "KHA",
    "PENDIDIKAN_SAINS_SOSIAL_ALAM_SEKITAR": "PSSAS",
    "PENDIDIKAN_SAINS_SOSIAL_DAN_ALAM_SEKITAR": "PSSAS",
    "PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI": "PTMK",
    "PENDIDIKAN_TEKNOLOGI_MAKLUMAT_DAN_KOMUNIKASI": "PTMK",
    "PENDIDIKAN_SENI_KREATIF": "SENI_KREATIF",
}
assert len(set(SUBJECT_COLORS.values())) == len(SUBJECT_COLORS)
# Only explicit, reviewed table-cell tints. Leave neutral accent panels unchanged.
REVIEWED_PPKI = ("E7EFF7", "E9F2FB", "F1EBFA")
_CELL = re.compile(rb"<w:tcPr(?:\s[^>]*)?>.*?</w:tcPr>", re.S)
_SHADE = re.compile(rb"<w:shd\b[^<>]*/>", re.S)
_FILL = re.compile(rb"""(\bw:fill\s*=\s*)(["'])([0-9a-fA-F]{6})\2""")


def enabled():
    override = os.getenv(FLAG)
    if override is not None:
        return override == "1"
    # No new Render environment slot is required. Local/test/staging remain off.
    # An explicit override takes priority, or revert this scope to roll back.
    return (os.getenv("RENDER_SERVICE_ID") == "srv-dbm5go8u01pc738f40cg"
            and os.getenv("RENDER_GIT_BRANCH") == "production/cikgulaju-web-20261105")


def subject_color(subject):
    value = re.sub(r"[^A-Z0-9]+", "_", str(subject or "").upper()).strip("_")
    for suffix in ("_PPKI", "_SJKC", "_SJKT", "_SK"):
        if value.endswith(suffix):
            value = value[:-len(suffix)]
            break
    return SUBJECT_COLORS.get(ALIASES.get(value, value))


def recolor_rph(word, subject, source_colors):
    """Match only source-tint attributes of direct cell shades, byte-preserving otherwise."""
    if not enabled() or not (target := subject_color(subject)):
        return word
    source = {x.upper().encode("ascii") for x in source_colors}
    target = target.encode("ascii")

    def shade(match):
        body = match[0]
        if re.search(rb"\bw:themeFill\s*=", body):
            return body
        return _FILL.sub(lambda m: m[1]+m[2]+target+m[2]
                         if m[3].upper() in source else m[0], body)

    with ZipFile(BytesIO(word)) as input_zip:
        name = "word/document.xml"
        previous = input_zip.read(name)
        current = _CELL.sub(lambda m: _SHADE.sub(shade, m[0]), previous)
        if current == previous:
            return word
        out = BytesIO()
        with ZipFile(out, "w") as new:
            new.comment = input_zip.comment
            for info in input_zip.infolist():
                new.writestr(info, current if info.filename == name else input_zip.read(info))
    return out.getvalue()
