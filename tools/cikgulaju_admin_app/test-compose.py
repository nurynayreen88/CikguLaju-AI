"""Verify the patcher and syntax using anchors captured from the active router."""
from pathlib import Path
from importlib.machinery import SourceFileLoader
import hashlib, subprocess, tempfile
p=SourceFileLoader("push_build","build-push-candidate.py").load_module()
source="""const admin=()=>true;const publicUrl=()=>null;
function first(){return {async fetch(req,env,ctx) {
 if(!result.meta.changes) return reply('Resit sudah diterima.',409);
}}}
function second(){return {async fetch(req,env){
 if(updated.meta?.changes!==1)return fail('Resit sudah berubah. Muat semula pesanan.');
}}}
export default {async fetch(req,env,ctx){const url=new URL(req.url);const path=url.pathname;return (path==="/bright-minds"||path.startsWith("/bright-minds/"))?__cikguBrightFinal5f01aa18.fetch(req,env,ctx):__cikguTransisiOriginal5f01aa18.fetch(req,env,ctx);}};
""".encode()
p.base.BASE_SHA=hashlib.sha256(source).hexdigest()
with tempfile.TemporaryDirectory() as x:
 file=Path(x)/'candidate.mjs';file.write_bytes(p.build(source))
 subprocess.run(['node','--check',str(file)],check=True)
 assert file.read_text().count('__clQueueReceipt20261222(ctx,env,')==3
 print("assembled module syntax and both receipt hooks checked")
