"""Web-only English Year 5 delivery from already teacher-reviewed source files.

Keep existing Telegram final-release gate (including its delivery evidence) and
teacher-choice proposals unchanged. Use the approved CikguLaju design with English labels.
"""
from io import BytesIO
from hashlib import sha256
import os
import re
from pathlib import Path
from functools import lru_cache
from web.english_y5_standalone_runtime import (
    _passes_qa, _CONTENT_QA_GATES, CHOICE_LESSONS, LESSON_ROOT,
)
from web.english_y5_fixed_draft_preview_runtime import preview_rows

SOURCE = "english-y5-teacher-reviewed-web"
FLAG = "CIKGULAJU_ENGLISH_Y5_REVIEWED_WEB_ENABLED"
_APPROVAL = ("teacher_approved", *_CONTENT_QA_GATES)
# Owner approved the exact Lesson 1 source in the Web release discussion.
# Keep it separate: the original manifest participates in the Telegram digest.
_WEB_ONLY_APPROVALS = {1: "7aabaaa29ff8445d2b6f87c3181bbeef0fdf47979d649f79da59b3162afbe7b8"}
SUBJECTS = {"ENGLISH": "Bahasa Inggeris"}

def enabled():
    return os.environ.get(FLAG,"1") == "1"

def reviewed_fields(number, root=LESSON_ROOT):
    if not enabled() or type(number) is not int or number in CHOICE_LESSONS:
        return None
    return _fields(number,Path(root).resolve())

@lru_cache(maxsize=160)
def _fields(number,root):
    source=root/f"lesson_{number:03d}.md"
    if not source.is_file() or source.is_symlink():
        return None
    approved = _passes_qa(number,root,_APPROVAL)
    if not approved:
        exact = _WEB_ONLY_APPROVALS.get(number)
        if not exact or not _passes_qa(number,root,_CONTENT_QA_GATES) or sha256(source.read_bytes()).hexdigest()!=exact:
            return None
    rows=preview_rows({"year":5,"subject":"ENGLISH","lesson_no":number}, {}, root=root)
    if not rows:
        return None
    topic = rows.get("TAJUK","")
    draft = "CADANGAN CIKGULAJU (DRAF) — "
    if not topic.startswith(draft) or not topic[len(draft):].strip():
        return None
    rows["TAJUK"] = topic[len(draft):]
    return tuple((key,value) for key,value in rows.items())

def descriptor(number, unit, teacher, root=LESSON_ROOT):
    fields=reviewed_fields(number,root)
    if fields is None:
        return None
    from web.telegram_rph_parity import build_layout
    data={"year":5,"subject":"ENGLISH","unit":unit,"lesson":number,"teacher":teacher,
          "fields":[{"label":key,"value":value} for key,value in fields],
          "source":SOURCE,"status":"READY","formats":["word","pdf"]}
    data["title"]=dict(fields)["TAJUK"]
    layout=build_layout(data,SUBJECTS)
    data["telegram_layout"]=layout
    layout["phases"][1]["activity"]=layout["phases"][1]["activity"].removeprefix("AKTIVITI UTAMA:\n")
    timing=re.findall(
        r"(?im)^\s*(?:\d+\.\s*)?(?:\*\*)?"
        r"(?:Set induction|Activity [123]|Closure)\s*\((\d+) min(?:utes)?\)",
        (Path(root)/f"lesson_{number:03d}.md").read_text(encoding="utf-8"),
    )
    if len(timing)==5 and sum(map(int,timing))==60:
        for phase, amount in zip(layout["phases"],(int(timing[0]),sum(map(int,timing[1:4])),int(timing[4]))):
            if not phase["notes"]:
                phase["notes"]=f"{amount} min"
    # Apply the house reflection only to this exact, reviewed Web descriptor.
    if not teacher.get("reflection"):
        criteria = " ".join(str(dict(fields).get("KRITERIA KEJAYAAN") or "").split())
        if criteria:
            footer=data["telegram_layout"]["footer"][-1]
            footer["value"]=(
                criteria + "\nNumber of pupils who met the success criteria: \n"
                "Number of pupils who need further support: \n"
                "Follow-up: Repeat the practice linked to the success criteria with guidance."
            )
    return data

def document(data, fmt):
    if not enabled() or data.get("subject")!="ENGLISH" or data.get("year")!=5 or data.get("source")!=SOURCE:
        raise ValueError("Unsupported reviewed RPH selection")
    doc = BytesIO()
    render_word(data,doc)
    from web.rph_subject_palette import recolor_rph
    doc = BytesIO(recolor_rph(doc.getvalue(), "ENGLISH", ("E7EFF7", "F2EAF6")))
    if fmt=="word":
        return doc
    if fmt=="pdf":
        from web.rpt_word_master_remote import convert
        return BytesIO(convert(doc.getvalue(),1,timeout=90))
    raise ValueError("Unsupported reviewed RPH format")

