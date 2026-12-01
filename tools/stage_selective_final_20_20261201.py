"""Stage final checked RPT pairs into a new private prefix, never publish.
Gateway authorizes GitHub OIDC for this isolated staging workflow only.
"""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from urllib.request import Request,urlopen
from urllib.parse import urlencode
import os,json,tempfile,argparse
from docx import Document
from tools.qa_final20_geometry_20261201 import run,SCOPE
from web.rpt_kssr_unified_cover_candidate import word_image_part
AUD="cikgulaju-selective-final-20-20261201"
URL="https://soxakntcanbycjoygrcx.supabase.co/functions/v1/rpt-selective-final-20-20261201"
RELEASE="selective-final-20-20261201"
def digest(b):return sha256(b).hexdigest()
def token():
    endpoint=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    sep="&" if "?" in endpoint else "?"
    with urlopen(Request(endpoint+sep+urlencode({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}),timeout=15) as r:return json.load(r)["value"]
def upload(name,blob):
    h={"Authorization":"Bearer "+token(),"X-RPT-Object":name,"X-RPT-SHA256":digest(blob),"Content-Type":"application/octet-stream"}
    with urlopen(Request(URL,method="POST",data=blob,headers=h),timeout=60) as r:
        assert json.load(r)=={"verified":True,"sha256":digest(blob),"bytes":len(blob)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=SCOPE,required=True);a=p.parse_args();s=a.subject
    audit=json.loads(Path("rpt_2027/selective_next20_audit_20261201.json").read_text())
    rows={}
    with tempfile.TemporaryDirectory() as t:
        for row in audit["records"]:
            if row["subject"]!=s:continue
            y=row["year"]
            best,pdf,raw,png=run(row,Path(t))
            e={"source_sha256":digest(raw),"academic_status":"DRAF","cover_design":"centered-kssr-20261201","cover_image_sha256":digest(word_image_part(Document(BytesIO(best))).blob)}
            for fmt,blob in (("docx",best),("pdf",pdf)):
                name=f"{s}/tahun_{y}.{fmt}";upload(name,blob)
                e[fmt]={"path":RELEASE+"/"+name,"sha256":digest(blob),"bytes":len(blob)}
                print("FINAL20_PRIVATE_VERIFIED",name,digest(blob),len(blob),flush=True)
            rows[f"{s}:{y}"]=e
    print("FINAL20_PRIVATE_MANIFEST="+json.dumps({"status":"HOLD_VISUAL_REVIEW","year":2027,"groups":["A","B"],"release_id":RELEASE,"subject":s,"files":rows},sort_keys=True,separators=(",",":")),flush=True)
if __name__=="__main__":main()
