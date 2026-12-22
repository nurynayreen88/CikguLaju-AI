"""Stage Web Push integration against the pinned checkout; never deploy."""
from pathlib import Path
import hashlib, json, subprocess, argparse
from importlib.machinery import SourceFileLoader

HERE=Path(__file__).resolve().parent
base=SourceFileLoader("core_build",str(HERE/"build-worker-candidate.py")).load_module()

def change(src, before, after):
    if src.count(before)!=1: raise ValueError(f"Expected one exact source anchor: {before[:110]}")
    return src.replace(before,after,1)

def build(raw):
    s=base.build(raw).decode('utf-8')
    s=change(s,base.HOOK,'if(path==="/admin-app"||path.startsWith("/admin-app/")){const push=await __clAdminPush20261222.route(req,env,ctx);if(push)return push;return __clAdminApp20261222(req,env);}')
    s=change(s,'return {async fetch(req,env){','return {async fetch(req,env,ctx){')
    for line,product in [
      ("if(!result.meta.changes) return reply('Resit sudah diterima.',409);",'transisi'),
      ("if(updated.meta?.changes!==1)return fail('Resit sudah berubah. Muat semula pesanan.');",'bright')]:
       s=change(s,line,line+f"\n      __clQueueReceipt20261222(ctx,env,'{product}');")
    tail='return (path==="/bright-minds"||path.startsWith("/bright-minds/"))?__cikguBrightFinal5f01aa18.fetch(req,env,ctx):__cikguTransisiOriginal5f01aa18.fetch(req,env,ctx);}};'
    s=change(s,tail,tail[:-2]+",async scheduled(_controller,env,ctx){ctx.waitUntil(__clAdminPush20261222.drain(env).catch(()=>{}));}};")
    s=change(s,'return makeAdminApp({isAdmin:admin,allowedOrigin:publicUrl,icons:',
      'return makeAdminApp({isAdmin:admin,allowedOrigin:publicUrl,pushUI:__clAdminPushClient20261222,icons:')
    module=(HERE/'admin-push.mjs').read_text().replace("export const clientPush=","const clientPush=",1).replace("export function makeAdminPush(","function makeAdminPush(",1)
    code="""import {buildPushPayload as __clBuildPushPayload20261222} from '@block65/webcrypto-web-push';
const [__clAdminPush20261222,__clAdminPushClient20261222]=(()=>{
"""+module+"""
return [makeAdminPush({isAdmin:(...args)=>admin(...args),allowedOrigin:(...args)=>publicUrl(...args),payload:__clBuildPushPayload20261222}),clientPush];
})();
function __clQueueReceipt20261222(ctx,env,product){
  try{ctx?.waitUntil(__clAdminPush20261222.queue(env,product).then(()=>__clAdminPush20261222.drain(env)).catch(()=>{}));}catch{}
}
"""
    return (code+s).encode('utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('active_worker',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    b=build(a.active_worker.read_bytes());a.output.write_bytes(b)
    subprocess.run(['node','--check',str(a.output)],check=True)
    print(json.dumps({'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)}))
