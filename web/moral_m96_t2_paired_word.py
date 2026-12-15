"""Default-off companion worksheet pilot; mutate only an exact native Word."""
import os
import re

FLAG = "CIKGULAJU_MORAL_T2_U1_PAIRED_CONTENT_PILOT"
_LABELS = {
    "objektif pembelajaran": "OBJEKTIF PEMBELAJARAN",
    "kriteria kejayaan": "KRITERIA KEJAYAAN",
    "pentaksiran": "PENTAKSIRAN",
    "bahan bantu mengajar": "BAHAN BANTU MENGAJAR",
}
_ARTIFACTS = ".//w:drawing|.//w:object|.//w:pict|.//w:fldSimple|.//w:hyperlink|.//w:fldChar|.//w:sdt"


def _plain_para(cell):
    pars = cell.paragraphs
    return (len(pars) == 1 and bool(pars[0].runs)
            and not cell._tc.xpath(_ARTIFACTS))


def _text(value):
    return " ".join(value.split())


def _replace_one(cell, text):
    runs = cell.paragraphs[0].runs
    runs[0].text = text
    for run in runs[1:]:
        run.text = ""


def apply_paired_word(doc, plan, selection, label_cells):
    """Return the original plan without any partial write when a guard fails."""
    if (os.getenv(FLAG) != "1" or selection.get("year") != 2
            or type(selection.get("lesson")) is not int
            or selection["lesson"] not in (4, 6)):
        return plan
    from audits.moral_t2_u1_paired_content_preview import plan_for_qa
    from web.moral_rpt_rph_source import BASE
    try:
        new_plan = plan_for_qa(plan, selection, BASE)
    except (ValueError, KeyError, AssertionError, OSError, TypeError):
        return plan
    if new_plan is plan:
        return plan
    changes = []
    for label, field in _LABELS.items():
        hits = label_cells.get(label, [])
        if (len(hits) != 1 or not _plain_para(hits[0])
                or _text(hits[0].text) != _text(plan["fields"][field])):
            return plan
        changes.append((hits[0], new_plan["fields"][field]))
    table = doc.tables[2]
    if len(table.rows) != 4 or any(len(r.cells) != 3 for r in table.rows):
        return plan
    if [r.cells[0].text.strip() for r in table.rows] != ["Fasa", "Set Induksi", "Aktiviti Utama", "Penutup"]:
        return plan
    body = table.cell(2, 1)
    if not _plain_para(body) or re.findall(r"(?m)^Aktiviti\s+(\d+)\b", body.text) != ["1", "2"]:
        return plan
    paragraphs = new_plan["fields"]["AKTIVITI UTAMA"].splitlines()
    if len(paragraphs) != 9:
        return plan
    # All checks precede edits. Existing heading/header/standard/teacher text untouched.
    from copy import deepcopy
    for cell, value in changes:
        _replace_one(cell, value)
    p = body.paragraphs[0]
    template = deepcopy(p.runs[0]._r.rPr)
    for run in p.runs:
        p._p.remove(run._r)
    for i, line in enumerate(paragraphs):
        run = p.add_run(("\n" if i else "") + line)
        if template is not None:
            run._r.append(deepcopy(template))
        run.bold = i % 3 == 0
    return new_plan
