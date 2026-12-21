import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {createAccountZipContract,publicContext} from './account_zip_contract.mjs';

const start=Date.parse('2026-12-21T00:00:00+08:00')/1000;
const h=n=>n.toString(16).padStart(64,'0');
const subject='100';
const day='2026-12-21';
const defaultSession=h(1), secondSession=h(2);
const initialNow=start+600;
const archiveKey='bi-y1';
const sha=h(999);

// This is a deliberately synthetic NORMALIZED ADAPTER fixture, not actual
// auth_account/auth_session/etc schema. It models the documented contract.
function fixture(){
 const sqlite=new DatabaseSync(':memory:');
 sqlite.exec(`
 CREATE TABLE fixture_source_roster(subject TEXT PRIMARY KEY, paid INTEGER NOT NULL);
 CREATE TABLE fixture_account(subject TEXT PRIMARY KEY, state TEXT, generation INTEGER, rakan_known INTEGER, rakan_lifetime INTEGER, subscription_known INTEGER, subscription_expires_at INTEGER, trial_known INTEGER, trial_remaining INTEGER, identity_verified INTEGER);
 CREATE TABLE fixture_session(digest TEXT, subject TEXT, generation INTEGER, expires_at INTEGER, revoked_at INTEGER, app_login_live INTEGER, app_login_expires_at INTEGER);
 CREATE TABLE fixture_gate(mode TEXT, subject TEXT);
 CREATE TABLE fixture_prior_usage_floor(subject TEXT, myt_day TEXT, source_used_floor INTEGER, source_checked_at INTEGER);
 CREATE VIEW auth_zip_prior_usage_floor_v1 AS SELECT * FROM fixture_prior_usage_floor;
 CREATE VIEW auth_context_authority_v1 AS
 SELECT s.digest AS session_digest, a.subject, g.mode AS gate_mode, g.subject AS gate_subject,
   a.identity_verified AS source_identity_verified, a.state AS account_state,
   s.app_login_live, s.app_login_expires_at,
   s.expires_at AS session_expires_at, s.revoked_at AS session_revoked_at,
   s.generation AS session_generation, a.generation AS account_generation,
   a.rakan_known,a.rakan_lifetime,a.subscription_known,a.subscription_expires_at,a.trial_known,a.trial_remaining
 FROM fixture_session s JOIN fixture_account a ON a.subject=s.subject CROSS JOIN fixture_gate g;
 `);
 sqlite.exec(readFileSync(new URL('./proposed_ledger.sql',import.meta.url),'utf8'));
 for(let i=0;i<122;i++){
  const id=String(100+i), paid=i<19?1:0;
  sqlite.prepare('INSERT INTO fixture_source_roster VALUES (?,?)').run(id,paid);
  sqlite.prepare('INSERT INTO fixture_account VALUES(?,?,?,?,?,?,?,?,?,?)').run(id,i===0?'active':'pending',1,1,paid,1,null,1,7,1);
 }
 sqlite.prepare('INSERT INTO fixture_gate VALUES(?,?)').run('owner-only',subject);
 sqlite.prepare('INSERT INTO fixture_session VALUES(?,?,?,?,?,?,?)').run(defaultSession,subject,1,initialNow+3600,null,1,null);
 function baseline(used=0,d=day,checked=start+50,blocked=start+20){
  sqlite.prepare('INSERT OR REPLACE INTO auth_zip_cutover_day_v1 VALUES(?,?,?,?,?,?,?,?,?)').run(subject,d,used,1,checked,h(400),1,blocked,1);
 }
 baseline();
 let now=initialNow;
 let verified=true;
 const db={
  prepare(sql){return {bind(...values){return {sql,values,async first(){return sqlite.prepare(sql).get(...values)||null;}};}};},
  async batch(statements){
   sqlite.exec('BEGIN IMMEDIATE'); // test fixture ONLY; live D1 manages this.
   try{
    const results=statements.map(x=>({success:true,results:sqlite.prepare(x.sql).all(...x.values)}));
    sqlite.exec('COMMIT');
    return results;
   }catch(e){sqlite.exec('ROLLBACK');throw e;}
  }
 };
 const contract=createAccountZipContract({db,clock:()=>now,resolveVerifiedArchive:async key=>{
   // Give concurrent requests an async scheduling point before SQL.
   await Promise.resolve();
   return verified&&(key===archiveKey||key==='bm-y1')?{verified:true,key,sha256:key===archiveKey?sha:h(998)}:null;
 }});
 const payload=(i,session=defaultSession,key=archiveKey)=>({session,request_id:h(1000+i),archive_key:key});
 const reservations=()=>sqlite.prepare('SELECT COUNT(*) AS n FROM auth_zip_reservation_v1').get().n;
 const ledger=()=>sqlite.prepare('SELECT COUNT(*) AS n,SUM(paid) AS paid FROM fixture_source_roster').get();
 return {sqlite,db,contract,baseline,payload,reservations,ledger,setNow:t=>now=t,setArchiveVerified:v=>verified=v};
}

