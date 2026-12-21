import {test} from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {ownerAccountContext} from './owner_account_context.mjs';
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
 const binding={
  prepare(sql){return {bind(...values){return{sql,values,async first(){return db.prepare(sql).get(...values)||null;}};}};},
  async batch(stmts){
   db.exec('BEGIN IMMEDIATE');
   try{const r=stmts.map(x=>({success:true,results:db.prepare(x.sql).all(...x.values)}));db.exec('COMMIT');return r;}
   catch(e){db.exec('ROLLBACK');throw e;}
  }
 };
 const aggregate=()=>({
  roster:db.prepare('SELECT COUNT(*) AS n FROM auth_source_roster').get().n,
  rakan:db.prepare("SELECT COUNT(*) AS n FROM auth_grant WHERE scope='rakan-download'").get().n,
  active:db.prepare("SELECT COUNT(*) AS n FROM auth_account WHERE state='active'").get().n,
  sessions:db.prepare('SELECT COUNT(*) AS n FROM auth_session').get().n,
  gate:db.prepare('SELECT state FROM auth_release_gate').get().state,
  imported:db.prepare('SELECT signed_count FROM auth_zip_quota_snapshot').get().signed_count
 });
 return {db,binding,aggregate};
}

test('owner read-only projection without creating any views/ledger',async()=>{
 const f=fixture(), before=f.aggregate();
 const a=await ownerAccountContext(f.binding,{session:digest},now);
 assert.deepEqual(a,{subject,rakan_pembangun:true,subscription_known:true,subscription_expires_at:null,subscription_active:false,free_remaining:7,zip_daily_remaining:null});
 assert.deepEqual(f.aggregate(),before);
});
test('invalid or unauthorized context, expired revoked owner, open or closed gate denied',async()=>{
 const f=fixture();
 for(const input of [{},{session:'0'.repeat(64)},{session:digest,subject},{session:'x'.repeat(64)},null])assert.equal(await ownerAccountContext(f.binding,input,now),false);
 for(const sql of [
 "UPDATE auth_release_gate SET state='open'",
 "UPDATE auth_release_gate SET state='closed'",
 "UPDATE auth_release_gate SET owner_subject='101'",
 "UPDATE auth_grant SET revoked_at=1 WHERE scope='app-login'",
 "UPDATE auth_account SET generation=1 WHERE subject='100'",
 "UPDATE auth_session SET expires_at=1",
 "DELETE FROM auth_session",
 "DELETE FROM auth_import_lock",
 "UPDATE auth_identity_import_log SET linked_email_count=27"
 ]){
 const x=fixture(); x.db.exec(sql);assert.equal(await ownerAccountContext(x.binding,{session:digest},now),false,sql);
 }
});
test('unknown rights remain unknown and never activate ZIP',async()=>{
 const f=fixture();
 f.db.exec("UPDATE auth_grant SET revoked_at=1 WHERE subject='100' AND scope='rakan-download'; UPDATE auth_account_balance SET free_remaining=6 WHERE subject='100'");
 const a=await ownerAccountContext(f.binding,{session:digest},now);
 assert.equal(a.rakan_pembangun,null);assert.equal(a.free_remaining,null);assert.equal(a.zip_daily_remaining,null);
 f.db.exec('DROP TABLE auth_identity_import_log');await assert.rejects(ownerAccountContext(f.binding,{session:digest},now));
});
