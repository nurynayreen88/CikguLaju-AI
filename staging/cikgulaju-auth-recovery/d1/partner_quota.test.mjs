import assert from 'node:assert/strict';
import { test } from 'node:test';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import { createPartnerQuotaPilot } from './partner_quota.mjs';
const at=t=>Date.parse(t);
const opaque=i=>i.toString(16).padStart(64,'0');
function fixture(t,startUsed=0,ready=1){
 const db=new DatabaseSync(':memory:');t.after(()=>db.close());db.exec('PRAGMA foreign_keys=ON;');
 for(const f of ['0001_pilot.sql','0003_partner_quota.sql'])db.exec(readFileSync(new URL(f,import.meta.url),'utf8'));
 const clock={ms:at('2026-12-20T15:59:59Z')};
 db.prepare('INSERT INTO pilot_account(subject,email_key) VALUES(?,?)').run('rakan-fixture','test@example.invalid');
 for(const scope of ['app-login','rakan-download'])db.prepare('INSERT INTO pilot_grant(subject,scope) VALUES(?,?)').run('rakan-fixture',scope);
 db.prepare('INSERT INTO pilot_session(digest,subject,generation,expires) VALUES(?,?,0,?)').run(opaque(1),'rakan-fixture',Math.floor(clock.ms/1000)+3600);
 db.prepare('INSERT INTO pilot_partner_quota_opening VALUES(?,?,?,?)').run('rakan-fixture','2026-12-20',startUsed,ready);
 const D1={
  prepare(sql){return {bind(...args){return {sql,args};}};},
  async batch(q){
   db.exec('BEGIN IMMEDIATE');
   try{
    const out=q.map(({sql,args},i)=>{
     const stmt=db.prepare(sql);
     const slots=Object.fromEntries(args.map((v,i)=>['?'+(i+1),v]));
     if(i===0){stmt.run(slots);return {success:true,results:[]};}
     return {success:true,results:stmt.all(slots)};
    });
    db.exec('COMMIT');return out;
   }catch(e){db.exec('ROLLBACK');throw e;}
  }
 };
 const debit=createPartnerQuotaPilot(D1,{now:()=>clock.ms});
 return {db,clock,tick:key=>debit(opaque(1),opaque(key)),debit,count:()=>db.prepare('SELECT count(*) AS n FROM pilot_partner_quota_debit').get().n};
}
test('carry previous usage, no reset, allow exact retry without another debit',async t=>{
 const f=fixture(t,4);
 assert.equal(await f.tick(8),'allowed');
 assert.equal(await f.tick(8),'allowed');
 assert.equal(await f.tick(9),'limit');
 assert.equal(f.count(),1);
});
test('Kuala Lumpur rollover and at most five under overlapping requests',async t=>{
 const f=fixture(t,5);
 assert.equal(await f.tick(8),'limit');
 f.clock.ms+=1000;
 const checks=await Promise.all(Array.from({length:20},(_,i)=>f.tick(i+100)));
 assert.equal(checks.filter(x=>x==='allowed').length,5);
 assert.equal(checks.filter(x=>x==='limit').length,15);
 assert.equal(f.count(),5);
});
test('unknown session, absent cutover, or revoked grants cannot reserve',async t=>{
 const f=fixture(t,0,0);
 assert.equal(await f.tick(9),'denied');
 f.db.prepare('UPDATE pilot_partner_quota_opening SET ready=1').run();
 assert.equal(await f.debit(opaque(3),opaque(9)),'denied');
 f.db.prepare("UPDATE pilot_grant SET revoked_at=1234 WHERE scope='rakan-download'").run();
 assert.equal(await f.tick(9),'denied');
 assert.equal(f.count(),0);
});
test('backend faults closed instead of consuming entitlement outside transaction',async()=>{
 const D1={prepare:()=>({bind:()=>({})}),batch:async()=>{throw Error('fixture unavailable');}};
 assert.equal(await createPartnerQuotaPilot(D1)(opaque(1),opaque(4)),'unavailable');
});
