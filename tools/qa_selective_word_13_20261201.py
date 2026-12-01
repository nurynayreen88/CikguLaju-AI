"""Audit and selectively compact the native Word versions of 13 RPTs.
The separately verified PDF originals are not modified. No publication.
"""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from collections import Counter
import argparse,tempfile,json,re
import fitz
from docx import Document
from tools.qa_rpt_cover_only_first_batch_20261201 import make,SUBJECTS
from tools.stage_cover_only_13_20261201 import render
from tools.qa_rbt_approved_cover_pagination_20261201 import repack_rows
from tools.kssr_rpt_compact_measured_20261201 import compact,snapshot
from tools.rpt_kssr_physical_pages import verify_pages
def measure(raw):
    with fitz.open(stream=raw,filetype="pdf") as d:
        spaces=[]
        for p in list(d)[1:]:
            if p.number==len(d)-1:continue
            rects=[x["rect"] for x in p.get_drawings() if x["rect"].width>=p.rect.width*.08 and x["rect"].y0>20 and x["rect"].y1<p.rect.height-15]
            if rects:
                unused=max(0,p.rect.height-40-max(r.y1 for r in rects))
                if unused>(p.rect.height-40)*.25:spaces.append(round(unused,1))
        return len(d),spaces
def body_signature(raw):
    with fitz.open(stream=raw,filetype="pdf") as d:
        body="\n".join(p.get_text() for p in list(d)[1:])
        ids=re.findall(r"(?m)^(?:(?:PJ|PK) )?(?:PdP|Lesson) (\d{3})\s*$",body)
        links=Counter(l["uri"] for p in list(d)[1:] for l in p.get_links() if l["kind"]==fitz.LINK_URI)
        return ids,links
def check(word,raw,reference,original_snapshot):
    assert snapshot(Document(BytesIO(word)))==original_snapshot
    assert body_signature(raw)==reference
    with fitz.open(stream=raw,filetype="pdf") as d:verify_pages(word,d)
    return measure(raw)
def run(s,y,root):
    d=root/str(y);d.mkdir()
    old,raw,word,pdf,png=make(s,y,d)
    first=render(word,d,"baseline")
    pages,spaces=measure(first);before=snapshot(Document(BytesIO(word)));sig=body_signature(first)
    record={"subject":s,"year":y,"old_word_pages":pages,"flagged_nonfinal_pages":len(spaces),"pdf_unchanged":True}
    if not spaces:
        print("WORD_SELECTIVE_QA="+json.dumps({**record,"status":"PRESERVE","new_word_pages":pages}),flush=True);return
    options=[]
    for limit in (440,480,510,535):
        try:
            candidate,*_=compact(word,first,limit=limit)
            rendered=render(candidate,d,"measure"+str(limit))
            n,blank=check(candidate,rendered,sig,before)
            if n<=pages and sum(blank)<sum(spaces):options.append(((n,sum(blank),len(blank)),candidate,n,blank,"measure-"+str(limit)))
        except Exception as e:print("REJECT",s,y,limit,type(e).__name__,str(e)[:120],flush=True)
    for limit in (4,5,6,7,8):
        try:
            candidate=repack_rows(word,limit)
            rendered=render(candidate,d,"rows"+str(limit))
            n,blank=check(candidate,rendered,sig,before)
            if n<=pages and sum(blank)<sum(spaces):options.append(((n,sum(blank),len(blank)),candidate,n,blank,"rows-"+str(limit)))
        except Exception as e:print("REJECT",s,y,limit,type(e).__name__,str(e)[:120],flush=True)
    if options:
        _,best,n,blank,mode=min(options,key=lambda x:x[0])
        print("WORD_SELECTIVE_QA="+json.dumps({**record,"status":"COMPACT_VERIFIED","new_word_pages":n,"remaining_flagged_pages":len(blank),"mode":mode,"word_sha256":sha256(best).hexdigest()}),flush=True)
    else:print("WORD_SELECTIVE_QA="+json.dumps({**record,"status":"PRESERVE_NO_SAFE_IMPROVEMENT","new_word_pages":pages}),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SUBJECTS,required=True);a=p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        for y in (range(4,7) if a.subject=="sejarah" else range(2,7)):run(a.subject,y,Path(t))
if __name__=="__main__":main()
