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
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    capacity=load(AUD/"rpt_science_y2_y4_capacity_scenario_20261129.json")
    seq=load(AUD/"rpt_science_y2_y4_197_rebased_order_proposal_20261129.json")["records"]
    idx=load(AUD/"rph_5p_science_y2_y3_y4_consolidated_197_20261128.json")["records"]
    extra=load(AUD/"rpt_science_y2_y4_six_missing_sp_five_scope_proposals_20261129.json")["records"]
    native={r["native_id"]:r for r in seq}
    refs={r["lesson_id"]:r for r in idx}
    scope={"QA-SCOPE-"+str(r["year"])+"-"+"_".join(r["codes"]):r for r in extra}
    cal={(g,w):(start,end) for g,w,start,end in capacity["calendar"]}
    base=ROOT/"rpt_2027/web_2027_pdfs";manifest=load(base/"manifest.json");lock=load(base/"original_cover_layout_verified.json")
    reports=[]
    for plan in capacity["years"]:
        y=plan["year"]; key=f"sains:{y}";entry=manifest["files"][key]
        raw=(base/entry["path"]).read_bytes()
        assert sha256(raw).hexdigest()==entry["sha256"]
        ledger=load(AUD/f"rph_5p_science_kssr_t{y}_dskp_candidates_20261128.json")
        dskp={d["code"]:d for r in ledger["records"] for d in r["dskp"]}
        dskp.update({r["code"]:r for r in ledger.get("hold",[]) if r.get("code")})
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
        expected=[];total=0
        for window in plan["windows"]:
            # Repeat the compact date on every row. This avoids a vertical merged
            # cell spanning a page break and leaving an empty first-column tail.
            w=window["w"];da=cal["A",w];db=cal["B",w]
            date_lines=["Kumpulan A",compact_range(*da),"Kumpulan B",compact_range(*db)]
            for cid,minutes in window["lessons"]:
                n=native.get(cid);e=scope.get(cid);assert bool(n)^bool(e)
                codes=n["sp_codes"] if n else e["codes"]
                label=n["proposed_title"] if n else e["title"]
                held=bool(n and n["kind"]=="DSKP_TEXT_HOLD")
                standards=[dskp[c] for c in codes]
                sk=list(dict.fromkeys(d.get("sk") or "SK 10.1 Set Binaan (rujukan belum disahkan)" for d in standards))
                sp=[d["code"]+" "+d["sp"] for d in standards]
                total+=minutes
                marker="PdP "+cid.rsplit("-",1)[-1] if n else "Skop tambahan "+"/".join(codes)
                notes=[f"Cadangan: {minutes} minit"]
                if e:notes.append("Belum ada ID penjana.")
                else:notes.append("ID: "+cid)
                if held:notes.append("DITAHAN: teks SP perlu pengesahan.")
                elif n and n["kind"]=="CODE_PRESERVING_TITLE_REPAIR":notes.append("Cadangan pembetulan tajuk.")
                if n and refs[cid].get("textbook_pages_reference"):notes.append("Rujukan BT calon: "+str(refs[cid]["textbook_pages_reference"]))
                if cid=="SCI-Y3-PDP-037":notes.append("Projek: pemerhatian susulan perlu dijadualkan.")
                row=t.add_row();mark(row._tr.get_or_add_trPr(),"w:cantSplit")
                for c,width in zip(row.cells,WIDTHS):c.width=Cm(width)
                for i,lines in enumerate([date_lines,[marker,label],sk,sp,notes]):
                    text_cell(row.cells[i],lines,bold=i==0,center=i==0,shade="EAF1E3" if i==0 else None)
                expected.append((marker,label,sp))
        assert len(expected)==plan["total"] and total==plan["minutes"]
        fixed_grid(t,COLORS["sains"])
        doc.add_page_break()
        doc.add_heading("Catatan takwim dan semakan",level=1)
        doc.add_paragraph("Tarikh ialah julat perancangan kumpulan, bukan jadual kelas disahkan. Cuti negeri dan jadual waktu guru perlu disemak.")
        for w in capacity["reserved_windows"]:
            da,db=cal["A",w],cal["B",w]
            note="Ruang fleksibel: semak cuti perayaan / gantian" if w in ("M06","M19") else "Ruang pentaksiran jika sekolah menetapkan" if w=="M18" else "Ruang pengukuhan, pentaksiran atau aktiviti sekolah"
            doc.add_paragraph(f"A: {date_label(da[0])} - {date_label(da[1])} | B: {date_label(db[0])} - {date_label(db[1])} | {note}")
        doc.add_paragraph("Cuti penggal penuh tidak dimasukkan dalam agihan sesi. Rujuk takwim induk sekolah. UASA hanya jika berkaitan dan disahkan sekolah.")
        doc.add_paragraph(f"Jumlah cadangan: {len(expected)} PdP / {total//60} jam. Semua kandungan dan agihan masih draf.")
        name=f"CIKGULAJU_RPT_SAINS_SK_TAHUN_{y}_2027_DRAF"
        word=out/(name+".docx");doc.save(word)
        check=Document(word);assert len(check.tables)==1 and len(check.tables[0].rows)==len(expected)+1
        assert check.tables[0].rows[0]._tr.get_or_add_trPr().find(qn("w:tblHeader")) is not None
        for row,(marker,label,sp) in zip(check.tables[0].rows[1:],expected):
            assert marker in row.cells[1].text and label in row.cells[1].text
            assert all(v in row.cells[3].text for v in sp)
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            subprocess.run(["libreoffice","-env:UserInstallation="+(tmp/"lo").as_uri(),"--headless","--convert-to","pdf","--outdir",str(tmp),str(word)],check=True,timeout=150)
            target=out/(name+".pdf");target.write_bytes((tmp/(name+".pdf")).read_bytes())
        with fitz.open(target) as pdf:
            body="\n".join(pg.get_text() for pg in list(pdf)[1:])
            assert re.findall(r"(?m)^PdP (\d{3})\s*$",body)==[m.split()[-1] for m,_,_ in expected if m.startswith("PdP ")]
            for marker,_,_ in expected:
                assert norm(marker) in norm(body)
            for pg in pdf:
                assert abs(pg.rect.width-841.89)<2 and abs(pg.rect.height-595.28)<2
                for block in pg.get_text("blocks"):
                    x0,y0,x1,y1=block[:4];assert x0>=-1 and y0>=-1 and x1<=pg.rect.width+1 and y1<=pg.rect.height+1
            for pg in list(pdf)[1:]:
                tx=norm(pg.get_text()).casefold()
                if re.search(r"\bPdP \d{3}\b",pg.get_text()):
                    assert all(norm(h).casefold() in tx for h in HEADERS)
                    assert f"rancangan pengajaran tahunan 2027 - sains sk tahun {y}" in tx
            assert DRAFT in norm(body)
            for pg in pdf:
                pg.get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False).save(out/f"{name}_page_{pg.number+1:02d}.png")
            reports.append({"year":y,"rows":len(expected),"minutes":total,"pages":len(pdf),"word_sha256":sha256(word.read_bytes()).hexdigest(),"pdf_sha256":sha256(target.read_bytes()).hexdigest(),"visual_review_pending":True,"release":False})
    (out/"report.json").write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding="utf-8");print(json.dumps(reports))
if __name__=="__main__":main()
