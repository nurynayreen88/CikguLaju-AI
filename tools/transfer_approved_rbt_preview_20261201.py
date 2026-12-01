"""Save RBT review-only documents to private storage using a scoped OIDC gateway."""
import argparse,json,os,time
from pathlib import Path
from hashlib import sha256
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
AUD="cikgulaju-rbt-preview-20261201"
URL="https://soxakntcanbycjoygrcx.supabase.co/functions/v1/rpt-approved-rbt-preview-20261201"
def token():
    endpoint=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    sep="&" if "?" in endpoint else "?"
    with urlopen(Request(endpoint+sep+urlencode({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}),timeout=15) as r:return json.load(r)["value"]
def main():
    p=argparse.ArgumentParser();p.add_argument("--year",type=int,choices=(4,5,6),required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    names=[f"tahun_{a.year}.pdf"]+([f"tahun_{a.year}.docx"] if a.year!=5 else [])
    assert sorted(x.name for x in a.out.iterdir())==sorted(names)
    for name in names:
        blob=(a.out/name).read_bytes();digest=sha256(blob).hexdigest()
        for attempt in range(12):
            try:
                req=Request(URL,method="POST",data=blob,headers={"Authorization":"Bearer "+token(),"X-RPT-Object":name,"X-RPT-SHA256":digest,"Content-Type":"application/octet-stream"})
                with urlopen(req,timeout=45) as r:assert json.load(r)=={"verified":True,"sha256":digest,"bytes":len(blob)}
                break
            except HTTPError as e:
                if e.code not in (401,403,404,503) or attempt==11:raise RuntimeError(f"Private preview upload HTTP {e.code}") from None
                time.sleep(5)
        print("PRIVATE_RBT_PREVIEW_VERIFIED",name,digest,len(blob),flush=True)
if __name__=="__main__":main()
