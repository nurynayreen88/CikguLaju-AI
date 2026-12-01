"""Final five subjects: send only ten verified files per subject to a one-run OIDC-gated private gateway."""
import argparse,json,os,tempfile,time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError,URLError
from tools.stage_kssr_unified_private_20261201 import build,digest
AUD="cikgulaju-final-five-hold-20261201"
URL="https://soxakntcanbycjoygrcx.supabase.co/functions/v1/rpt-final-five-hold-20261201"
def token():
    endpoint=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    sep="&" if "?" in endpoint else "?"
    with urlopen(Request(endpoint+sep+urlencode({"audience":AUD}),headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}),timeout=15) as r:
        return json.load(r)["value"]
def main():
    p=argparse.ArgumentParser();p.add_argument("--subject",choices=("pjpk","psv","muzik","pendidikan_islam","bahasa_arab"),required=True);a=p.parse_args()
    subject=a.subject
    with tempfile.TemporaryDirectory() as temp:
        manifest,objects=build(Path(temp),f"pilot-{subject}-20261201",subject)
        assert manifest["status"]=="HOLD" and set(manifest["files"])=={f"{subject}:{y}" for y in range(2,7)} and len(objects)==10
        for rel,path in sorted(objects.items()):
            blob=path.read_bytes()
            req=Request(URL,method="POST",data=blob,headers={"Authorization":"Bearer "+token(),"X-RPT-Object":rel,"X-RPT-SHA256":digest(blob),"Content-Type":"application/octet-stream"})
            try:
                with urlopen(req,timeout=60) as r:
                    result=json.load(r)
                    assert r.status==200 and result=={"verified":True,"sha256":digest(blob),"bytes":len(blob)}
            except HTTPError as e:
                raise RuntimeError(f"Private gateway rejected pilot object: HTTP {e.code}") from None
            print("PRIVATE HOLD VERIFIED",rel,digest(blob),len(blob),flush=True)
        print("SUBJECT_HOLD_MANIFEST="+json.dumps(manifest,sort_keys=True,separators=(",",":")),flush=True)
if __name__=="__main__":main()
