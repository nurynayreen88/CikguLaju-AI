"""Stage 13 cover-only RPT pairs privately after exact body rendering checks."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from urllib.request import Request,urlopen
from urllib.parse import urlencode
import os,json,tempfile,subprocess,argparse
import fitz
from docx import Document
from tools.qa_rpt_cover_only_first_batch_20261201 import make,SUBJECTS
from web.rpt_kssr_unified_cover_candidate import word_image_part
AUD="cikgulaju-rpt-cover-only-13-20261201"
URL="https://soxakntcanbycjoygrcx.supabase.co/functions/v1/rpt-cover-only-13-20261201"
RELEASE="cover-only-13-20261201"
def digest(b):return sha256(b).hexdigest()
def token():
    endpoint=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    sep="&" if "?" in endpoint else "?"
    with urlopen(Request(endpoint+sep+urlencode({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}),timeout=15) as r:return json.load(r)["value"]
def render(word,root,tag):
    d=root/tag;d.mkdir()
    p=d/"rpt.docx";p.write_bytes(word)
    subprocess.run(["libreoffice","-env:UserInstallation="+(d/"profile").as_uri(),"--headless","--convert-to","pdf","--outdir",str(d),str(p)],check=True,timeout=180)
    return (d/"rpt.pdf").read_bytes()
def compare(a,b):
    with fitz.open(stream=a,filetype="pdf") as old,fitz.open(stream=b,filetype="pdf") as new:
        assert len(old)==len(new),"Word page count changed"
        for p,q in zip(list(old)[1:],list(new)[1:]):
            assert p.get_text()==q.get_text(),"Word body text changed"
            assert p.get_pixmap().samples==q.get_pixmap().samples,"Word rendering changed"
            assert [(l.get("uri"),l.get("from")) for l in p.get_links()]==[(l.get("uri"),l.get("from")) for l in q.get_links()]
        return len(new)
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SUBJECTS,required=True);a=p.parse_args();s=a.subject
    rows={}
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for y in (range(4,7) if s=="sejarah" else range(2,7)):
            d=root/str(y);d.mkdir()
            old,raw,word,pdf,png=make(s,y,d)
            pages=compare(render(old,d,"old"),render(word,d,"new"))
            entry={"source_sha256":digest(raw),"academic_status":"DRAF","cover_design":"centered-kssr-20261201","cover_image_sha256":digest(word_image_part(Document(BytesIO(word))).blob)}
            for fmt,blob in (("docx",word),("pdf",pdf)):
                name=f"{s}/tahun_{y}.{fmt}";sha=digest(blob)
                req=Request(URL,method="POST",data=blob,headers={"Authorization":"Bearer "+token(),"X-RPT-Object":name,"X-RPT-SHA256":sha,"Content-Type":"application/octet-stream"})
                with urlopen(req,timeout=60) as r:assert json.load(r)=={"verified":True,"sha256":sha,"bytes":len(blob)}
                entry[fmt]={"path":RELEASE+"/"+name,"sha256":sha,"bytes":len(blob)}
                print("PRIVATE_COVER_ONLY_VERIFIED",name,sha,len(blob),flush=True)
            print("WORD_BODY_RENDER_IDENTICAL",s,y,pages,flush=True)
            rows[f"{s}:{y}"]=entry
        print("COVER_ONLY_RELEASE_MANIFEST="+json.dumps({"status":"RELEASE_VERIFIED","year":2027,"groups":["A","B"],"release_id":RELEASE,"subject":s,"files":rows},sort_keys=True,separators=(",",":")),flush=True)
if __name__=="__main__":main()
