"""Format verified Bright Minds results only after their approved lesson revision."""
from copy import deepcopy
from datetime import datetime
from io import BytesIO

from docx import Document
from docx.shared import Pt


def _set_text(paragraph, value, *, bold=None):
    runs = list(paragraph.runs)
    r = next((r for r in runs if r.text.strip()), None)
    if r is None:
        r = runs[0] if runs else paragraph.add_run()
    r.text = value
    for item in runs:
        if item._r is not r._r:
            item.text = ""
    if bold is not None:
        r.bold = bold


def _pair(p, label, value, stop):
    fmt = p.paragraph_format
    fmt.tab_stops.clear_all()
    fmt.tab_stops.add_tab_stop(Pt(stop))
    fmt.left_indent = Pt(stop + 8)
    fmt.first_line_indent = Pt(-stop - 8)
    _set_text(p, label + "\t:" + (" " + value if value else ""))


def align_book_delivery(raw, *, automatic):
    """Exact existing shape only; preserve all lesson body XML and manual notes.

    Return old/new automatic reflection text for the existing PDF parity gate.
    """
    d = Document(BytesIO(raw))
    if not d.tables or len(d.tables[0].rows) != 1 or len(d.tables[0].rows[0].cells) != 2:
        return raw, None
    left, right = d.tables[0].rows[0].cells
    ls = list(left.paragraphs)
    rs = list(right.paragraphs)
    if len(ls) != 3 or len(rs) != 4:
        return raw, None
    subject_labels = ("Subject", "Year", "Topic")
    class_labels = ("Class", "Date", "Time", "Number of Pupils")
    if any(not p.text.startswith(l + "\t") for l,p in zip(subject_labels, ls)) or any(
            not p.text.startswith(l + "\t") for l,p in zip(class_labels, rs)):
        return raw, None
    lv = [p.text.split("\t", 1)[1].strip() for p in ls]
    rv = [p.text.split("\t", 1)[1].strip() for p in rs]
    rv = [v if v and set(v) != {"_"} else "" for v in rv]
    if lv[0] not in ("English", "English SK") or lv[1] not in ("1", "Year 1") or not lv[2]:
        return raw, None
    rows = [r for table in d.tables for r in table.rows]
    criteria = [r.cells[-1].text.strip() for r in rows if r.cells[0].text == "Success Criteria"]
    reflections = [r.cells[-1] for r in rows if r.cells[0].text == "Reflection"]
    if len(criteria) != 1 or not criteria[0] or len(reflections) != 1:
        return raw, None
    for p,l,v in zip(ls, subject_labels, (lv[0], "1", lv[2]), strict=True):
        _pair(p,l,v,65)
    p = deepcopy(rs[0]._p)
    rs[0]._p.addprevious(p)
    _set_text(right.paragraphs[0], "Class Information", bold=True)
    day = ""
    if rv[1]:
        try:
            n = datetime.strptime(rv[1], "%d/%m/%Y").weekday()
            day = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[n]
        except ValueError:
            pass
    dp = deepcopy(rs[1]._p)
    rs[1]._p.addnext(dp)
    for p,l,v in zip(right.paragraphs[1:], ("Class","Date","Day","Time","Number of Pupils"),
                     (rv[0],rv[1],day,rv[2],rv[3]),strict=True):
        _pair(p,l,v,84)
    change = None
    if automatic:
        box = reflections[0]
        previous = box.text
        # Retain the approved follow-up phrase rather than guessing a new
        # activity, especially in lessons with a school-reviewed replacement.
        import re
        m = re.search(r"(?:Follow-up:\s*|\band will receive\s+)(.+)$", previous, re.I | re.S)
        support = " ".join(m[1].split()) if m else "use the planned remedial activity and reassess."
        criteria_text = " ".join(criteria[0].split())
        revised = (criteria_text + "\nPupils who met the criteria: "
                   "\nPupils who need more practice:     Follow-up: " + support)
        ps = list(box.paragraphs)
        if not ps or any(q._p.xpath(".//w:drawing|.//w:pict|.//w:object") for q in ps):
            return raw, None
        _set_text(ps[0], revised)
        for q in ps[1:]:
            q._p.getparent().remove(q._p)
        change = previous, revised
    out = BytesIO()
    d.save(out)
    return out.getvalue(),change
