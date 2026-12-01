"""Second pass for seven Word documents with the most residual whitespace.
Use the already accepted candidate as the floor. Never force a page reduction.
No production writes.
"""
from pathlib import Path
from io import BytesIO
import argparse,json,tempfile
from docx import Document
from tools.qa_rpt_cover_only_first_batch_20261201 import make
from tools.stage_cover_only_13_20261201 import render
from tools.qa_selective_word_13_20261201 import check,body_signature
from tools.qa_final20_geometry_20261201 import exact_signature,print_geometry
from tools.kssr_rpt_compact_measured_20261201 import compact,snapshot
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=("matematik","pendidikan_moral"),required=True);a=p.parse_args()
    records=json.loads(Path("rpt_2027/selective_next20_audit_20261201.json").read_text())["records"]
    with tempfile.TemporaryDirectory() as temp:
        for row in records:
            if row["subject"]!=a.subject:continue
            s,y=row["subject"],row["year"];d=Path(temp)/str(y);d.mkdir()
            _,raw,word,pdf,png=make(s,y,d)
            original=render(word,d,"base");sig=body_signature(original);exact=exact_signature(original)
            snap=snapshot(Document(BytesIO(word)))
            selected=compact(word,original,limit=row["limit"])[0];printed=render(selected,d,"accepted")
            n,flags=check(selected,printed,sig,snap)
            assert n==row["candidate_word_pages"] and len(flags)==row["candidate_flags"]
            best=(n,len(flags),sum(flags),row["limit"]); baseline=best
            for limit in (540,545,550,555,565,575,590,605):
                try:
                    w=compact(word,original,limit=limit)[0];p=render(w,d,"trial"+str(limit))
                    count,remaining=check(w,p,sig,snap)
                    assert exact_signature(p)==exact
                    print_geometry(p)
                    score=(count,len(remaining),sum(remaining),limit)
                    if count<=baseline[0] and len(remaining)<=baseline[1] and sum(remaining)<=baseline[2] and score<best:best=score
                except Exception as e:print("REJECT",s,y,limit,str(e)[:120],flush=True)
            print("RESIDUAL7="+json.dumps({"subject":s,"year":y,"baseline":baseline,"best":best,"improved":best[:3]<baseline[:3],"status":"HOLD_VISUAL"}),flush=True)
if __name__=="__main__":main()