test('context uses canonical verified owner, preserves 122/19 fixture; private ID not in UI',async()=>{
 const f=fixture();
 const c=await f.contract.accountContext({session:defaultSession});
 assert.equal(c.status,'ok');
 assert.equal(c.account.subject,subject);
 assert.equal(c.account.rakan_pembangun,true);
 assert.equal(c.account.subscription_known,true);
 assert.equal(c.account.subscription_active,false);
 assert.equal(c.account.free_remaining,7);
 assert.equal(c.account.zip_daily_remaining,5);
 assert.equal(Object.hasOwn(publicContext(c.account),'subject'),false);
 assert.deepEqual({...f.ledger()},{n:122,paid:19});
 assert.equal(f.sqlite.prepare('SELECT SUM(rakan_lifetime) AS n FROM fixture_account').get().n,19);
 assert.equal(f.reservations(),0);
});

test('closed/wrong gate, pending member, revocation, expiry, generation and ambiguous projection fail closed',async()=>{
 for(const sql of [
  "UPDATE fixture_gate SET mode='closed'",
  "UPDATE fixture_gate SET mode='general'",
  "UPDATE fixture_gate SET subject='101'",
  "UPDATE fixture_account SET state='pending' WHERE subject='100'",
  "UPDATE fixture_account SET identity_verified=0 WHERE subject='100'",
  "UPDATE fixture_session SET revoked_at=1",
  "UPDATE fixture_session SET expires_at=1",
  "UPDATE fixture_session SET app_login_live=0",
  "UPDATE fixture_session SET app_login_expires_at=1",
  "UPDATE fixture_account SET generation=2 WHERE subject='100'",
  "INSERT INTO fixture_gate VALUES('owner-only','100')"
 ]){
  const f=fixture();f.sqlite.exec(sql);
  assert.equal((await f.contract.accountContext({session:defaultSession})).status,'denied',sql);
  assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied',sql);
  assert.equal((await f.contract.claimZip(f.payload(1))).status,'denied',sql);
  assert.equal(f.reservations(),0,sql);
 }
 const f=fixture();
 f.sqlite.prepare('INSERT INTO fixture_session VALUES(?,?,?,?,?,?,?)').run(secondSession,'101',1,initialNow+3600,null,1,null);
 assert.equal((await f.contract.accountContext({session:secondSession})).status,'denied');
 assert.equal((await f.contract.reserveZip(f.payload(1,secondSession))).status,'denied');
 assert.equal(f.reservations(),0);
});

test('unknown rights, malformed trial/subscription and missing baseline stay unknown and deny ZIP',async()=>{
 const f=fixture();f.sqlite.exec("UPDATE fixture_account SET rakan_known=0,trial_remaining=11,subscription_expires_at='not-a-date' WHERE subject='100'");
 const {account}=await f.contract.accountContext({session:defaultSession});
 assert.equal(account.rakan_pembangun,null);assert.equal(account.free_remaining,null);
 assert.equal(account.subscription_known,false);assert.equal(account.subscription_active,null);
 assert.equal(account.zip_daily_remaining,null);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied');
 f.sqlite.exec("UPDATE fixture_account SET rakan_known=1,rakan_lifetime=0 WHERE subject='100'");
 assert.equal((await f.contract.accountContext({session:defaultSession})).account.rakan_pembangun,false);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied');
 f.sqlite.exec("UPDATE fixture_account SET rakan_lifetime=1 WHERE subject='100'; DELETE FROM auth_zip_cutover_day_v1");
 assert.equal((await f.contract.accountContext({session:defaultSession})).account.zip_daily_remaining,null);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied');
 assert.equal(f.reservations(),0);
});

