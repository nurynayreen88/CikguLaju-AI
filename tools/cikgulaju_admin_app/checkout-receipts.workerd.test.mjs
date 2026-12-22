import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import {Miniflare} from 'miniflare';
const host='https://checkout-fixture.example.test';
// Match verified integration anchors; this is a synthetic checkout, not the Cloudflare live source.
const checkout=`
const admin=req=>req.headers.get('Authorization')==='Basic fixture';
const publicUrl=()=>'${host}';
const reply=(m,s)=>new Response(m,{status:s});
const fail=m=>reply(m,409);
const __cikguTransisiOriginal5f01aa18={async fetch(req,env,ctx) {
 if(req.method!=='POST')return reply('Checkout fixture',200);
 if(req.headers.get('x-fixture-valid')!=='1')return reply('Resit tidak sah',400);
 const result=await env.DB.prepare("UPDATE transisi_order_effective SET receipt_mime='image/png' WHERE id=1 AND receipt_mime IS NULL").run();
 if(!result.meta.changes) return reply('Resit sudah diterima.',409);
 return reply('Resit disimpan',200);
}};
function makeBright(){
return {async fetch(req,env){
 if(req.method!=='POST')return reply('Checkout fixture',200);
 if(req.headers.get('x-fixture-valid')!=='1')return reply('Resit tidak sah',400);
 const updated=await env.DB.prepare("UPDATE bright_minds_order_effective SET receipt_mime='image/png' WHERE id=1 AND receipt_mime IS NULL").run();
 if(updated.meta?.changes!==1)return fail('Resit sudah berubah. Muat semula pesanan.');
 return reply('Resit disimpan',200);
}}}
const __cikguBrightFinal5f01aa18=makeBright();
export default {async fetch(req,env,ctx){const url=new URL(req.url);const path=url.pathname;return (path==="/bright-minds"||path.startsWith("/bright-minds/"))?__cikguBrightFinal5f01aa18.fetch(req,env,ctx):__cikguTransisiOriginal5f01aa18.fetch(req,env,ctx);}};
`;
const b64=n=>Buffer.alloc(n,65).toString('base64url');
test('composed Worker: both valid new receipts notify; views, invalid uploads and repeats do not',async()=>{
 const tmp=mkdtempSync(join(tmpdir(),'cl-receipt-fixture-'));
 let sandbox;
 try{
  writeFileSync(join(tmp,'checkout-fixture.mjs'),checkout);
  const code=execFileSync('python',['-c',`import sys, hashlib
from pathlib import Path
from importlib.machinery import SourceFileLoader
p=SourceFileLoader("compose","build-push-candidate.py").load_module()
s=Path(sys.argv[1]).read_bytes()
p.base.BASE_SHA=hashlib.sha256(s).hexdigest()
sys.stdout.buffer.write(p.build(s))
`,join(tmp,'checkout-fixture.mjs')],{encoding:'utf8'});
  assert.match(code,/async scheduled/);
  // Replace network delivery with a capturing module: no outbound requests.
  const prepared=code.replace("from '@block65/webcrypto-web-push'","from './transport-fixture.mjs'").replace('payload:__clBuildPushPayload20261222','payload:__clBuildPushPayload20261222, deliver:__clCaptureFixture');
  const spy=`
   export const buildPushPayload=async event=>({body:JSON.stringify(event.data)});
   export async function capture(_endpoint,init){globalThis._captured.push(JSON.parse(init.body));return new Response(null,{status:201});}
  `;
  const harness=`import worker from './checkout.mjs';
globalThis._captured=[];
export default {async fetch(req,env,ctx){
 if(new URL(req.url).pathname==='/__fixture_log')return Response.json(globalThis._captured);
 const jobs=[];
 const response=await worker.fetch(req,env,{waitUntil:job=>jobs.push(job)});
 await Promise.all(jobs);
 return response;
}};`;
  sandbox=new Miniflare({modules:[
   {type:'ESModule',path:'fixture.mjs',contents:harness},
   {type:'ESModule',path:'checkout.mjs',contents:"import {capture as __clCaptureFixture} from './transport-fixture.mjs';\n"+prepared},
   {type:'ESModule',path:'transport-fixture.mjs',contents:spy}
  ],compatibilityDate:'2026-03-17',d1Databases:{DB:'synthetic-checkout-db'},bindings:{
   CL_ADMIN_PUSH_ENABLED:'1',CL_ADMIN_PUSH_PILOT:'0',CL_ADMIN_VAPID_PUBLIC:b64(65),CL_ADMIN_VAPID_PRIVATE:b64(32)
  }});
  const database=await sandbox.getD1Database('DB');
  const ddl=readFileSync('admin-push.sql','utf8').split('\n').filter(x=>!x.startsWith('--')).join('\n').split(';').map(x=>x.trim()).filter(Boolean);
  for(const tbl of ['transisi_order_effective','bright_minds_order_effective']){
   ddl.push('CREATE TABLE '+tbl+' (id INTEGER PRIMARY KEY, receipt_mime TEXT, paid_at INTEGER)');
   ddl.push('INSERT INTO '+tbl+' VALUES (1,NULL,NULL)');
  }
  await database.batch(ddl.map(s=>database.prepare(s)));
  const call=(path,options)=>sandbox.dispatchFetch(host+path,options);
  const admin={Authorization:'Basic fixture',Origin:host,'Sec-Fetch-Site':'same-origin','Content-Type':'application/json'};
  const sub={endpoint:'https://fcm.googleapis.com/fcm/send/'+'Fixture'.repeat(12),keys:{p256dh:b64(65),auth:b64(16)}};
  assert.equal((await call('/admin-app/push-device',{method:'POST',headers:admin,body:JSON.stringify(sub)})).status,204);
  for(const base of ['/transisi','/bright-minds']){
   assert.equal((await call(base)).status,200);
   assert.equal((await call(base+'/receipt',{method:'POST'})).status,400);
  }
  const log=async()=>(await call('/__fixture_log')).json();
  assert.deepEqual(await log(),[]);
  for(const [i,base] of ['/transisi','/bright-minds'].entries()){
   const upload={method:'POST',headers:{'x-fixture-valid':'1'}};
   assert.equal((await call(base+'/receipt',upload)).status,200);
   assert.equal((await call(base+'/receipt',upload)).status,409);
   const sent=await log();
   assert.equal(sent.length,i+1);
   assert.equal(sent[i].product,i?'bright':'transisi');
   assert.deepEqual(Object.keys(sent[i]).sort(),['product','tag']);
  }
  const summary=await (await call('/admin-app/summary',{headers:admin})).json();
  assert.deepEqual(summary,{transisi:{pending:1,waiting:0},bright:{pending:1,waiting:0}});
  assert.equal((await database.prepare('SELECT COUNT(*) AS n FROM cl_admin_push_queue_v1').first()).n,0);
 }finally{
  if(sandbox)await sandbox.dispose();
  rmSync(tmp,{recursive:true,force:true});
 }
});
