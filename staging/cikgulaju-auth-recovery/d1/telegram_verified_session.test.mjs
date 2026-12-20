import assert from 'node:assert/strict';
import { test } from 'node:test';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import { verifiedTelegramSessionStore } from './telegram_verified_session.mjs';
import { createPartnerQuotaPilot } from './partner_quota.mjs';

const hex=i=>i.toString(16).padStart(64,'0');
const time=Date.parse('2026-12-20T11:18:00Z');
function fixture(t) {
  const db=new DatabaseSync(':memory:');t.after(()=>db.close());db.exec('PRAGMA foreign_keys=ON;');
  for(const f of ['0001_scratch_telegram.sql','0003_partner_quota.sql'])db.exec(readFileSync(new URL(f,import.meta.url),'utf8'));
  const epoch=Math.floor(time/1000);
  db.exec("INSERT INTO pilot_account(subject,email_key,password_hash) VALUES ('tg-test',NULL,NULL);");
  db.exec("INSERT INTO pilot_telegram_binding(uid,subject) VALUES ('12345','tg-test');");
  for(const scope of ['app-login','rakan-download'])db.prepare('INSERT INTO pilot_grant(subject,scope) VALUES(?,?)').run('tg-test',scope);
  db.prepare('INSERT INTO pilot_partner_quota_opening VALUES(?,?,?,?)').run('tg-test','2026-12-20',4,1);
  for(const i of [1,2,3])db.prepare('INSERT INTO pilot_telegram_challenge VALUES(?,?,?)').run(hex(i),hex(10),epoch+(i===3?-1:60));
  function run(sql,args){
    const stmt=db.prepare(sql), bind=Object.fromEntries(args.map((v,i)=>['?'+(i+1),v]));
    if(sql.includes('END AS allowed'))return {success:true,results:stmt.all(bind)};
    return {success:true,meta:{changes:Number(stmt.run(bind).changes)}};
  }
  const d1={
    prepare(sql){return {bind(...args){return {sql,args,run:async()=>run(sql,args)};}};},
    async batch(q){db.exec('BEGIN IMMEDIATE');try{const r=q.map(({sql,args})=>run(sql,args));db.exec('COMMIT');return r;}catch(e){db.exec('ROLLBACK');throw e;}}
  };
  const go=verifiedTelegramSessionStore(d1,{now:()=>time});
  const reserve=createPartnerQuotaPilot(d1,{now:()=>time});
  const request={challenge:hex(1),browser:hex(10),proof:hex(20),uid:'12345',session:hex(40)};
  const count=()=>db.prepare('SELECT count(*) AS n FROM pilot_session').get().n;
  return {db,go,reserve,request,count};
}
test('Telegram-only member keeps prior quota without inventing email or password',async t=>{
  const {db,go,reserve,request,count}=fixture(t);
  assert.equal(await go(request),true);
  assert.equal(count(),1);
  const a=db.prepare('SELECT email_key,password_hash FROM pilot_account WHERE subject=?').get('tg-test');
  assert.equal(a.email_key,null);assert.equal(a.password_hash,null);
  assert.equal(await reserve(request.session,hex(90)),'allowed');
  assert.equal(await reserve(request.session,hex(90)),'allowed');
  assert.equal(await reserve(request.session,hex(91)),'limit');
  db.exec("UPDATE pilot_grant SET revoked_at=25 WHERE scope='rakan-download';");
  assert.equal(await reserve(request.session,hex(90)),'denied');
});
test('proof reusable neither on another challenge nor after logout',async t=>{
  const {db,go,request,count}=fixture(t);
  assert.equal(await go(request),true);
  assert.equal(await go({...request,challenge:hex(2),session:hex(41)}),false);
  db.exec('DELETE FROM pilot_session;');
  assert.equal(await go(request),false);
  assert.equal(count(),0);
});
test('unbound browser, expired challenge, unknown member or revoked scope deny',async t=>{
  const {db,go,request,count}=fixture(t);
  for(const c of [{browser:hex(11)},{challenge:hex(3)},{uid:'999'},{uid:'1000000000000000001'}])
    assert.equal(await go({...request,...c}),false);
  db.exec("UPDATE pilot_grant SET revoked_at=25 WHERE scope='app-login';");
  assert.equal(await go(request),false);
  assert.equal(count(),0);
});
