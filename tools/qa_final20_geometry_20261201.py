"""Final read-only layout gate for the 20 audited RPT candidates.
Do not upload or activate. Preserve original PDF teaching pages whenever
the recorded candidate does not improve PDF whitespace.
"""
from pathlib import Path
from io import BytesIO
from collections import Counter
from hashlib import sha256
import argparse,json,re,tempfile
import fitz
from docx import Document
from tools.qa_rpt_cover_only_first_batch_20261201 import make
from tools.stage_cover_only_13_20261201 import render
from tools.qa_selective_word_13_20261201 import measure,check,body_signature
from tools.kssr_rpt_compact_measured_20261201 import compact,snapshot
from tools import build_kssr_rpt_merged_week_batch_20261126 as source
from web.rpt_kssr_unified_cover_candidate import word_image_part
SCOPE=("bahasa_melayu","matematik","pendidikan_moral","pjpk","sains")
def digest(b):return sha256(b).hexdigest()
def exact_signature(raw):
    with fitz.open(stream=raw,filetype="pdf") as d:
        ids=[(m[1] or "",int(m[2])) for p in list(d)[1:] for m in re.finditer(r"(?m)^(?:(PJ|PK) )?(?:PdP|Lesson) (\d{3})\s*$",p.get_text())]
        links=Counter(l["uri"] for p in list(d)[1:] for l in p.get_links() if l["kind"]==fitz.LINK_URI)
        return ids,links
def print_geometry(raw):
    flags=[]
    with fitz.open(stream=raw,filetype="pdf") as d:
        for p in list(d)[1:]:
            assert p.get_text().strip(),("empty page",p.number+1)
            assert abs(p.rect.width-841.89)<2 and abs(p.rect.height-595.28)<2
            spans=[s for b in p.get_text("dict")["blocks"] for l in b.get("lines",[]) for s in l["spans"] if s["text"].strip()]
            for s in spans:
                x0,y0,x1,y1=s["bbox"]
                assert x0>=0 and y0>=0 and x1<=p.rect.width+0.1 and y1<=p.rect.height+0.1,("span outside page",p.number+1)
            draws=[x["rect"] for x in p.get_drawings() if x["rect"].width>=p.rect.width*.08 and x["rect"].y0>20 and x["rect"].y1<p.rect.height-15]
            if draws and p.number<len(d)-1:
                bottom=max(r.y1 for r in draws)
                unused=max(0,p.rect.height-40-bottom)
                if unused>(p.rect.height-40)*.25:flags.append({"page":p.number+1,"unused_pt":round(unused,1)})
    return flags
def run(row,root):
    s,y=row["subject"],row["year"];d=root/str(y);d.mkdir()
    old,raw,word,cover_pdf,png=make(s,y,d)
    first=render(word,d,"baseline")
    best=compact(word,first,limit=row["limit"])[0]
    rendered=render(best,d,"selected")
    n,flags=check(best,rendered,body_signature(first),snapshot(Document(BytesIO(word))))
    assert n==row["candidate_word_pages"] and len(flags)==row["candidate_flags"]
    manifest=json.loads((source.ROOT/"manifest.json").read_text())
    lock=json.loads((source.ROOT/"original_cover_layout_verified.json").read_text())
    _,_,_,expected_ids,expected_links,_=source.build_word(s,y,manifest,lock)
    assert len(expected_ids)==row["lesson_count"]
    assert exact_signature(rendered)==(expected_ids,Counter(expected_links)), "PJ/PK or lesson order or links changed"
    assert digest(word_image_part(Document(BytesIO(best))).blob)==digest(png)
    if row["pdf_candidate_improvement"]:
        with fitz.open(stream=cover_pdf,filetype="pdf") as front,fitz.open(stream=rendered,filetype="pdf") as body,fitz.open() as final:
            final.insert_pdf(front,from_page=0,to_page=0)
            final.insert_pdf(body,from_page=1)
            pdf=final.tobytes(garbage=4,deflate=True)
        assert exact_signature(pdf)==(expected_ids,Counter(expected_links))
        p,blank=measure(pdf)
        assert p<=row["source_pdf_pages"] and len(blank)<row["source_pdf_flags"]
        pdf_flags=print_geometry(pdf)
    else:
        pdf=cover_pdf
        with fitz.open(stream=raw,filetype="pdf") as a,fitz.open(stream=pdf,filetype="pdf") as b:
            assert len(a)==len(b)
            for p,q in zip(list(a)[1:],list(b)[1:]):
                assert p.get_text()==q.get_text() and p.get_pixmap().samples==q.get_pixmap().samples
                assert [(l.get("uri"),l.get("from")) for l in p.get_links()]==[(l.get("uri"),l.get("from")) for l in q.get_links()]
        pdf_flags=None
    print("FINAL20_GEOMETRY="+json.dumps({"subject":s,"year":y,"lessons":len(expected_ids),"word_pages":n,"word_residual":print_geometry(rendered),"pdf_pages":len(fitz.open(stream=pdf,filetype="pdf")),"pdf_reflow":row["pdf_candidate_improvement"],"pdf_residual":pdf_flags,"source_sha256":digest(raw),"word_sha256":digest(best),"pdf_sha256":digest(pdf),"status":"MACHINE_VERIFIED_HOLD_VISUAL"}),flush=True)
    return best,pdf,raw,png

def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SCOPE,required=True);a=p.parse_args()
    audit=json.loads(Path("rpt_2027/selective_next20_audit_20261201.json").read_text())
    with tempfile.TemporaryDirectory() as t:
        for row in audit["records"]:
            if row["subject"]==a.subject:run(row,Path(t))
if __name__=="__main__":main()
