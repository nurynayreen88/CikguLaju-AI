/** Disposable Android phone pilot. This process cannot connect to checkout data. */
import {createServer} from 'node:http';
import {Readable} from 'node:stream';
import {createHash,randomBytes,timingSafeEqual} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {buildPushPayload} from '@block65/webcrypto-web-push';
import {makeAdminApp} from './admin-app.mjs';
import {makeAdminPush,clientPush} from './admin-push.mjs';
const hash=s=>createHash('sha256').update(s).digest();
const configured=process.env.CL_PILOT_INVITE_DIGEST??'';
const expiry=Number(process.env.CL_PILOT_EXPIRES_AT);
const origin=new URL(process.env.RENDER_EXTERNAL_URL||process.env.CL_PILOT_ORIGIN||'https://local-fixture.example.test').origin;
const db=new DatabaseSync(':memory:');
db.exec(readFileSync(new URL('./admin-push.sql',import.meta.url),'utf8'));
db.exec("CREATE TABLE transisi_order_effective(receipt_mime TEXT,paid_at INTEGER); CREATE TABLE bright_minds_order_effective(receipt_mime TEXT,paid_at INTEGER)");
const DB={
 prepare(q){const a=db.prepare(q);const bound=(...args)=>({
   execute:()=>({meta:{changes:Number(a.run(...args).changes)}}),
   async all(){return {results:a.all(...args)}},
   async run(){return this.execute();}
 });return {...bound(),bind:bound};},
 async batch(statements){db.exec('BEGIN IMMEDIATE');try{const r=statements.map(s=>s.execute());db.exec('COMMIT');return r;}catch(e){db.exec('ROLLBACK');throw e;}}
};
const s=crypto.subtle;
const keys=await s.generateKey({name:'ECDSA',namedCurve:'P-256'},true,['sign','verify']);
const env={
 DB,CL_ADMIN_PUSH_ENABLED:'1',CL_ADMIN_PUSH_PILOT:'1',
 CL_ADMIN_VAPID_PUBLIC:Buffer.from(await s.exportKey('raw',keys.publicKey)).toString('base64url'),
 CL_ADMIN_VAPID_PRIVATE:(await s.exportKey('jwk',keys.privateKey)).d
};
let sessionHash=null, redeemed=false, totalTests=0;
const live=()=>/^[a-f0-9]{64}$/.test(configured)&&Number.isSafeInteger(expiry)&&Date.now()<expiry;
const admin=req=>{
 if(!live()||!sessionHash)return false;
 const m=(req.headers.get('Cookie')??'').match(/(?:^|;\s*)__Host-clpilot=([a-f0-9]{64})(?:;|$)/);
 return Boolean(m&&timingSafeEqual(hash(m[1]),sessionHash));
};
const push=makeAdminPush({isAdmin:admin,allowedOrigin:()=>origin,payload:buildPushPayload});
const app=makeAdminApp({isAdmin:admin,allowedOrigin:()=>origin,icons:JSON.parse(readFileSync(new URL('./icons.json',import.meta.url),'utf8')),pushUI:clientPush});
function res(body,status=200,headers={}){
 return new Response(body,{status,headers:{'content-type':'text/plain; charset=utf-8','cache-control':'private, no-store','x-robots-tag':'noindex, nofollow','x-content-type-options':'nosniff','referrer-policy':'same-origin',...headers}});
}
function home(){
 const nonce=randomBytes(16).toString('hex');
 const html=`<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ujian telefon CikguLaju</title><style nonce="${nonce}">body{font:17px system-ui;color:#192547;background:#f5f5fa;margin:32px auto;padding:0 20px;max-width:560px}h1{line-height:1.1}button{background:#192547;color:#fff;border:none;padding:15px;border-radius:12px;font:inherit}</style><main><h1>Ujian notifikasi CikguLaju</h1><p>Ini versi ujian peribadi. Tiada pesanan, pembayaran atau resit sebenar.</p><p id="msg" role="status">Buka pautan ujian yang diberi untuk meneruskan.</p><button id="activate" disabled>Buka panel ujian</button></main><script nonce="${nonce}">
 let token=location.hash.slice(1);history.replaceState(null,'',location.pathname);
 const msg=document.querySelector('#msg'),b=document.querySelector('#activate');
 if(/^[a-f0-9]{64}$/.test(token)){b.disabled=false;msg.textContent='Tekan butang untuk mula.'}
 b.onclick=async()=>{b.disabled=true;try{const r=await fetch('/pilot-session',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'text/plain'},body:token});if(!r.ok)throw Error();token='';location.replace('/admin-app/')}catch{msg.textContent='Pautan ujian sudah digunakan, luput atau tidak sah.'}};
 </script></html>`;
 return res(html,200,{'content-type':'text/html; charset=utf-8','content-security-policy':`default-src 'none'; script-src 'nonce-${nonce}'; style-src 'nonce-${nonce}'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'`});
}
async function handle(req,ctx){
 const u=new URL(req.url);
 if(u.origin!==origin||u.search)return res('',404);
 if(u.pathname==='/healthz'&&req.method==='GET')return res('ok');
 if(!live())return res('Ujian tidak aktif atau pautan sudah luput.',410);
 if(u.pathname==='/'&&req.method==='GET')return admin(req)?res('',303,{Location:'/admin-app/'}):home();
 if(u.pathname==='/pilot-session'){
  if(req.method!=='POST'||req.headers.get('Origin')!==origin||req.headers.get('Sec-Fetch-Site')!=='same-origin'||req.headers.get('content-type')!=='text/plain')return res('',403);
  const rd=req.body?.getReader();if(!rd)return res('',400);let b='',n=0;
  while(true){const q=await rd.read();if(q.done)break;n+=q.value.byteLength;if(n>64){await rd.cancel();return res('',400);}b+=Buffer.from(q.value).toString('utf8');}
  if(redeemed||!/^[a-f0-9]{64}$/.test(b)||!timingSafeEqual(hash(b),Buffer.from(configured,'hex')))return res('',403);
  const token=randomBytes(32).toString('hex');sessionHash=hash(token);redeemed=true;
  return res(null,204,{'Set-Cookie':'__Host-clpilot='+token+'; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age='+Math.max(1,Math.floor((expiry-Date.now())/1000))});
 }
 if(u.pathname==='/pilot-fixture'&&req.method==='GET'&&admin(req))return res('Ini panel ujian; tiada transaksi sebenar.',200);
 if(u.pathname==='/admin-app/push-test'&&req.method==='POST'&&totalTests>=3)return res('',429);
 const out=await push.route(req,env,ctx);
 if(out){if(u.pathname==='/admin-app/push-test'&&out.status===202)totalTests++;return out;}
 if((u.pathname==='/admin-app/'||u.pathname==='/admin-app')&&!admin(req)&&req.method==='GET')return res('',303,{Location:'/'});
 const a=await app(req,env);
 if(a?.ok&&a.headers.get('content-type')?.startsWith('text/html')){
  const h=(await a.text()).replaceAll('href="/transisi/admin"','href="/pilot-fixture"').replaceAll('href="/bright-minds/admin"','href="/pilot-fixture"').replaceAll('Buka semakan bayaran','Paparan contoh').replace('<h1>Semakan bayaran</h1>','<h1>Ujian telefon</h1>').replace('Semak resit Transisi dan Bright Minds dari satu tempat.','Versi ujian peribadi. Tiada resit, pelanggan atau bayaran sebenar.');
  return new Response(h,{headers:a.headers,status:a.status});
 }
 return a??res('',404);
}
// Bounded retry within the process; if the free instance restarts, staging data is discarded.
setInterval(()=>{if(live())push.drain(env).catch(()=>{});},60000).unref();
const server=createServer(async(req,reply)=>{
 const ctx={waitUntil(p){Promise.resolve(p).catch(()=>{});}};
 try{
  if(req.url?.includes('//')||!req.url?.startsWith('/')){reply.writeHead(400);reply.end();return;}
  const method=req.method||'GET';
  const request=new Request(origin+req.url,{method,headers:req.headers,...(['GET','HEAD'].includes(method)?{}:{body:Readable.toWeb(req),duplex:'half'})});
  const out=await handle(request,ctx);
  reply.writeHead(out.status,Object.fromEntries(out.headers));if(!out.body){reply.end();return;}
  Readable.fromWeb(out.body).pipe(reply);
 }catch{if(!reply.headersSent)reply.writeHead(500,{'Cache-Control':'no-store'});reply.end();}
});
server.listen(Number(process.env.PORT??10000),'0.0.0.0');
