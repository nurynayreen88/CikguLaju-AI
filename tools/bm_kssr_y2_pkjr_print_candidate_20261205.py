"""Private admin review candidate only. Never used by public teacher routes.
Preserve the complete original BM draft and append clearly marked proposed PKJR.
No assertion of official scheduling, approval or completed module coverage.
"""
import json
from io import BytesIO
from functools import lru_cache
from docx import Document
from tools import bm_kssr_y2_premium_print_candidate_20261204 as bm

FIRST = {
    5: ("Komponen keselamatan kenderaan", "Menyalin empat nama komponen dan dua ayat dengan tepat serta menerangkan satu fungsi.",
        ["Kenal pasti komponen melalui gambar BAM.", "Salin empat nama komponen dan dua ayat yang disediakan guru.", "Semak ejaan dan terangkan satu fungsi secara lisan."]),
    10: ("Ciri keselamatan kenderaan", "Menyalin satu perenggan dengan ejaan, tanda baca dan jarak tepat serta menyatakan dua ciri keselamatan.",
        ["Bincangkan dua ciri keselamatan kenderaan.", "Salin perenggan pendek ciptaan guru tentang persediaan perjalanan.", "Bandingkan dengan contoh dan betulkan tulisan."]),
    17: ("Prasarana jalan raya", "Membaca empat label dan tiga ayat dengan tepat serta memadankan tiga prasarana dengan kegunaannya.",
        ["Baca empat label prasarana dengan bimbingan.", "Baca tiga ayat ciptaan guru dan padankan dengan prasarana.", "Terangkan satu kegunaan prasarana untuk keselamatan pejalan kaki."])
}

@lru_cache(maxsize=1)
def proposals():
    a=json.loads(bm.pinned("audits/bm_kssr_y2_pkjr_source_reconciliation_20261205.json","6721913d1d755bf3062cdaf9e0459b7d3f01b3fc"))
    b=json.loads(bm.pinned("audits/bm_kssr_y2_pkjr_remaining14_20261205.json","3b9df0ba4e8b1cbb50dbaa6b6174ff1a38ebdaf9"))
    assert a["status"]=="DRAFT_SOURCE_RECONCILIATION_NOT_RELEASE"
    assert b["status"]=="PROPOSED_17_SLOT_COVERAGE_NOT_APPROVED"
    out={}
    for r in a["proposed_first_three"]:
        n=r["pdp"]
        topic,criterion,steps=FIRST[n]
        out[n]=dict(topic=topic,criterion=criterion,steps=steps,hp=[r["candidate_hp"]],pages=r["bam_pages"],activities=[r["bam_activity"]])
    for r in b["records"]:
        n=r["pdp"]
        assert n not in out and r["status"]=="PROPOSED_NOT_APPROVED"
        criterion=r["criterion"].removeprefix("Murid ")
        out[n]=dict(topic=r["topic"],criterion=criterion[0].upper()+criterion[1:],steps=r["steps"],hp=r["hp"],pages=r["bam_pages"],activities=r["bam_activities"])
    assert sorted(out)==a["rpt_pkjr_slots"]
    assert sorted(i for r in out.values() for i in r["activities"])==list(range(1,25))
    for n,r in out.items():
        assert "+ PKJR" in bm.print_record(n)["title"] and len(r["steps"])==3
    return out

def draft_integrated_word(n, teacher_payload=None):
    """One-page candidate: no shrinking text or deleting original BM.
    If overflow occurs, keep on HOLD and review duration/layout separately.
    """
    if type(n) is not int or n not in proposals():
        raise ValueError("Only 17 proposed PKJR slots")
    r=proposals()[n]
    d=Document(BytesIO(bm.draft_word(n, teacher_payload)))
    t=d.tables[1]
    bm._body_row(t.add_row(),"PKJR (cadangan)","HP "+", ".join(r["hp"])+"; BAM m/s "+", ".join(map(str,r["pages"]))+". "+r["criterion"])
    act=d.tables[2]
    row=act.add_row()
    bm._p(row.cells[0],"Aktiviti PKJR (cadangan)",bold=True,first=True)
    bm._p(row.cells[1],r["topic"],bold=True,before=0,after=1,first=True)
    for i,s in enumerate(r["steps"],1):
        bm._p(row.cells[1],f"{i}.\t{s}",before=0,after=1,indent=True)
    # Put the supplement before the unchanged BM closing activity.
    act.rows[2]._tr.addprevious(row._tr)
    bm._p(d.tables[3].cell(1,1),"PKJR: "+bm.reflection_text(r["criterion"]),before=1,after=0)
    # The original footer remains an explicit hold. Add an accurate draft note
    # to replace the 'BM only' disclaimer, never remove the PKJR warning.
    for p in d.sections[0].footer.paragraphs:
        for run in p.runs:
            run.text=run.text.replace("Komponen BM sahaja; PKJR belum disahkan","Cadangan PKJR; PKJR belum disahkan")
    buf=BytesIO();d.save(buf);return buf.getvalue()
