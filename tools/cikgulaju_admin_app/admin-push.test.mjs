import {test} from 'node:test';import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';import {DatabaseSync} from 'node:sqlite';
import {makeAdminPush} from './admin-push.mjs';
const origin='https://checkout.example.test', ep='https://fcm.googleapis.com/fcm/send/'+('example_'.repeat(12));
const v=n=>Buffer.alloc(n,65).toString('base64url');
function setup(){
 let now=1000000;const db=new DatabaseSync(':memory:');db.exec(readFileSync('./admin-push.sql','utf8'));
 const binding = {
   prepare(q) {
    const a=db.prepare(q);
    return {bind(...args) {
     return {async all(){return {results:a.all(...args)};}, async run(){return {meta:{changes:Number(a.run(...args).changes)}};} };
    }};
   },
   async batch(q){return await Promise.all(q.map(s=>s.run()));}
 };
 const env={DB:binding,CL_ADMIN_PUSH_ENABLED:'1',CL_ADMIN_VAPID_PUBLIC:v(65),CL_ADMIN_VAPID_PRIVATE:v(32)};
 const delivered=[];let response=201;
 const push=makeAdminPush({isAdmin:async r=>r.headers.get('Authorization')==='Basic fixture',allowedOrigin:()=>origin,clock:()=>now,payload:async ({data})=>({method:'POST',body:JSON.stringify(data)}),deliver:async (url,o)=>{delivered.push([url,JSON.parse(o.body),o.redirect]);return new Response(null,{status:response});}});
 const req=(p,method='GET',body,additional={})=>push.route(new Request(origin+p,{method,headers:{'content-type':'application/json',Authorization:'Basic fixture',Origin:origin,'Sec-Fetch-Site':'same-origin',...additional},...(body===undefined?{}:{body:JSON.stringify(body)})}),env);
 return {push,env,req,db,delivered,status:x=>{response=x},advance:ms=>{now+=ms}};
}
const subscription={endpoint:ep,keys:{p256dh:v(65),auth:v(16)}};
test('private VAPID value never returned: config only shares public value',async()=>{const f=setup();const r=await f.req('/admin-app/push-key');assert.deepEqual(await r.json(),{key:v(65)});assert.equal((await f.req('/admin-app/push-key','GET',undefined,{Authorization:''})).status,401);});
test('same-origin and existing admin auth required for enrollment',async()=>{const f=setup();assert.equal((await f.req('/admin-app/push-device','POST',subscription,{Origin:'https://other.example.test'})).status,403);assert.equal((await f.req('/admin-app/push-device','POST',subscription,{Authorization:''})).status,401);assert.equal((await f.req('/admin-app/push-device','POST',subscription)).status,204);});
test('reject unsupported or private endpoints',async()=>{const f=setup();for(const endpoint of ['https://127.0.0.1/','https://fcm.googleapis.com.other.test/fcm/send/'+('x'.repeat(30)),ep+'?token=x',ep.replace('https:','http:')])assert.equal((await f.req('/admin-app/push-device','POST',{...subscription,endpoint})).status,400);});
test('opt-in branch only, two sets, once each and no identity fields',async()=>{const f=setup();await f.push.queue(f.env,'transisi');await f.push.drain(f.env);assert.equal(f.delivered.length,0);await f.req('/admin-app/push-device','POST',subscription);await f.push.queue(f.env,'transisi');await f.push.queue(f.env,'bright');await f.push.queue(f.env,'not-a-product');await f.push.drain(f.env);await f.push.drain(f.env);assert.deepEqual(f.delivered.map(x=>x[1].product).sort(),['bright','transisi']);for(const [url,body,redirect] of f.delivered){assert.equal(url,ep);assert.equal(redirect,'error');assert.deepEqual(Object.keys(body).sort(),['product','tag']);}});
test('failed send retries only after delay using same notification tag',async()=>{const f=setup();await f.req('/admin-app/push-device','POST',subscription);await f.push.queue(f.env,'bright');f.status(503);await f.push.drain(f.env);await f.push.drain(f.env);assert.equal(f.delivered.length,1);f.status(201);f.advance(90001);await f.push.drain(f.env);assert.equal(f.delivered.length,2);assert.equal(f.delivered[0][1].tag,f.delivered[1][1].tag);});
test('disable or expired registration removes queue',async()=>{const f=setup();await f.req('/admin-app/push-device','POST',subscription);await f.push.queue(f.env,'bright');assert.equal((await f.req('/admin-app/push-device','DELETE',{endpoint:ep})).status,204);await f.push.drain(f.env);assert.equal(f.delivered.length,0);await f.req('/admin-app/push-device','POST',subscription);await f.push.queue(f.env,'bright');f.status(410);await f.push.drain(f.env);assert.equal(f.db.prepare('SELECT COUNT(*) n FROM cl_admin_push_device_v1').get().n,0);assert.equal(f.db.prepare('SELECT COUNT(*) n FROM cl_admin_push_queue_v1').get().n,0);});
test('disabled by default and notification click opens fixed admin area',async()=>{const f=setup();const sw=await f.req('/admin-app/sw.js');const js=await sw.text();assert.match(js,/showNotification/);assert.match(js,/new URL\('\/admin-app\/'/);f.env.CL_ADMIN_PUSH_ENABLED='0';assert.equal((await f.req('/admin-app/sw.js')).status,404);});
test('pinned Web Push dependency builds a fixture request without sending it',async()=>{
 const {buildPushPayload}=await import('@block65/webcrypto-web-push');
 const s=crypto.subtle;
 const sender=await s.generateKey({name:'ECDSA',namedCurve:'P-256'},true,['sign','verify']);
 const phone=await s.generateKey({name:'ECDH',namedCurve:'P-256'},true,['deriveBits']);
 const encoded=async k=>Buffer.from(await s.exportKey('raw',k)).toString('base64url');
 const vapid={subject:'mailto:cikgulaju@gmail.com',publicKey:await encoded(sender.publicKey),privateKey:(await s.exportKey('jwk',sender.privateKey)).d};
 const fixture={endpoint:ep,expirationTime:null,keys:{p256dh:await encoded(phone.publicKey),auth:Buffer.from(crypto.getRandomValues(new Uint8Array(16))).toString('base64url')}};
 const r=await buildPushPayload({data:{product:'bright',tag:crypto.randomUUID()},options:{ttl:21600,urgency:'normal'}},fixture,vapid);
 assert.equal(r.method.toUpperCase(),'POST');assert.equal(r.headers['content-encoding'],'aes128gcm');assert.ok(r.body.byteLength>0);
});
test('phone test targets only the opted-in device and fires after time to close the app',async()=>{
 const f=setup();
 await f.req('/admin-app/push-device','POST',subscription);
 const second={...subscription,endpoint:ep+'B'};await f.req('/admin-app/push-device','POST',second);
 assert.equal((await f.req('/admin-app/push-test','POST',{endpoint:ep})).status,404);
 f.env.CL_ADMIN_PUSH_PILOT='1';
 assert.equal((await f.req('/admin-app/push-test','POST',{endpoint:ep})).status,202);
 assert.equal((await f.req('/admin-app/push-test','POST',{endpoint:ep})).status,429);
 f.advance(11999);await f.push.drain(f.env);assert.equal(f.delivered.length,0);
 f.advance(2);await f.push.drain(f.env);assert.equal(f.delivered.length,1);
 assert.equal(f.delivered[0][0],ep);assert.equal(f.delivered[0][1].product,'pilot');
});
