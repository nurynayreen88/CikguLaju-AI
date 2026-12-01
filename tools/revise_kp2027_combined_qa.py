"""Revise only curriculum cells in immutable combined QA template.
Run from repository root: python -m tools.revise_kp2027_combined_qa OUTPUT
No release promotion. PDF conversion and checks are separate CI steps.
"""
import json
import re
import sys
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from web.kp2027_year1_rpt_four_subject_qa import read_qa_bundle

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "rpt_2027/kp2027/year1_four_subject_combined_ab_QA_HOLD.zip"
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
JAWI = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

def replace(cell, value):
    p = cell.paragraphs[0]
    assert len(cell.paragraphs) == 1 and p.runs, cell.text
    p.runs[0].text = value
    for run in p.runs[1:]:
        run.text = ""

def add_english_replacement_note(doc):
    """Use the stored state audit; do not invent exact replacement dates."""
    plan_path = ROOT / "audits/kp2027_rpt_four_subject_state_replacement_plan_20261201.json"
    plan_bytes = plan_path.read_bytes()
    plan = json.loads(plan_bytes)
    assert plan["status"] == "CONDITIONAL_CALENDAR_REVIEW"
    groups = plan["results"]["Bahasa Inggeris SK"]
    footer = next(p for p in doc.paragraphs if p.text.startswith("Status HOLD:"))
    p = footer.insert_paragraph_before()
    p.add_run("Panduan sesi ganti Bahasa Inggeris (2027)").bold = True
    for group, states in groups.items():
        windows = {}
        for state, info in states.items():
            for window in info["windows"]:
                key = (window["from"], window["until"], window["extra_sessions"])
                windows.setdefault(key, []).append(state)
        for (start, end, count), names in sorted(windows.items()):
            text = (f"Kumpulan {group} • {start[8:]}/{start[5:7]}–{end[8:]}/{end[5:7]}: "
                    f"{', '.join(sorted(names))} — {count} sesi ganti.")
            p = footer.insert_paragraph_before(text)
            p.paragraph_format.space_after = Pt(2)
            for run in p.runs:
                run.font.size = Pt(9)
    p = footer.insert_paragraph_before(
        "Kekalkan urutan Lesson dan jumlah sesi. Gunakan hari PdP yang tersedia jika jadual sekolah "
        "mengizinkan, atau susun sesi ganti dalam hari PdP berikutnya. Jangan jadualkan pada cuti "
        "atau tempoh pentaksiran. Tarikh sebenar tertakluk kepada jadual sekolah dan cuti negeri.")
    for run in p.runs:
        run.font.size = Pt(9)
    return sha256(plan_bytes).hexdigest()

def main(out):
    out.mkdir(parents=True, exist_ok=False)
    original = read_qa_bundle(SOURCE.read_bytes())
    manifest = {"status":"HOLD", "files":[], "subjects":{}}
    for (subject, fmt), (payload, name, digest) in original.items():
        if fmt != "docx":
            continue
        raw = (ROOT / "audits" / f"kp2027_rpt_t1_{subject}_20261130.json").read_bytes()
        data = json.loads(raw)
        doc = Document(BytesIO(payload))
        table = doc.tables[0]
        rows = table.rows
        # Match header cell widths to the fixed table grid; avoid breaking Lesson.
        for cell, column in zip(rows[0].cells, table.columns):
            cell.width = column.width
        header = rows[0].cells[0].paragraphs[0]
        run = header.runs[0]
        run.text = run.text.replace(" A/B", "\nA/B")
        run.font.size = Pt(9)
        header.alignment = WD_ALIGN_PARAGRAPH.CENTER
        expected = {g:[(code,b["from"],b["until"]) for b in blocks for code in b["standards"]]
                    for g,blocks in data["calendar"].items()}
        seen = {"A":[], "B":[]}
        focus_seen = {"A":{}, "B":{}}
        edited = 0
        for row in rows[1:]:
            cells = row.cells
            code = cells[3].text.translate(DIGITS).split()[0]
            st = data["standards"][code]
            slots = re.findall(r"([AB]):\s*(\d+)", cells[0].text.translate(DIGITS))
            assert slots, cells[0].text
            for g,n in slots:
                n=int(n)
                assert n == len(seen[g])+1
                actual, start,end = expected[g][n-1]
                assert actual == code
                dates = f"{g}: {start[8:]}/{start[5:7]} – {end[8:]}/{end[5:7]}"
                assert dates in cells[1].text, (dates,cells[1].text)
                seen[g].append(code)
            display_code = code.translate(JAWI) if subject == "pendidikan_islam" else code
            new_sp = display_code + " " + st["statement"]
            if cells[3].text != new_sp:
                replace(cells[3],new_sp)
                edited += 1
            if subject == "pendidikan_islam":
                focus = []
                for g,n in slots:
                    item = data["pdp_focus_allocation"][g][int(n)-1]
                    assert item["sp"] == code
                    focus.append((item["focus"],item["phase"]))
                    focus_seen[g].setdefault(code,set()).update(item["focus_indices"])
                assert all(x==focus[0] for x in focus)
                replace(cells[4], " ".join(focus[0][0])+" • "+focus[0][1]+".")
            elif subject == "bahasa_arab" or code in data.get("activity_alignment_review", {}).get("affected", {}):
                # Keep the revised activity aligned with the corrected standard.
                # Preserve the existing progression suffix, if present.
                suffix = cells[4].text.partition(" • ")[2]
                replace(cells[4],st["activity"]+(" • "+suffix if suffix else ""))
        for g in ("A","B"):
            assert seen[g]==[x[0] for x in expected[g]]
            if subject=="pendidikan_islam":
                assert all(len(focus_seen[g][c])==len(s["source_focus_ms"]) for c,s in data["standards"].items())
        replacement_plan_sha = add_english_replacement_note(doc) if subject == "bahasa_inggeris_sk" else None
        target=out/name
        doc.save(target)
        verified=Document(target)
        assert len(verified.tables[0].rows)==len(rows)
        assert [p.text for p in verified.paragraphs]==[p.text for p in doc.paragraphs]
        manifest["files"].append({"name":name,"bytes":target.stat().st_size,
            "sha256":sha256(target.read_bytes()).hexdigest(),"source_sha256":sha256(raw).hexdigest()})
        manifest["subjects"][subject]={"counts":{g:len(v) for g,v in seen.items()},
            "sp_count":len(data["standards"]),"changed_sp_rows":edited,
            "source_sp_sequence_identical":{"A":True,"B":True},
            "focus_coverage":{g:sum(len(v) for v in c.values()) for g,c in focus_seen.items()} if subject=="pendidikan_islam" else None}
        if replacement_plan_sha:
            manifest["subjects"][subject]["replacement_plan_sha256"] = replacement_plan_sha
        if data.get("activity_alignment_review"):
            manifest["subjects"][subject]["activity_alignment_review"] = data["activity_alignment_review"]["affected"]
        print(subject, manifest["subjects"][subject])
    assert len(manifest["files"]) == 4
    (out/"MANIFEST_QA.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")

if __name__=="__main__":
    main(Path(sys.argv[1]))
