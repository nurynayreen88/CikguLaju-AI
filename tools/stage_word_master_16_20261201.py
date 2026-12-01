"""Direct PDF from exact, already staged Word master. No production activation."""
import argparse,json,os,tempfile
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from docx import Document
import fitz
from tools.stage_cover_only_13_20261201 import render
from tools.qa_final20_geometry_20261201 import exact_signature,print_geometry
from tools.rpt_kssr_physical_pages import verify_pages
from web.rpt_kssr_unified_cover_candidate import word_image_part
SCOPE=("rbt","muzik","psv","sejarah")
AUD="cikgulaju-word-master-16-20261201"
URL="https://soxakntcanbycjoygrcx.supabase.co/functions/v1/rpt-word-master-16-20261201"
RELEASE="word-master-16-20261201"
def digest(b):return sha256(b).hexdigest()
def token():
    u=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    with urlopen(Request(u+("&" if "?" in u else "?")+urlencode({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}),timeout=15) as r:return json.load(r)["value"]
def request(name,blob=None):
    h={"Authorization":"Bearer "+token(),"X-RPT-Object":name}
    if blob is not None:h.update({"X-RPT-SHA256":digest(blob),"Content-Type":"application/octet-stream"})
    with urlopen(Request(URL,method="GET" if blob is None else "POST",data=blob,headers=h),timeout=90) as r:return r.read(25_000_001)
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SCOPE,required=True);a=p.parse_args()
    masters=json.loads(Path("rpt_2027/word_master_16_live_input_20261201.json").read_text())["files"]
    rows={}
    with tempfile.TemporaryDirectory() as t:
        for k,e in masters.items():
            if not k.startswith(a.subject+":"):continue
            s,y=k.split(":");name=f"{s}/tahun_{y}";d=Path(t)/y;d.mkdir()
            word=request(name+".docx")
            assert digest(word)==e["docx"]["sha256"] and len(word)==e["docx"]["bytes"]
            assert digest(word_image_part(Document(BytesIO(word))).blob)==e["cover_image_sha256"]
            old_pdf=request(name+".pdf")
            assert digest(old_pdf)==e["pdf"]["sha256"] and len(old_pdf)==e["pdf"]["bytes"]
            pdf=render(word,d,"word_master")
            with fitz.open(stream=pdf,filetype="pdf") as f:
                verify_pages(word,f)
                assert f[0].get_images(),"Word cover missing"
                pages=len(f)
            ids,links=exact_signature(pdf)
            assert ids and (ids,links)==exact_signature(old_pdf),"Lesson order or links changed"
            print_geometry(pdf)
            new={**e,"pdf_derivation":"direct-word-render","master_docx_sha256":digest(word),"pages":pages}
            for fmt,blob in (("docx",word),("pdf",pdf)):
                assert json.loads(request(name+"."+fmt,blob))=={"verified":True,"sha256":digest(blob),"bytes":len(blob)}
                new[fmt]={"path":RELEASE+"/"+name+"."+fmt,"sha256":digest(blob),"bytes":len(blob)}
            rows[k]=new
            print("WORD_MASTER_PAIR="+json.dumps({"subject":s,"year":y,"pages":pages,"lessons":len(ids),"word_sha256":digest(word),"pdf_sha256":digest(pdf),"status":"PRIVATE_VERIFIED"}),flush=True)
    print("WORD_MASTER_MANIFEST="+json.dumps({"status":"HOLD_VISUAL_REVIEW","year":2027,"groups":["A","B"],"release_id":RELEASE,"subject":a.subject,"files":rows},sort_keys=True,separators=(",",":")),flush=True)
if __name__=="__main__":main()