test('paid entitlement alone cannot reserve until source verified and old path blocked before snapshot',async()=>{
 for(const sql of [
  "UPDATE auth_zip_cutover_day_v1 SET legacy_blocked=0",
  "UPDATE auth_zip_cutover_day_v1 SET source_verified=0",
  "UPDATE auth_zip_cutover_day_v1 SET cutover_active=0",
  "UPDATE auth_zip_cutover_day_v1 SET source_checked_at=1",
  "UPDATE auth_zip_cutover_day_v1 SET legacy_blocked_at=source_checked_at+1",
  "UPDATE auth_zip_cutover_day_v1 SET source_checked_at=source_checked_at+86400"
 ]){
  const f=fixture();f.sqlite.exec(sql);
  assert.equal((await f.contract.accountContext({session:defaultSession})).account.zip_daily_remaining,null,sql);
  assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied',sql);
  assert.equal(f.reservations(),0,sql);
 }
});

test('six concurrent reservations across two sessions permit exactly five, one claim each, no extra delivery by replay',async()=>{
 const f=fixture();
 f.sqlite.prepare('INSERT INTO fixture_session VALUES(?,?,?,?,?,?,?)').run(secondSession,subject,1,initialNow+3600,null,1,null);
 const inputs=Array.from({length:6},(_,i)=>f.payload(i,i%2?secondSession:defaultSession));
 const answers=await Promise.all(inputs.map(input=>f.contract.reserveZip(input)));
 assert.equal(answers.filter(x=>x.status==='reserved').length,5);
 assert.equal(answers.filter(x=>x.status==='limit').length,1);
 assert.equal(f.reservations(),5);
 const valid=inputs.filter((_,i)=>answers[i].status==='reserved');
 for(const input of valid){
  assert.equal((await f.contract.reserveZip(input)).status,'already-reserved');
  assert.equal((await f.contract.claimZip(input)).status,'claimed');
  assert.equal((await f.contract.claimZip(input)).status,'denied');
  assert.equal((await f.contract.reserveZip(input)).status,'already-claimed');
 }
 assert.equal(f.sqlite.prepare('SELECT COUNT(*) AS n FROM auth_zip_reservation_v1 WHERE delivery_claimed_at IS NOT NULL').get().n,5);
 assert.equal((await f.contract.accountContext({session:defaultSession})).account.zip_daily_remaining,0);
 assert.deepEqual({...f.ledger()},{n:122,paid:19});
});

test('preserve legacy baseline usage, idempotency is bound to subject/day/session/archive/hash',async()=>{
 const f=fixture();f.baseline(4);
 f.sqlite.prepare('INSERT INTO fixture_prior_usage_floor VALUES(?,?,?,?)').run(subject,day,4,start+30);
 const p=f.payload(1);
 assert.equal((await f.contract.reserveZip(p)).status,'reserved');
 assert.equal((await f.contract.reserveZip(f.payload(2))).status,'limit');
 assert.equal((await f.contract.reserveZip(p)).status,'already-reserved');
 assert.equal((await f.contract.reserveZip({...p,archive_key:'bm-y1'})).status,'conflict');
 assert.equal((await f.contract.claimZip({...p,archive_key:'bm-y1'})).status,'denied');
 f.sqlite.prepare('INSERT INTO fixture_session VALUES(?,?,?,?,?,?,?)').run(secondSession,subject,1,initialNow+3600,null,1,null);
 assert.equal((await f.contract.reserveZip({...p,session:secondSession})).status,'conflict');
 assert.equal((await f.contract.claimZip({...p,session:secondSession})).status,'denied');
 assert.equal((await f.contract.claimZip(p)).status,'claimed');
 assert.equal(f.reservations(),1);
});

