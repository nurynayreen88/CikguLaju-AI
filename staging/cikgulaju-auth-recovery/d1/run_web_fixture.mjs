import {createRequire} from 'node:module';
import {readFile} from 'node:fs/promises';
import {spawn} from 'node:child_process';
import {randomBytes,createHash} from 'node:crypto';
import {once} from 'node:events';
const require=createRequire(process.env.MINIFLARE_PACKAGE || import.meta.url);
const {Miniflare,convertV4MiniflareOptions}=require('miniflare');
const secret=randomBytes(32).toString('hex');
const fixtureCode=randomBytes(32).toString('base64url');
const digest = x=>createHash('sha256').update(x).digest('hex');
const options={
  modules: await Promise.all(['internal_broker.mjs','store.mjs'].map(async path=>({type:'ESModule',path,contents:await readFile(new URL('./'+path,import.meta.url),'utf8')}))),
  compatibilityDate:'2026-12-01',compatibilityFlags:['nodejs_compat'],
  bindings:{PILOT_BROKER_SECRET:secret},d1Databases:{DB:'cikgulaju-isolated-web-fixture'},
};
const mf = new Miniflare(convertV4MiniflareOptions?convertV4MiniflareOptions(options):options);
try {
  const db=await mf.getD1Database('DB');
  for(const name of ['0001_pilot.sql','0002_rate.sql']){
    const schema=await readFile(new URL('./'+name,import.meta.url),'utf8');
    await db.batch(schema.replace(/^--.*\n/m,'').split(';').filter(s=>s.trim()).map(s=>db.prepare(s)));
  }
  await db.batch([
    db.prepare('INSERT INTO pilot_account(subject,email_key,invite_digest,invite_expires) VALUES (?,?,?,?)')
      .bind('fixture-rakan','rakan@example.invalid',digest(fixtureCode),Math.floor(Date.now()/1000)+900),
    db.prepare('INSERT INTO pilot_grant(subject,scope) VALUES (?,?)').bind('fixture-rakan','app-login'),
    db.prepare('INSERT INTO pilot_grant(subject,scope) VALUES (?,?)').bind('fixture-rakan','rakan-download'),
  ]);
  const url=(await mf.ready).href;
  const proc=spawn('python',['test_web_d1_fixture.py'],{stdio:'inherit',env:{...process.env,FIXTURE_BROKER_URL:url,FIXTURE_BROKER_SECRET:secret,FIXTURE_INVITE:fixtureCode}});
  const [status]=await once(proc,'exit');
  if(status!==0)process.exitCode=1;
} finally {await mf.dispose();}
