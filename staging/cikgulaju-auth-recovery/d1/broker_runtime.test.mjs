import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
import { randomBytes } from 'node:crypto';
import broker from './internal_broker.mjs';
const fresh = () => randomBytes(32).toString('hex');
function fixture(t) {
  const db = new DatabaseSync(':memory:');
  t.after(()=>db.close());
  db.exec('PRAGMA foreign_keys=ON');
  for (const f of ['0001_pilot.sql','0002_rate.sql']) db.exec(readFileSync(new URL(f,import.meta.url),'utf8'));
  const key=fresh(), invite=fresh(), session=fresh(), ip=fresh(), emailLimiter=fresh();
  const expires=Math.floor(Date.now()/1000)+300;
  db.prepare('INSERT INTO pilot_account(subject,email_key,invite_digest,invite_expires) VALUES(?,?,?,?)')
    .run('isolated-rakan','test@example.invalid',invite,expires);
  db.prepare('INSERT INTO pilot_grant(subject,scope) VALUES(?,?)').run('isolated-rakan','app-login');
  db.prepare('INSERT INTO pilot_grant(subject,scope) VALUES(?,?)').run('isolated-rakan','rakan-download');
  const D1 = {
    prepare(sql){
      const make = args=>({bind:(...v)=>make(v),async first(){return db.prepare(sql).get(...args)??null;},
        async run(){
          const stmt=db.prepare(sql);
          if (/RETURNING/i.test(sql)) return {success:true,results:stmt.all(...args)};
          const r=stmt.run(...args);return {success:true,results:[],meta:{changes:Number(r.changes)}};
        }});
      return make([]);
    },
    async batch(statements){
      db.exec('BEGIN IMMEDIATE');
      try{const out=[];for(const statement of statements)out.push(await statement.run());db.exec('COMMIT');return out;}
      catch(e){db.exec('ROLLBACK');throw e;}
    }
  };
  const send=async(path,payload,{unsafeForTest=false,method='POST'}={})=>{
    const res=await broker.fetch(new Request('http://localhost'+path,{method,
      headers:{authorization:'Bearer '+(unsafeForTest?fresh():key),'content-type':'application/json'},
      ...(method==='POST'?{body:JSON.stringify(payload)}:{})}),{DB:D1,PILOT_BROKER_SECRET:key});
    assert.equal(res.headers.get('cache-control'),'no-store');
    return {status:res.status,data:await res.json()};
  };
  return {db,send,invite,session,ip,emailLimiter};
}
test('closed broker, one-time synthetic enrollment, only earned scopes, revocation and logout',async t=>{
  const {db,send,invite,session,ip,emailLimiter}=fixture(t);
  const request={email:'test@example.invalid',ip,emailLimiter};
  assert.equal((await send('/login',request,{unsafeForTest:true})).status,404);
  assert.equal((await send('/login',request,{method:'GET'})).status,404);
  assert.deepEqual(await send('/login',request),{status:200,data:null});
  const formatOnlyHash='scrypt:32768:8:1$'+'x'.repeat(16)+'$'+'a'.repeat(128);
  assert.deepEqual(await send('/consume',{invite,hash:formatOnlyHash,ip}),{status:200,data:true});
  assert.deepEqual(await send('/consume',{invite,hash:formatOnlyHash,ip}),{status:200,data:false});
  const a=await send('/login',request);
  assert.equal(a.status,200);
  assert.equal(a.data.subject,'isolated-rakan');
  const issued=await send('/session',{session,subject:a.data.subject,generation:a.data.generation});
  assert.equal(issued.status,200);
  for(const scope of ['app-login','rakan-download']){
    assert.deepEqual(await send('/authorize',{session,scope}),{status:200,data:true});
  }
  assert.equal((await send('/authorize',{session,scope:'admin-review'})).status,400);
  db.prepare('UPDATE pilot_grant SET revoked_at=? WHERE scope=?').run(Math.floor(Date.now()/1000),'rakan-download');
  assert.deepEqual(await send('/authorize',{session,scope:'rakan-download'}),{status:200,data:false});
  assert.deepEqual(await send('/authorize',{session,scope:'app-login'}),{status:200,data:true});
  assert.deepEqual(await send('/signout',{session}),{status:200,data:true});
  assert.deepEqual(await send('/authorize',{session,scope:'app-login'}),{status:200,data:false});
});
test('existing account lookup limits persist across HTTP requests',async t=>{
  const {send,ip,emailLimiter}=fixture(t);
  for(let i=0;i<8;i++)assert.equal((await send('/login',{email:'test@example.invalid',ip,emailLimiter})).status,200);
  assert.equal((await send('/login',{email:'test@example.invalid',ip,emailLimiter})).status,429);
});
