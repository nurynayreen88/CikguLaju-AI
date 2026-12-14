"""Build private RPT previews from the audited capacity proposal, never a live route."""
import argparse,json,re,subprocess,tempfile
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import fitz
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm,Pt
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from tools.build_kssr_rpt_merged_week_batch_20261126 import (
    HEADERS,WIDTHS,COLORS,mark,text_cell,date_label,fixed_grid,norm)
from web.rpt_native_word_cover import add_word_cover,cover_png
ROOT=Path(__file__).resolve().parents[1]
AUD=ROOT/"audits"
DRAFT="DRAF SEMAKAN - BELUM DILULUSKAN"
HEADERS=("TARIKH / KUMPULAN",*HEADERS[1:])
def compact_range(a,b):
    return date_label(a)[:5]+" - "+date_label(b)[:5]
def load(p):return json.loads(p.read_text(encoding="utf-8"))
def main():
    p=argparse.ArgumentParser();p.add_argument("--capacity",type=Path,required=True);p.add_argument("--index",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    capacity=load(a.capacity);idx=load(a.index)
    assert capacity["report"]["source_commit"]==idx["report"]["source_commit"]=="3787985ab714bfc3ef30aa9eb87d810f7e72173a"
    master={(r["year"],r["master_slot"]):r for r in idx["records"]};assert len(master)==283
    snapshot=load(AUD/"rpt_science_y2_y4_capacity_scenario_20261129.json")
    cal={(g,w):(start,end) for g,w,start,end in snapshot["calendar"]}
    summaries={r["year"]:r for r in capacity["report"]["summary"]}
    proposals={}
    for name in ("rph_science_y2_27_owner_practice_proposals_20261129.json","rph_science_y3_43_owner_practice_proposals_20261129.json","rph_science_23_owner_grouped_scope_proposals_20261129.json","rph_science_6_owner_missing_sp_proposals_20261129.json","rph_science_12_owner_source_hold_resolution_links_20261129.json","rph_science_y2_sp1016_two_source_resolution_proposals_20261129.json","rph_science_27_retained_ordinary_review_proposals_20261129.json"):
        for r in load(AUD/name)["records"]:
            k=(r["year"],r["master_slot"])
            assert k not in proposals
            proposals[k]=r
    ordinary={r["lesson_id"]:r for r in load(AUD/"rph_science_y2_y4_167_ordinary_5p_sync_proposals_20261128.json")["records"]}
    base=ROOT/"rpt_2027/web_2027_pdfs";manifest=load(base/"manifest.json");lock=load(base/"original_cover_layout_verified.json")
    reports=[]
    for plan in capacity["years"]:
        y=plan["year"]; key=f"sains:{y}";entry=manifest["files"][key]
        raw=(base/entry["path"]).read_bytes()
        assert sha256(raw).hexdigest()==entry["sha256"]
        doc=Document();s=doc.sections[0]
        s.page_width=Cm(29.7);s.page_height=Cm(21);s.left_margin=s.right_margin=Cm(1.15)
        s.top_margin=s.bottom_margin=Cm(1.1);s.header_distance=s.footer_distance=Cm(.45)
        doc.styles["Normal"].font.name="Arial";doc.styles["Normal"].font.size=Pt(8.5)
        s.header.paragraphs[0].text=f"RANCANGAN PENGAJARAN TAHUNAN 2027 - SAINS SK TAHUN {y}"
        s.header.paragraphs[0].alignment=WD_ALIGN_PARAGRAPH.CENTER
        for run in s.header.paragraphs[0].runs:run.bold=True;run.font.size=Pt(9)
        s.footer.paragraphs[0].text=f"SAINS SK TAHUN {y} | {DRAFT}"
        add_word_cover(doc,cover_png(raw,lock,key))
        # Mark the cover without altering the locked original cover artwork.
        s.first_page_header.paragraphs[0].text=DRAFT
        s.first_page_header.paragraphs[0].alignment=WD_ALIGN_PARAGRAPH.CENTER
        t=doc.add_table(rows=1,cols=5);t.style="Table Grid";t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
        for i,(h,w) in enumerate(zip(HEADERS,WIDTHS)):
            t.columns[i].width=Cm(w);t.rows[0].cells[i].width=Cm(w)
            text_cell(t.rows[0].cells[i],[h],bold=True,center=True,shade=COLORS["sains"])
        mark(t.rows[0]._tr.get_or_add_trPr(),"w:tblHeader")
        expected=[];trace=[];held_notes=[];total=0;session_count=0
        for window in plan["windows"]:
            w=window["window"];da=cal["A",w];db=cal["B",w]
            date_lines=["Kumpulan A",compact_range(*da),"Kumpulan B",compact_range(*db)]
            for session in window["sessions"]:
                session_count+=1
                total+=session["proposed_minutes"]
                for pos,slot in enumerate(session["master_slots"]):
                    n=master[y,slot];r=proposals.get((y,slot),{})
                    o=ordinary.get(n["candidate_native_id"],{})
                    label=r.get("title") or r.get("proposed_title") or o.get("proposed_title") or r.get("native_title") or n["master_topic"]
                    sk=[n["source_sk"]];sp=n["source_sp"].splitlines()
                    marker="PdP "+slot
                    notes=[]
                    if pos==0:notes.append(f"{session['proposed_minutes']} minit (cadangan)")
                    else:notes.append("PBD bersama PdP "+session["master_slots"][0]+"; dalam tempoh yang sama.")
                    if n["practice"]:notes.append("Pengukuhan / PBD")
                    if n["kind"]=="SOURCE_TEXT_PROPOSAL_HELD":
                        notes.append("Semak catatan SP 10.1.6 di bahagian akhir.")
                        held_notes.append({"slot":slot,"original":n["source_sp"],"proposed":n["proposed_sp_display"]})
                    trace.append({"year":y,"master_slot":slot,"session":session_count,"window":w,"sp_codes":n["sp_codes"],"candidate_native_id":n["candidate_native_id"],"legacy_overlap_ids":n["legacy_overlap_ids"],"content_refs":n["content_refs"],"kind":n["kind"],"approved":False})
                    if "5.1.3" in n["sp_codes"] and y==3:notes.append("Projek: susulan pemerhatian perlu dirancang.")
                    row=t.add_row();mark(row._tr.get_or_add_trPr(),"w:cantSplit")
                    for c,width in zip(row.cells,WIDTHS):c.width=Cm(width)
                    for i,lines in enumerate([date_lines,[marker,label],sk,sp,notes]):
                        text_cell(row.cells[i],lines,bold=i==0,center=i==0,shade="EAF1E3" if i==0 else None)
                    expected.append((marker,label,sk,sp,notes))
        summary=summaries[y]
        assert len(expected)==summary["content_slots"] and total==summary["hours"]*60 and session_count==summary["separate_sessions"]
        fixed_grid(t,COLORS["sains"])
        doc.add_page_break()
        doc.add_heading("Catatan takwim dan semakan",level=1)
        doc.add_paragraph("Tarikh ialah julat perancangan kumpulan, bukan jadual kelas disahkan. Cuti negeri dan jadual waktu guru perlu disemak.")
        for w in capacity["report"]["reserved_windows"]:
            da,db=cal["A",w],cal["B",w]
            note="Ruang fleksibel: semak cuti perayaan / gantian" if w in ("M06","M19") else "Ruang pentaksiran jika sekolah menetapkan" if w=="M18" else "Ruang pengukuhan, pentaksiran atau aktiviti sekolah"
            doc.add_paragraph(f"A: {date_label(da[0])} - {date_label(da[1])} | B: {date_label(db[0])} - {date_label(db[1])} | {note}")
        doc.add_paragraph("Cuti penggal penuh tidak dimasukkan dalam agihan sesi. Rujuk takwim induk sekolah. UASA hanya jika berkaitan dan disahkan sekolah.")
        doc.add_paragraph(f"Jumlah cadangan: {len(expected)} kandungan PdP / {session_count} sesi / {total//60} jam. Pengukuhan dalam sesi yang sama tidak menambah masa. Semua agihan masih draf.")
        if held_notes:
            assert y==2 and len(held_notes)==2 and held_notes[0]["original"]==held_notes[1]["original"] and held_notes[0]["proposed"]==held_notes[1]["proposed"]
            doc.add_heading("Catatan semakan SP 10.1.6",level=2)
            doc.add_paragraph("PdP 091 dan 092: teks asal DSKP dan cadangan berdasarkan DPK Edisi 2 berbeza. Pengesahan akademik dan visual sumber belum selesai.")
            doc.add_paragraph("DSKP asal: "+held_notes[0]["original"])
            doc.add_paragraph("Cadangan DPK: "+held_notes[0]["proposed"])
        assert len(trace)==len(expected)
        (out/f"QA_TRACE_SAINS_TAHUN_{y}.json").write_text(json.dumps(trace,ensure_ascii=False,indent=2),encoding="utf-8")
        name=f"CIKGULAJU_RPT_SAINS_SK_TAHUN_{y}_2027_INDUK_DRAF"
        word=out/(name+".docx");doc.save(word)
        check=Document(word);assert len(check.tables)==1 and len(check.tables[0].rows)==len(expected)+1
        assert check.tables[0].rows[0]._tr.get_or_add_trPr().find(qn("w:tblHeader")) is not None
        for row,(marker,label,sk,sp,notes) in zip(check.tables[0].rows[1:],expected):
            assert marker in row.cells[1].text and label in row.cells[1].text
            assert all(v in row.cells[2].text for v in sk)
            assert all(v in row.cells[3].text for v in sp)
            assert all(v in row.cells[4].text for v in notes)
            assert not re.search(r"ID rujukan:|ID penjana|(?:SCI-Y|ST[234]-PDP-)",row.cells[4].text)
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            subprocess.run(["libreoffice","-env:UserInstallation="+(tmp/"lo").as_uri(),"--headless","--convert-to","pdf","--outdir",str(tmp),str(word)],check=True,timeout=150)
            target=out/(name+".pdf");target.write_bytes((tmp/(name+".pdf")).read_bytes())
        with fitz.open(target) as pdf:
            body="\n".join(pg.get_text() for pg in list(pdf)[1:])
            assert re.findall(r"(?m)^PdP (\d{3})\s*$",body)==[m.split()[-1] for m,*_ in expected if m.startswith("PdP ")]
            for marker,*_ in expected:
                assert norm(marker) in norm(body)
            for pg in pdf:
                assert abs(pg.rect.width-841.89)<2 and abs(pg.rect.height-595.28)<2
                for block in pg.get_text("blocks"):
                    x0,y0,x1,y1=block[:4];assert x0>=-1 and y0>=-1 and x1<=pg.rect.width+1 and y1<=pg.rect.height+1
            for pg in list(pdf)[1:]:
                tx=norm(pg.get_text()).casefold()
                if re.search(r"(?m)^PdP \d{3}\s*$",pg.get_text()):
                    assert all(norm(h).casefold() in tx for h in HEADERS)
                    assert f"rancangan pengajaran tahunan 2027 - sains sk tahun {y}" in tx
            assert DRAFT in norm(body)
            assert not re.search(r"ID rujukan:|ID penjana|(?:SCI-Y[234]-PDP-|ST[234]-PDP-)",body)
            if held_notes:assert "Catatan semakan SP 10.1.6" in norm(body)
            for pg in pdf:
                pg.get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False).save(out/f"{name}_page_{pg.number+1:02d}.png")
            reports.append({"year":y,"rows":len(expected),"sessions":session_count,"minutes":total,"pages":len(pdf),"word_sha256":sha256(word.read_bytes()).hexdigest(),"pdf_sha256":sha256(target.read_bytes()).hexdigest(),"technical_notes_removed":True,"trace_rows":len(trace),"visual_review_pending":True,"release":False})
    (out/"report.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(reports))
if __name__=="__main__":main()
