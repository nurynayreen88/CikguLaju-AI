"""Compose the read-only admin app from the exact current Worker export."""
import argparse, hashlib, json, subprocess
from pathlib import Path

BASE_SHA="97ab0e407b269286f5e93e32490ed4f52e12ad0bc105d9a2b536a1cf2a9b7ad6"
HERE=Path(__file__).resolve().parent
PREFIX='export default {async fetch(req,env,ctx){const url=new URL(req.url);const path=url.pathname;'
HOOK='if(path==="/admin-app"||path.startsWith("/admin-app/"))return __clAdminApp20261222(req,env);'
BOUNDARY="\n/* CIKGULAJU_ADMIN_APP_ADDITIVE_20261222 */\n"

def build(source:bytes)->bytes:
    if hashlib.sha256(source).hexdigest()!=BASE_SHA:
        raise ValueError("Worker version changed; review and pin the new active version first")
    s=source.decode("utf-8")
    if s.count(PREFIX)!=1 or BOUNDARY in s or HOOK in s:
        raise ValueError("Unexpected production router")
    module=(HERE/"admin-app.mjs").read_text(encoding="utf-8")
    if module.count("export const makeAdminApp=")!=1: raise ValueError("Unexpected module export")
    icons=json.dumps(json.loads((HERE/"icons.json").read_text()),separators=(",",":"))
    addition="const __clAdminApp20261222=(()=>{\n"+module.replace("export const makeAdminApp=","const makeAdminApp=",1)+"\nreturn makeAdminApp({isAdmin:admin,allowedOrigin:publicUrl,icons:"+icons+"});\n})();\n"
    out=s.replace(PREFIX,PREFIX+HOOK,1)+BOUNDARY+addition
    assert out.split(BOUNDARY,1)[0].replace(PREFIX+HOOK,PREFIX,1).encode("utf-8")==source
    return out.encode("utf-8")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("active_worker",type=Path);p.add_argument("output",type=Path);args=p.parse_args()
    b=build(args.active_worker.read_bytes())
    args.output.write_bytes(b)
    subprocess.run(["node","--check",str(args.output)],check=True)
    print(json.dumps({"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b)}))
