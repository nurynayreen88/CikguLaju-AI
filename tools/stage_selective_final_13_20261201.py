"""Release staging: keep the verified private PDFs byte-for-byte, regenerate only selected compact Word layouts."""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from urllib.request import Request,urlopen
from urllib.parse import urlencode
import os,json,tempfile,argparse
from docx import Document
import fitz
from tools.qa_rpt_cover_only_first_batch_20261201 import make,SUBJECTS
from tools.stage_cover_only_13_20261201 import render
from tools.qa_selective_word_13_20261201 import measure,check,body_signature
from tools.qa_rbt_approved_cover_pagination_20261201 import repack_rows
from tools.kssr_rpt_compact_measured_20261201 import compact,snapshot
from web.rpt_kssr_unified_cover_candidate import word_image_part
AUD="cikgulaju-selective-final-13-20261201"
URL="https://soxakntcanbycjoygrcx.supabase.co/functions/v1/rpt-selective-final-13-20261201"
RELEASE="selective-final-13-20261201"
MODES={"muzik":{2:("rows",5,8),3:("rows",5,8),4:("rows",5,8),5:("rows",5,8),6:("measure",510,9)},"sejarah":{4:("rows",5,9),5:("rows",5,9),6:("rows",5,9)},"psv":{2:("rows",4,12),3:("rows",4,12),4:("measure",535,13),5:("measure",535,12),6:("rows",4,12)}}
def digest(b):return sha256(b).hexdigest()
def token():
    endpoint=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    sep="&" if "?" in endpoint else "?"
    with urlopen(Request(endpoint+sep+urlencode({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}),timeout=15) as r:return json.load(r)["value"]
def request(name,blob=None):
    h={"Authorization":"Bearer "+token(),"X-RPT-Object":name}
    if blob is not None:h.update({"X-RPT-SHA256":digest(blob),"Content-Type":"application/octet-stream"})
    with urlopen(Request(URL,method="GET" if blob is None else "POST",data=blob,headers=h),timeout=60) as r:return r.read(10_000_001)
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SUBJECTS,required=True);a=p.parse_args();s=a.subject
    rows={}
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        for y,(mode,limit,expected) in MODES[s].items():
            d=root/str(y);d.mkdir();old,raw,word,_pdf,png=make(s,y,d)
            original=render(word,d,"old")
            before=snapshot(Document(BytesIO(word)));sig=body_signature(original)
            best=repack_rows(word,limit) if mode=="rows" else compact(word,original,limit=limit)[0]
            n,blank=check(best,render(best,d,"new"),sig,before)
            old_n,old_blank=measure(original);assert n==expected and n<old_n and sum(blank)<sum(old_blank)
            name=f"{s}/tahun_{y}.pdf";pdf=request(name)
            with fitz.open(stream=raw,filetype="pdf") as a,fitz.open(stream=pdf,filetype="pdf") as b:
                assert len(a)==len(b)
                for p,q in zip(list(a)[1:],list(b)[1:]):assert p.get_pixmap().samples==q.get_pixmap().samples and p.get_text()==q.get_text()
            e={"source_sha256":digest(raw),"academic_status":"DRAF","cover_design":"centered-kssr-20261201","cover_image_sha256":digest(word_image_part(Document(BytesIO(best))).blob)}
            for fmt,blob in (("docx",best),("pdf",pdf)):
                name=f"{s}/tahun_{y}.{fmt}"
                assert json.loads(request(name,blob))=={"verified":True,"sha256":digest(blob),"bytes":len(blob)}
                e[fmt]={"path":RELEASE+"/"+name,"sha256":digest(blob),"bytes":len(blob)}
                print("FINAL_SELECTIVE_VERIFIED",name,digest(blob),len(blob),flush=True)
            rows[f"{s}:{y}"]=e
        print("FINAL_SELECTIVE_MANIFEST="+json.dumps({"status":"RELEASE_VERIFIED","year":2027,"groups":["A","B"],"release_id":RELEASE,"subject":s,"files":rows},sort_keys=True,separators=(",",":")),flush=True)
if __name__=="__main__":main()
