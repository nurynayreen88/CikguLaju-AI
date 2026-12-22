import {test} from 'node:test';import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {makeAdminApp} from './admin-app.mjs';
const site='https://checkout.example.test';
const admins=Object.freeze({'Authorization':'Basic synthetic'});
const sample=new DatabaseSync(':memory:');
for(const t of ['transisi','bright_minds']){
 sample.exec(`CREATE TABLE ${t}_order_effective(email,receipt_mime,paid_at); INSERT INTO ${t}_order_effective VALUES ('secret@example.test','image/png',NULL), ('secret@example.test',NULL,NULL), ('secret@example.test','image/jpeg',123);`);
}
sample.exec("INSERT INTO bright_minds_order_effective VALUES ('hidden@example.test','image/jpeg',NULL);");
let dbCount=0;
const env={DB:{prepare(q){dbCount++; const st=sample.prepare(q);return {async all(){return {results:st.all()}}}}}};
const icons=JSON.parse(readFileSync('./icons.json','utf8'));
const app=makeAdminApp({allowedOrigin:()=>site,isAdmin:async req=>req.headers.get('Authorization')===admins.Authorization,icons});
const req=(p,opt={},e=env)=>app(new Request(site+p,opt),e);
test('unrelated buyer and existing admin routes outside new app',async()=>{for(const p of ['/pilih','/transisi','/bright-minds','/transisi/admin','/bright-minds/admin/confirm','/admin-apps/'])assert.equal(await req(p),null)});
test('admin routes fail closed without auth and never read DB',async()=>{const before=dbCount;for(const p of ['/admin-app/','/admin-app/summary','/admin-app']){const r=await req(p);assert.equal(r.status,401);assert.equal(r.headers.get('WWW-Authenticate'),'Basic realm="CikguLaju"');assert.equal(await r.text(),'');}assert.equal(dbCount,before)});
test('aggregate SQL counts genuine unchecked receipts and unsubmitted orders separately',async()=>{const r=await req('/admin-app/summary',{headers:admins});assert.deepEqual(await r.json(),{transisi:{pending:1,waiting:1},bright:{pending:2,waiting:1}});assert.equal(r.headers.get('Cache-Control'),'private, no-store')});
test('no write method or external origin allowed',async()=>{const before=dbCount;assert.equal((await req('/admin-app/summary',{method:'POST',headers:admins})).status,405);assert.equal((await app(new Request('https://foreign.example.test/admin-app/summary',{headers:admins}),env)).status,404);assert.equal((await req('/admin-app/summary?email=data',{headers:admins})).status,404);assert.equal(dbCount,before)});
test('DB failure is not reported as zero',async()=>{const r=await req('/admin-app/summary',{headers:admins},{DB:{prepare(){throw Error('DB locked');}}});assert.equal(r.status,503);assert.deepEqual(await r.json(),{error:'Kiraan belum tersedia'})});
test('dashboard matches existing protected admin links and never prints customer data',async()=>{const r=await req('/admin-app/',{headers:admins});const h=await r.text();assert.match(h,/Semakan bayaran/);assert.match(h,/href="\/transisi\/admin"/);assert.match(h,/href="\/bright-minds\/admin"/);assert.doesNotMatch(h,/example\.test|type="password"|<form/);assert.match(r.headers.get('Content-Security-Policy'),/frame-ancestors 'none'/);assert.match(r.headers.get('Cache-Control'),/no-store/);});
test('app manifest is non-sensitive with real PNG sizes',async()=>{const r=await req('/admin-app/manifest.webmanifest');const m=await r.json();assert.equal(m.start_url,'/admin-app/');assert.equal(m.display,'standalone');for(const n of [192,512]){const u=m.icons.find(x=>x.sizes===n+'x'+n);const im=Buffer.from(await (await req(u.src)).arrayBuffer());assert.equal(im.readUInt32BE(16),n);assert.equal(im.readUInt32BE(20),n);}});
test('authenticated canonical URL and bodyless HEAD',async()=>{const r=await req('/admin-app',{headers:admins});assert.equal(r.status,308);assert.equal(r.headers.get('Location'),'/admin-app/');assert.equal(await (await req('/admin-app/',{method:'HEAD',headers:admins})).text(),'')});