def render_word(data, target):
    """Approved four-box CikguLaju layout, with unchanged English lesson text."""
    from docx import Document
    from docx.shared import Cm, Pt
    from docx.oxml.ns import qn
    from web.kp2027_bm_premium_candidate_20261204 import _table,_p,_xml,_gap

    layout=data["telegram_layout"]
    hdr={field["label"]:field["value"] for field in layout["header"]}
    doc=Document()
    sec=doc.sections[0]
    sec.page_width,sec.page_height=Cm(21),Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(1.25)
    sec.top_margin,sec.bottom_margin=Cm(1.2),Cm(1.15)
    normal=doc.styles["Normal"]
    normal.font.name,normal.font.size="Arial",Pt(9)
    normal.paragraph_format.space_after=Pt(0)
    title=doc.add_paragraph()
    title.alignment=1
    title.paragraph_format.space_after=Pt(8)
    run=title.add_run("DAILY LESSON PLAN")
    run.bold,run.font.size=True,Pt(14)

    def shade(cell):
        pr=cell._tc.get_or_add_tcPr()
        fill=pr.find(qn("w:shd"))
        if fill is None:
            _xml(pr,"shd",{"fill":"F2EAF6"})
        else:
            fill.set(qn("w:fill"),"F2EAF6")
    def line(cell,value,*,bold=False,first=False,indent=False,before=0,after=1,size=9):
        if native_labels and "**" in value:
            p=_p(cell,"",bold=bold,first=first,indent=indent,before=before,after=after,size=size,line=1.02)
            p.clear()
            for i,part in enumerate(re.split(r"\*\*([^*\n]+)\*\*",value)):
                if part:
                    run=p.add_run(part)
                    run.bold=bold or i%2==1
                    run.font.size=Pt(size)
            return p
        return _p(cell,value,bold=bold,first=first,indent=indent,before=before,after=after,size=size,line=1.02)

    head=_table(doc,1,(11.6,6.9))
    left,right=head.rows[0].cells
    shade(left);shade(right)
    raw_topic=hdr["Topic"]
    proposal=data.get("status")=="DRAF UNTUK SEMAKAN GURU"
    if proposal:
        raw_topic=raw_topic.removeprefix("CADANGAN CIKGULAJU (DRAF) — ")
    topic,mark,focus=raw_topic.partition(" — ")
    native_labels=data.get("keep_native_labels") is True
    subject_label=hdr["Subject"] if native_labels else "English Language SK"
    left_fields=[("Subject",subject_label),("Year",hdr["Year / Form"].removeprefix("Year ").removeprefix("Tahun ")),
                 ("Unit",topic)]
    if mark:
        left_fields.append(("Focus",focus))
    if proposal:
        left_fields.append(("Status","Draft · Teacher-choice suggestion"))
    reviewed = data.get("source") == SOURCE and not proposal and not native_labels
    if reviewed:
        from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
        left.vertical_alignment = right.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        line(left, "Subject Information", bold=True, first=True)
    for i,(label,value) in enumerate(left_fields):
        p=line(left,label,bold=not reviewed,first=i==0 and not reviewed,size=10)
        p.paragraph_format.tab_stops.add_tab_stop(Pt(52))
        if reviewed:
            p.paragraph_format.tab_stops.add_tab_stop(Pt(61))
            p.add_run("\t:"+("\t"+value if value else "")).font.size=Pt(10)
        else:
            p.add_run("\t: "+value).font.size=Pt(10)
    line(right,"Class Information",bold=True,first=True)
    for label,key in (("Class","Class"),("Date","Date"),("Day","Day"),("Time","Time"),
                      ("No. of Pupils","Number of Pupils")):
        value = hdr[key]
        if reviewed:
            value = "" if re.fullmatch(r"[\s_–—-]*", value) else value
            p=line(right,label+"\t:"+("\t"+value if value else ""))
            p.paragraph_format.tab_stops.add_tab_stop(Pt(63))
            p.paragraph_format.tab_stops.add_tab_stop(Pt(72))
        else:
            p=line(right,f"{label}\t: {value}")
            p.paragraph_format.tab_stops.add_tab_stop(Pt(63))

    _gap(doc)
    keys=("Main Content Standard","Main Learning Standard","Complementary Content Standard",
          "Complementary Learning Standard","Learning Objectives","Success Criteria","Prior Knowledge",
          "Teaching and Learning Materials","CCE / Values","HOTS / 21st Century Skills","Assessment")
    rows=[(k,hdr[k]) for k in keys if k in hdr and hdr[k].strip() not in ("","—")]
    body=_table(doc,len(rows),(4.65,13.85))
    for row,(label,value) in zip(body.rows,rows):
        shade(row.cells[0])
        line(row.cells[0],label,bold=True,first=True)
        line(row.cells[1],value,first=True)

    _gap(doc)
    lesson=_table(doc,3,(4.65,13.85))
    for i,phase in enumerate(layout["phases"]):
        left,right=lesson.rows[i].cells
        shade(left)
        line(left,phase["label"],bold=True,first=True)
        if phase["notes"]:
            line(left,phase["notes"])
        activity=phase["activity"]
        parts=re.split(r"(?mi)^(Activity [1-9](?:[^\n]*?))\s*$",activity)
        if i==1 and len(parts)>1:
            written=False
            if parts[0].strip():
                line(right,parts[0].strip(),first=True)
                written=True
            for j in range(1,len(parts),2):
                line(right,parts[j],bold=True,first=not written,before=2 if written else 0)
                written=True
                for k,s in enumerate(parts[j+1].strip().splitlines(),1):
                    if s.strip():
                        text=s.strip()
                        if native_labels and re.match(r"^(?:\d+[.)]|[-•])\s",text):
                            line(right,text,indent=True)
                        else:
                            line(right,f"{k}.\t{text}",indent=True)
        else:
            for j,s in enumerate((v.strip() for v in activity.splitlines() if v.strip()),1):
                text=s if native_labels and re.match(r"^(?:\d+[.)]|[-•])\s",s) else f"{j}.\t{s}"
                line(right,text,first=j==1,indent=True)

    _gap(doc)
    foot=_table(doc,len(layout["footer"]),(4.65,13.85))
    for row,section in zip(foot.rows,layout["footer"]):
        shade(row.cells[0])
        line(row.cells[0],section["label"],bold=True,first=True)
        line(row.cells[1],section["value"],first=True)
    from web.rph_black_type import apply as apply_house_type
    apply_house_type(doc)
    doc.save(target)
