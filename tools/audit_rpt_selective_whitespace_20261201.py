"""Read-only whitespace triage of current source PDFs. No layout/academic changes.
Reports non-final teaching pages with unusually large unused table area.
This is a shortlist, not an automatic instruction to reflow. Actual Word and
served overrides must be independently verified before choosing a release.
"""
from pathlib import Path
from hashlib import sha256
import json,re
import fitz
from web import rpt_2027_all_http as routes
from web import rpt_native_word_batch as native
from rpt_2027.matematik import sk_documents as math
ROOT=Path("rpt_2027")
def measure(path):
    with fitz.open(path) as pdf:
        pages=[]
        for p in list(pdf)[1:]:
            if p.number==len(pdf)-1:continue
            draws=[x["rect"] for x in p.get_drawings() if x["rect"].width>=p.rect.width*.08 and x["rect"].y0>20 and x["rect"].y1<p.rect.height-15]
            # Limit to table-like marks; manually review any flagged pages.
            if not draws:continue
            bottom=max(x.y1 for x in draws)
            available=p.rect.height-40
            unused=max(0,available-bottom)
            if unused>available*.25:
                pages.append({"page":p.number+1,"unused_bottom_pt":round(unused,1),"unused_fraction":round(unused/available,3)})
        return len(pdf),pages
def main():
    manifest=json.loads((ROOT/"web_2027_pdfs/manifest.json").read_text())
    records=[]
    for key,source in sorted(manifest["files"].items()):
        s,y=key.split(":");y=int(y);path=ROOT/"web_2027_pdfs"/source["path"];expected=source["sha256"]
        if s=="rbt":continue # separate approved release
        if s=="english":
            path,expected=routes._integrated_english_file(s,y,ROOT)
        elif s=="matematik" and y in math.DIGESTS:
            path=math.document_path(y,root=ROOT/"matematik");expected=math.DIGESTS[y]
        elif s=="sains" and y in native.APPROVED_SCIENCE_PINS:
            path=routes._approved_sk_science_file(s,y,ROOT);expected=native.APPROVED_SCIENCE_PINS[y]
        if path is None or not path.is_file() or sha256(path.read_bytes()).hexdigest()!=expected:
            records.append({"key":key,"status":"SOURCE_CHECK_REQUIRED"});continue
        n,flags=measure(path)
        records.append({"key":key,"source_sha256":expected,"pages":n,"flagged_pages":flags,"status":"VISUAL_REVIEW" if flags else "PRESERVE_BODY_CANDIDATE"})
    assert len(records)==53
    for row in records:print("SELECTIVE_RPT_AUDIT="+json.dumps(row,separators=(",",":")),flush=True)
    from collections import Counter
    print("SELECTIVE_RPT_SUMMARY="+json.dumps(dict(Counter(x["status"] for x in records))),flush=True)
if __name__=="__main__":main()
