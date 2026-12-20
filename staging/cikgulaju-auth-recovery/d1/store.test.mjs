import assert from 'node:assert/strict';
import {mkdtemp, readFile, rm} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {createRequire} from 'node:module';
import {DatabaseSync} from 'node:sqlite';
import {test} from 'node:test';
import {recoveryStore} from './store.mjs';
const require = createRequire(process.env.MINIFLARE_PACKAGE || import.meta.url);
let Miniflare, convertV4MiniflareOptions;
try { ({Miniflare, convertV4MiniflareOptions}=require('miniflare')); } catch (e) {
  if (e.code!=='MODULE_NOT_FOUND' || process.env.REQUIRE_MINIFLARE==='1') throw e;
}
console.log('D1 contract test runtime:', Miniflare?'Miniflare':'Node SQLite stand-in (not Cloudflare)');
function localRuntime(dir) {
  const db=new DatabaseSync(dir ? join(dir,'fixture.sqlite') : ':memory:');
  db.exec('PRAGMA foreign_keys=ON');
  const binding = {
    prepare(sql) {
      const make=args=>({
        bind(...args){return make(args);},
        async first(){const r=db.prepare(sql).get(...args);return r?{...r}:null;},
        async run(){const r=db.prepare(sql).run(...args);return {success:true,meta:{changes:Number(r.changes)}};}
      });
      return make([]);
    },
    async batch(statements){
      db.exec('BEGIN IMMEDIATE');
      try{const r=await Promise.all(statements.map(x=>x.run()));db.exec('COMMIT');return r;}
      catch(e){db.exec('ROLLBACK');throw e;}
    }
  };
  return {async getD1Database(){return binding;},async dispose(){db.close();}};
}

const schema = await readFile(new URL('./0001_pilot.sql', import.meta.url),'utf8');
const engine = (persist) => {
  if (!Miniflare) return localRuntime(persist);
  const options={
    modules:true, script:'export default {fetch(){return new Response("fixture")}}',
    compatibilityDate:'2026-12-01',
    d1Databases:{DB:'cikgulaju-isolated-fixture'}, d1Persist:persist
  };
  if (!convertV4MiniflareOptions) return new Miniflare(options);
  const {d1Persist, ...v4}=options;
  return new Miniflare(convertV4MiniflareOptions({
    ...v4, ...(d1Persist ? {resourcePersistencePath:d1Persist} : {})
  }));
};
async function fixture(t) {
  const m=engine(false);
  t.after(()=>m.dispose());
  const db=await m.getD1Database('DB');
  await db.batch(schema.replace(/^--.*\n/m,'').split(';').filter(s=>s.trim()).map(s=>db.prepare(s)));
  await db.batch([
    db.prepare("INSERT INTO pilot_account(subject,email_key) VALUES ('fixture-rakan','verified-rakan')"),
    db.prepare("INSERT INTO pilot_account(subject,email_key) VALUES ('fixture-basic','verified-basic')"),
    db.prepare("INSERT INTO pilot_grant(subject,scope) VALUES ('fixture-rakan','rakan-download')")
  ]);
  return {db, repo:recoveryStore(db)};
}
async function establish(repo,subject='fixture-rakan',digest='first-session') {
  assert.ok(await repo.issueInvite(subject,'invite-'+subject,30));
  const state=await repo.consumeInvite('invite-'+subject,'fixture-generated-password-hash',10);
  assert.ok(state);
  assert.ok(await repo.openSession(subject,state.generation,digest,90));
  return state;
}
test('one-time setup keeps the exact existing Rakan scope and rejects other roles',async t=>{
  const {repo}=await fixture(t);
  assert.equal(await repo.accountForLogin('verified-rakan'),null);
  const state=await establish(repo);
  assert.equal((await repo.accountForLogin('verified-rakan')).generation,state.generation);
  assert.deepEqual(await repo.authorize('first-session','rakan-download',20),{subject:'fixture-rakan'});
  assert.equal(await repo.authorize('first-session','admin-review',20),null);
});
test('code is single-use under concurrent consumption; subsequent setup invalidates old sessions', async t=>{
  const {repo}=await fixture(t);
  const first=await establish(repo);
  await repo.issueInvite(first.subject,'new-invite',30);
  const results=await Promise.all([repo.consumeInvite('new-invite','fixture-hash-2',15),
                                    repo.consumeInvite('new-invite','fixture-hash-3',15)]);
  assert.equal(results.filter(Boolean).length,1);
  assert.equal(await repo.authorize('first-session','rakan-download',21),null);
  assert.equal(await repo.openSession(first.subject,first.generation,'stale-password',90),false);
});
test('expired or replaced codes and unknown identities cannot be claimed',async t=>{
  const {repo}=await fixture(t);
  assert.equal(await repo.issueInvite('missing','x',20),null);
  await repo.issueInvite('fixture-basic','old',30);
  await repo.issueInvite('fixture-basic','replacement',30);
  assert.equal(await repo.consumeInvite('old','fixture-hash',12),null);
  assert.equal(await repo.consumeInvite('replacement','fixture-hash',30),null);
});
test('there is no default entitlement for a basic account or an unproven browser session',async t=>{
  const {repo}=await fixture(t);
  await establish(repo,'fixture-basic','basic');
  assert.equal(await repo.authorize('basic','rakan-download',20),null);
  assert.equal(await repo.authorize('absent','rakan-download',20),null);
});
test('expires, revokes, and disabled account checks happen at every request',async t=>{
  const {db,repo}=await fixture(t);
  await establish(repo);
  assert.equal(await repo.authorize('first-session','rakan-download',90),null);
  await db.prepare("UPDATE pilot_grant SET expires=11 WHERE subject='fixture-rakan'").run();
  assert.equal(await repo.authorize('first-session','rakan-download',11),null);
  await db.prepare("UPDATE pilot_grant SET expires=NULL,revoked_at=11 WHERE subject='fixture-rakan'").run();
  assert.equal(await repo.authorize('first-session','rakan-download',20),null);
  await db.prepare("UPDATE pilot_grant SET revoked_at=NULL WHERE subject='fixture-rakan'").run();
  await db.prepare("UPDATE pilot_account SET enabled=0 WHERE subject='fixture-rakan'").run();
  assert.equal(await repo.authorize('first-session','rakan-download',20),null);
  assert.equal(await repo.accountForLogin('verified-rakan'),null);
});
test('sign out invalidates a server-side session',async t=>{
  const {repo}=await fixture(t);
  await establish(repo);
  await repo.signOut('first-session');
  assert.equal(await repo.authorize('first-session','rakan-download',20),null);
});
test('staging D1 database retains committed state after runtime restart',async t=>{
  const dir=await mkdtemp(join(tmpdir(),'cikgu-d1-restart-'));
  let m;
  try {
    m=engine(dir);
    let db=await m.getD1Database('DB');
    await db.batch(schema.replace(/^--.*\n/m,'').split(';').filter(s=>s.trim()).map(s=>db.prepare(s)));
    await db.batch([
      db.prepare("INSERT INTO pilot_account(subject,email_key) VALUES ('fixture-rakan','verified-rakan')"),
      db.prepare("INSERT INTO pilot_grant(subject,scope) VALUES ('fixture-rakan','rakan-download')")
    ]);
    await establish(recoveryStore(db));
    await m.dispose();
    m=engine(dir);
    db=await m.getD1Database('DB');
    assert.deepEqual(await recoveryStore(db).authorize('first-session','rakan-download',20),{subject:'fixture-rakan'});
  } finally {
    if(m) await m.dispose();
    await rm(dir,{recursive:true,force:true});
  }
});
