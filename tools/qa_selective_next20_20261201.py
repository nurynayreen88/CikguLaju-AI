"""QA only: identify safe layout candidates for 20 previously flagged RPTs.
No upload or production writes. Preserve complete source lesson rows and links.
"""
from pathlib import Path
from io import BytesIO
from collections import Counter
import argparse,json,re,tempfile
import fitz
from docx import Document
from tools.qa_rpt_cover_only_first_batch_20261201 import make
from tools.stage_cover_only_13_20261201 import render
from tools.qa_selective_word_13_20261201 import measure,check,body_signature
from tools.qa_rbt_approved_cover_pagination_20261201 import repack_rows
from tools.kssr_rpt_compact_measured_20261201 import compact,snapshot
SCOPE={"bahasa_melayu":range(2,7),"matematik":range(2,4),"pendidikan_moral":range(2,7),"pjpk":range(2,7),"sains":range(2,5)}
def run(s,y,root):
    d=root/str(y);d.mkdir()
    old,raw,word,pdf,png=make(s,y,d)
    source_pages,source_flags=measure(raw)
    first=render(word,d,"baseline")
    n0,flags0=measure(first)
    before=snapshot(Document(BytesIO(word)));sig=body_signature(first)
    with fitz.open(stream=raw,filetype="pdf") as src:
        ids=[(m[1] or "",int(m[2])) for p in list(src)[1:] for m in re.finditer(r"(?m)^(?:(PJ|PK) )?(?:PdP|Lesson) (\d{3})\s*$",p.get_text())]
        source_links=Counter(l["uri"] for p in list(src)[1:] for l in p.get_links() if l["kind"]==fitz.LINK_URI)
    # Baseline Word was constructed by strict source-cell extraction. Verify its
    # actual printed lesson sequence and URI counts before assessing pagination.
    from tools import build_kssr_rpt_merged_week_batch_20261126 as b
    manifest=json.loads((b.ROOT/"manifest.json").read_text())
    lock=json.loads((b.ROOT/"original_cover_layout_verified.json").read_text())
    _,_,_,expected_ids,expected_links,_=b.build_word(s,y,manifest,lock)
    assert sig[0]==[f"{i:03d}" for _,i in expected_ids] and sig[1]==Counter(expected_links)
    candidates=[]
    if flags0 or source_flags:
        for mode,limits in (("measure",(440,480,510,535)),("rows",(3,4,5,6,7,8))):
            for limit in limits:
                try:
                    cand=compact(word,first,limit=limit)[0] if mode=="measure" else repack_rows(word,limit)
                    printed=render(cand,d,mode+str(limit))
                    n,flags=check(cand,printed,sig,before)
                    if n<=n0 and (not flags0 or sum(flags)<sum(flags0)):
                        candidates.append((n,sum(flags),len(flags),mode,limit))
                except Exception as exc:print("REJECT",s,y,mode,limit,type(exc).__name__,str(exc)[:100],flush=True)
    row={"subject":s,"year":y,"source_pdf_pages":source_pages,"source_pdf_flags":len(source_flags),"source_word_pages":n0,"source_word_flags":len(flags0),"lesson_count":len(expected_ids),"status":"HOLD_FOR_REVIEW"}
    if candidates:
        n,blank,k,mode,limit=min(candidates)
        row.update(candidate_word_pages=n,candidate_flags=k,mode=mode,limit=limit,word_improvement=n<n0 or k<len(flags0),pdf_candidate_improvement=bool(source_flags) and n<=source_pages and k<len(source_flags),status="CANDIDATE_REVIEW_REQUIRED")
    print("SELECTIVE_NEXT20="+json.dumps(row),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SCOPE,required=True);a=p.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        for y in SCOPE[a.subject]:
            try:run(a.subject,y,Path(temp))
            except Exception as e:print("SELECTIVE_NEXT20="+json.dumps({"subject":a.subject,"year":y,"status":"HOLD","error":str(e)[:300]}),flush=True)
if __name__=="__main__":main()
