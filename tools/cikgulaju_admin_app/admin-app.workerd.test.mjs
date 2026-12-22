import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Miniflare} from 'miniflare';
const icons=readFileSync('icons.json','utf8');
const origin='https://admin-fixture.example.test';
const webpush=readFileSync('admin-push.mjs','utf8');
const app=readFileSync('admin-app.mjs','utf8');
const fixture=`
import {makeAdminPush,clientPush} from './admin-push.mjs';
import {makeAdminApp} from './admin-app.mjs';
let time=2000000;
const admin=r=>r.headers.get('Authorization')==='Basic fixture';
const origin=()=>'${origin}';
const push=makeAdminPush({isAdmin:admin,allowedOrigin:origin,clock:()=>time,
 payload:async (event,subscription)=>({method:'POST',body:JSON.stringify({event,subscription})}),
 deliver:async (url,init)=>{const p=JSON.parse(init.body);testLog.push({url,product:p.event.data.product});return new Response(null,{status:201});}});
const app=makeAdminApp({isAdmin:admin,allowedOrigin:origin,icons:${icons},pushUI:clientPush});
const testLog=[];
export default {async fetch(r,env){
 const p=new URL(r.url).pathname;
 if(p==='/__fixture_drain'&&admin(r)){time+=13000;await push.drain(env);return Response.json(testLog);}
 return await push.route(r,env)||await app(r,env)||new Response(null,{status:404});
}};
`;
const b64=n=>Buffer.alloc(n,65).toString('base64url');
test('isolated Cloudflare runtime and D1: authorize, register, queue, tap route and unsubscribe',async()=>{
 const mf=new Miniflare({modules:[
  {type:'ESModule',path:'worker.mjs',contents:fixture},
  {type:'ESModule',path:'admin-app.mjs',contents:app},
  {type:'ESModule',path:'admin-push.mjs',contents:webpush}
 ],compatibilityDate:'2026-03-17',d1Databases:{DB:'private-fixture-only'},bindings:{
  CL_ADMIN_PUSH_ENABLED:'1',CL_ADMIN_PUSH_PILOT:'1',CL_ADMIN_VAPID_PUBLIC:b64(65),CL_ADMIN_VAPID_PRIVATE:b64(32)
 }});
 try{
 const db=await mf.getD1Database('DB');
 const schema=readFileSync('admin-push.sql','utf8').split('\n').filter(x=>!x.startsWith('--')).join('\n').split(';').map(x=>x.trim()).filter(Boolean);
 await db.batch(schema.map(s=>db.prepare(s)));
 await db.batch(['CREATE TABLE transisi_order_effective(receipt_mime TEXT,paid_at INTEGER)','CREATE TABLE bright_minds_order_effective(receipt_mime TEXT,paid_at INTEGER)',"INSERT INTO transisi_order_effective VALUES ('image/png',NULL)"].map(q=>db.prepare(q)));
 const endpoint='https://fcm.googleapis.com/fcm/send/'+'Fixture'.repeat(12);
 const sub={endpoint,keys:{p256dh:b64(65),auth:b64(16)}};
 const headers={Authorization:'Basic fixture',Origin:origin,'Sec-Fetch-Site':'same-origin','Content-Type':'application/json'};
 const req=(path,opts)=>mf.dispatchFetch(origin+path,opts);
 assert.equal((await req('/admin-app/')).status,401);
 const home=await req('/admin-app/',{headers});assert.equal(home.status,200);assert.match(await home.text(),/Uji notifikasi telefon/);
 assert.deepEqual(await (await req('/admin-app/summary',{headers})).json(),{transisi:{pending:1,waiting:0},bright:{pending:0,waiting:0}});
 assert.equal((await req('/admin-app/push-device',{method:'POST',headers,body:JSON.stringify(sub)})).status,204);
 assert.equal((await req('/admin-app/push-test',{method:'POST',headers,body:JSON.stringify({endpoint})})).status,202);
 assert.deepEqual(await (await req('/__fixture_drain',{headers})).json(),[{url:endpoint,product:'pilot'}]);
 assert.equal((await req('/admin-app/push-device',{method:'DELETE',headers,body:JSON.stringify({endpoint})})).status,204);
 const sw=await (await req('/admin-app/sw.js')).text();assert.match(sw,/notificationclick/);assert.match(sw,/new URL\('\/admin-app\/'/);
 }finally{await mf.dispose()}
});