test('revoking session or Rakan after reservation denies the delivery; no mutations to legacy grants',async()=>{
 for(const sql of [
  "UPDATE fixture_session SET revoked_at=1",
  "UPDATE fixture_account SET generation=2 WHERE subject='100'",
  "UPDATE fixture_account SET rakan_lifetime=0 WHERE subject='100'",
  "UPDATE fixture_gate SET mode='closed'",
  "UPDATE auth_zip_cutover_day_v1 SET cutover_active=0"
 ]){
  const f=fixture();const p=f.payload(1);
  assert.equal((await f.contract.reserveZip(p)).status,'reserved');
  f.sqlite.exec(sql);
  assert.equal((await f.contract.claimZip(p)).status,'denied');
  assert.equal(f.sqlite.prepare('SELECT delivery_claimed_at FROM auth_zip_reservation_v1').get().delivery_claimed_at,null);
  assert.equal(f.reservations(),1);
  assert.deepEqual({...f.ledger()},{n:122,paid:19});
 }
});

test('MYT midnight requires a new audited cutover day; old idempotency key cannot reserve again',async()=>{
 const f=fixture();const p=f.payload(1);
 f.sqlite.prepare('UPDATE fixture_session SET expires_at=?').run(start+86400+3600);
 f.setNow(start+86399);
 assert.equal((await f.contract.reserveZip(p)).status,'reserved');
 f.setNow(start+86400);
 assert.equal((await f.contract.accountContext({session:defaultSession})).account.zip_daily_remaining,null);
 assert.equal((await f.contract.reserveZip(f.payload(2))).status,'denied');
 assert.equal((await f.contract.claimZip(p)).status,'denied');
 f.baseline(0,'2026-12-22',start+86400,start+20);
 assert.equal((await f.contract.reserveZip(p)).status,'conflict');
 assert.equal((await f.contract.reserveZip(f.payload(2))).status,'reserved');
 assert.equal((await f.contract.accountContext({session:defaultSession})).account.zip_daily_remaining,4);
 assert.equal(f.reservations(),2);
});

test('no client-controlled UID, clock, URL, hash, or unverified archive; missing adapter is unavailable',async()=>{
 const f=fixture();
 for(const payload of [
  {session:defaultSession,subject}, {session:defaultSession,now:initialNow},
  {session:defaultSession,session_digest:defaultSession}
 ]) assert.equal((await f.contract.accountContext(payload)).status,'denied');
 for(const payload of [
  {...f.payload(1),subject}, {...f.payload(1),archive_sha256:sha},
  {...f.payload(1),archive_key:'https://example.test/zip'}, {...f.payload(1),archive_key:'unknown'}
 ]) assert.equal((await f.contract.reserveZip(payload)).status,'denied');
 f.setArchiveVerified(false);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied');
 assert.equal(f.reservations(),0);
 f.sqlite.exec('DROP VIEW auth_context_authority_v1');
 assert.equal((await f.contract.accountContext({session:defaultSession})).status,'unavailable');
 assert.deepEqual(publicContext(null),{authenticated:false});
});

test('valid subscription expiry kept distinct from Rakan/ZIP rights',async()=>{
 const f=fixture();
 f.sqlite.prepare('UPDATE fixture_account SET rakan_lifetime=0,subscription_expires_at=? WHERE subject=?').run(initialNow+100,subject);
 let {account}=await f.contract.accountContext({session:defaultSession});
 assert.equal(account.subscription_active,true);
 assert.equal(account.rakan_pembangun,false);
 assert.equal(account.zip_daily_remaining,null);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied');
 f.setNow(initialNow+100);
 ({account}=await f.contract.accountContext({session:defaultSession}));
 assert.equal(account.subscription_active,false);
 assert.equal(f.reservations(),0);
});

test('imported legacy quota floor cannot be undercounted or ignored',async()=>{
 const f=fixture();
 f.sqlite.prepare('INSERT INTO fixture_prior_usage_floor VALUES(?,?,?,?)').run(subject,day,4,start+30);
 assert.equal((await f.contract.accountContext({session:defaultSession})).account.zip_daily_remaining,null);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied');
 f.baseline(4,day,start+20,start+10);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'denied');
 f.baseline(4);
 assert.equal((await f.contract.reserveZip(f.payload(1))).status,'reserved');
 assert.equal((await f.contract.reserveZip(f.payload(2))).status,'limit');
});
