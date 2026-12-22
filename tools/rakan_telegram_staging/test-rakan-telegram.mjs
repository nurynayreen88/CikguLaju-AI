import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import { telegramRakanBroker } from './rakan_telegram_broker.mjs';
import assert from 'node:assert/strict';
const sql=new DatabaseSync(':memory:');
sql.exec(readFileSync(new URL('./0001_rakan_telegram_flow.sql',import.meta.url),'utf8'));
sql.exec(`CREATE TABLE auth_transisi_rakan_authority_v1(provider TEXT,identity_digest TEXT,subject TEXT,generation);
CREATE TABLE auth_transisi_rakan_session_v1 (digest TEXT PRIMARY KEY,identity_digest TEXT,subject TEXT,generation,expires_at INTEGER);
INSERT INTO auth_transisi_rakan_authority_v1 VALUES ('telegram','telegram-member','801355','g1'),('email','email-member','861234','g1');`);
const db={prepare:q=>({bind:(...args)=>({run:()=>({meta:sql.prepare(q).run(...args)})})}),batch:async statements=>{
 sql.exec('BEGIN');
 try { const res=statements.map(s=>s.run()); sql.exec('COMMIT'); return res; }
 catch(err){sql.exec('ROLLBACK');throw err;}
}};
let now=1797904000;
const signed={subject:'801355',auth_date:now,proof:'2'.repeat(64)};
const browser='1'.repeat(64), other='3'.repeat(64);
assert.equal(await telegramRakanBroker({db,enabled:false,clock:()=>now}).beginTelegram(browser),null);
const broker=telegramRakanBroker({db,enabled:true,clock:()=>now});
assert.equal(await broker.beginTelegram('bad'),null);
const state=await broker.beginTelegram(browser);assert.match(state,/^[a-f0-9]{64}$/);
assert.equal(await broker.claimVerifiedTelegram({...signed,state,subject:'861234'}),null);
assert.equal(await broker.claimVerifiedTelegram({...signed,state,auth_date:now-301}),null);
assert.equal(await broker.claimVerifiedTelegram({...signed,state,auth_date:now+11}),null);
const proof=await broker.claimVerifiedTelegram({...signed,state});assert.match(proof,/^[a-f0-9]{64}$/);
assert.equal(await broker.claimVerifiedTelegram({...signed,state}),null);
assert.equal(await broker.consumeTelegram(proof,other),null);
const session=await broker.consumeTelegram(proof,browser);assert.match(session,/^[a-f0-9]{64}$/);
assert.equal(await broker.consumeTelegram(proof,browser),null);
const newer=await broker.beginTelegram(browser);
assert.equal(await broker.claimVerifiedTelegram({...signed,state:newer}),null);
const verified=await broker.claimVerifiedTelegram({...signed,state:newer,proof:'4'.repeat(64)});
sql.exec("DELETE FROM auth_transisi_rakan_authority_v1 WHERE subject='801355'");
assert.equal(await broker.consumeTelegram(verified,browser),null);
const stale=await broker.beginTelegram(browser);now+=301;
assert.equal(await broker.claimVerifiedTelegram({...signed,state:stale,proof:'5'.repeat(64),auth_date:now}),null);
assert.equal(sql.prepare('SELECT COUNT(*) n FROM auth_transisi_rakan_session_v1').get().n,1);
console.log('12 checks passed: verified Telegram roster, state, age, replay, browser binding, revocation and exactly one session.');
