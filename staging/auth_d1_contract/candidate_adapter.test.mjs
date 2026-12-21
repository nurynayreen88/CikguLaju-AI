import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {createAccountZipContract} from './account_zip_contract.mjs';
const day='2026-12-21', start=Date.parse(day+'T00:00:00+08:00')/1000, now=start+600;
const checked=start+20, digest='1'.repeat(64), manifest='2'.repeat(64), gateManifest='8'.repeat(64), subject='100';
const req={session:digest,request_id:'3'.repeat(64),archive_key:'selected-zip'};

function fixture(){
 const db=new DatabaseSync(':memory:');
 // Synthetic data, columns reproduce the exact inventory provided by the
 // owner; these CREATE TABLE statements are NOT production migration DDL.
 db.exec(`
 CREATE TABLE auth_account(subject TEXT PRIMARY KEY,source_kind TEXT,state TEXT,generation INTEGER,password_hash TEXT,source_checked_at INTEGER);
 CREATE TABLE auth_account_balance(subject TEXT PRIMARY KEY,free_remaining INTEGER,source_checked_at INTEGER);
 CREATE TABLE auth_grant(subject TEXT,scope TEXT,expires_at INTEGER,revoked_at INTEGER,source_checked_at INTEGER,PRIMARY KEY(subject,scope));
 CREATE TABLE auth_identity(provider TEXT,lookup_key TEXT,subject TEXT,source_verified_at INTEGER,PRIMARY KEY(provider,lookup_key),UNIQUE(provider,subject));
 CREATE TABLE auth_release_gate(id INTEGER PRIMARY KEY,state TEXT,owner_subject TEXT,source_checked_at INTEGER,manifest_digest TEXT,updated_at INTEGER);
 CREATE TABLE auth_session(digest TEXT PRIMARY KEY,subject TEXT,generation INTEGER,expires_at INTEGER);
 CREATE TABLE auth_source_roster(subject TEXT PRIMARY KEY,telegram_range INTEGER,confirmed_email_count INTEGER,rakan_lifetime INTEGER,free_remaining INTEGER,vip_expires INTEGER,zip_used_today INTEGER,guest_marker_review INTEGER);
 CREATE TABLE auth_source_snapshot(id INTEGER PRIMARY KEY,checked_at INTEGER,day_my TEXT,digest TEXT,source_count INTEGER,rakan_count INTEGER,identity_state TEXT);
 CREATE TABLE auth_zip_quota_snapshot(subject TEXT,day_my TEXT,signed_count INTEGER,source_checked_at INTEGER,PRIMARY KEY(subject,day_my));
 CREATE TABLE auth_identity_import_log(id INTEGER PRIMARY KEY,roster_digest TEXT,identity_digest TEXT,linked_email_count INTEGER,telegram_candidate_count INTEGER,unlinked_email_count INTEGER,checked_at INTEGER);
 CREATE TABLE auth_import_lock(id INTEGER PRIMARY KEY);
 CREATE TABLE auth_unlinked_email(synthetic_id TEXT PRIMARY KEY);
 `);
 db.exec(readFileSync(new URL('./proposed_ledger.sql',import.meta.url),'utf8'));
 db.exec(readFileSync(new URL('./candidate_adapter.sql',import.meta.url),'utf8'));
 for(let i=0;i<122;i++){
  // Preserve 19 numeric characters exactly without JavaScript Number conversion
  // for the synthetic web-range subjects.
  const id=i<94?String(100+i):'8000000000000000'+String(i).padStart(3,'0');
  const paid=(i<12||i>=94&&i<101)?1:0;
  db.prepare('INSERT INTO auth_source_roster VALUES(?,?,?,?,?,?,?,?)').run(id,i<94?1:0,i<94?0:1,paid,7,null,i===0?3:0,0);
  db.prepare('INSERT INTO auth_account VALUES(?,?,?,?,?,?)').run(id,i<94?'telegram':'web',i===0?'active':'pending',0,null,checked);
  db.prepare('INSERT INTO auth_account_balance VALUES(?,?,?)').run(id,7,checked);
  if(paid)db.prepare('INSERT INTO auth_grant VALUES(?,?,?,?,?)').run(id,'rakan-download',null,null,checked);
  db.prepare('INSERT INTO auth_identity VALUES(?,?,?,?)').run(i<94?'telegram':'email',i.toString(16).padStart(64,'0'),id,checked+30);
 }
 db.prepare('INSERT INTO auth_source_snapshot VALUES(?,?,?,?,?,?,?)').run(1,checked,day,manifest,122,19,'pending-identity');
 db.prepare('INSERT INTO auth_release_gate VALUES(?,?,?,?,?,?)').run(1,'owner-only',subject,checked+30,gateManifest,now);
 db.prepare('INSERT INTO auth_identity_import_log VALUES(?,?,?,?,?,?,?)').run(1,manifest,gateManifest,28,94,4,checked+30);
 db.prepare('INSERT INTO auth_import_lock VALUES(?)').run(1);
 for(let i=0;i<4;i++)db.prepare('INSERT INTO auth_unlinked_email VALUES(?)').run(String(i));
 db.prepare('INSERT INTO auth_session VALUES(?,?,?,?)').run(digest,subject,0,now+3600);
 db.prepare('INSERT INTO auth_grant VALUES(?,?,?,?,?)').run(subject,'app-login',null,null,checked);
 db.prepare('INSERT INTO auth_zip_quota_snapshot VALUES(?,?,?,?)').run(subject,day,4,checked);
 function baseline(used){
  db.prepare('INSERT OR REPLACE INTO auth_zip_cutover_day_v1 VALUES(?,?,?,?,?,?,?,?,?)')
    .run(subject,day,used,1,now-10,'5'.repeat(64),1,now-20,1);
 }
 const binding={
  prepare(sql){return {bind(...values){return{sql,values,async first(){return db.prepare(sql).get(...values)||null;}};}};},
  async batch(stmts){
   db.exec('BEGIN IMMEDIATE');
   try{const r=stmts.map(x=>({success:true,results:db.prepare(x.sql).all(...x.values)}));db.exec('COMMIT');return r;}
   catch(e){db.exec('ROLLBACK');throw e;}
  }
 };
 const contract=createAccountZipContract({db:binding,clock:()=>now,resolveVerifiedArchive:async key=>({verified:true,key,sha256:'6'.repeat(64)})});
 const aggregate=()=>({
  roster:db.prepare('SELECT COUNT(*) AS n FROM auth_source_roster').get().n,
  rakan:db.prepare("SELECT COUNT(*) AS n FROM auth_grant WHERE scope='rakan-download'").get().n,
  active:db.prepare("SELECT COUNT(*) AS n FROM auth_account WHERE state='active'").get().n,
  sessions:db.prepare('SELECT COUNT(*) AS n FROM auth_session').get().n,
  gate:db.prepare('SELECT state FROM auth_release_gate').get().state,
  imported:db.prepare('SELECT signed_count FROM auth_zip_quota_snapshot').get().signed_count
 });
 return {db,contract,baseline,aggregate};
}
test('schema-grounded adapter can project 122/19 with owner gate only; preserve immutable original quotas',async()=>{
 const f=fixture(), before=f.aggregate();
 assert.deepEqual(before,{roster:122,rakan:19,active:1,sessions:1,gate:'owner-only',imported:4});
 const {account}=await f.contract.accountContext({session:digest});
 assert.equal(account.subject,subject);
 assert.equal(account.rakan_pembangun,true);
 assert.equal(account.free_remaining,7);
 assert.equal(account.zip_daily_remaining,null);
 f.baseline(3);assert.equal((await f.contract.reserveZip(req)).status,'denied');
 f.baseline(4);assert.equal((await f.contract.reserveZip(req)).status,'reserved');
 assert.equal((await f.contract.reserveZip({...req,request_id:'7'.repeat(64)})).status,'limit');
 assert.equal((await f.contract.claimZip(req)).status,'claimed');
 assert.deepEqual(f.aggregate(),before);
});
test('source/gate manifest mismatch, absent Telegram mapping and roster mismatch deny context before mutation',async()=>{
 for(const sql of [
   "UPDATE auth_release_gate SET manifest_digest='bad'",
   "UPDATE auth_release_gate SET manifest_digest='aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'",
   "UPDATE auth_release_gate SET source_checked_at=source_checked_at+1",
   "UPDATE auth_release_gate SET source_checked_at=NULL",
   "UPDATE auth_identity_import_log SET roster_digest='wrong'",
   "UPDATE auth_identity_import_log SET linked_email_count=27",
   "UPDATE auth_identity_import_log SET checked_at=1",
   "DELETE FROM auth_import_lock",
   "DELETE FROM auth_identity_import_log",
   "UPDATE auth_source_snapshot SET source_count=121",
   "UPDATE auth_source_snapshot SET rakan_count=18",
   "UPDATE auth_source_roster SET guest_marker_review=1 WHERE subject='100'",
   "DELETE FROM auth_identity WHERE subject='100'",
   "UPDATE auth_account SET source_kind='web' WHERE subject='100'",
   "UPDATE auth_grant SET revoked_at=1 WHERE subject='100' AND scope='app-login'",
   "DELETE FROM auth_session WHERE subject='100'"
 ]){
  const f=fixture();f.baseline(4);f.db.exec(sql);
  assert.equal((await f.contract.accountContext({session:digest})).status,'denied',sql);
  assert.equal((await f.contract.reserveZip(req)).status,'denied',sql);
  assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM auth_zip_reservation_v1').get().n,0,sql);
 }
});
test('Rakan mismatch or stale balance never creates rights or zeroes preserved grants',async()=>{
 const f=fixture();f.baseline(4);
 f.db.exec("UPDATE auth_grant SET revoked_at=1 WHERE subject='100' AND scope='rakan-download'; UPDATE auth_account_balance SET free_remaining=6 WHERE subject='100'");
 const {account}=await f.contract.accountContext({session:digest});
 assert.equal(account.rakan_pembangun,null);
 assert.equal(account.free_remaining,null);
 assert.equal(account.zip_daily_remaining,null);
 assert.equal((await f.contract.reserveZip(req)).status,'denied');
 assert.equal(f.aggregate().rakan,19);
});

test('candidate without reviewed provenance adapter remains unavailable',async()=>{
 const f=fixture();f.baseline(4);
 f.db.exec('DROP TABLE auth_identity_import_log');
 assert.equal((await f.contract.accountContext({session:digest})).status,'unavailable');
 assert.equal((await f.contract.reserveZip(req)).status,'unavailable');
 assert.equal(f.db.prepare('SELECT COUNT(*) AS n FROM auth_zip_reservation_v1').get().n,0);
});
