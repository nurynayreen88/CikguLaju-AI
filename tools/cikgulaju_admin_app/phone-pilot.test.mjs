import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {randomBytes,createHash} from 'node:crypto';
import {once} from 'node:events';
import net from 'node:net';
test('disposable phone preview needs one-use invite and never links to real checkout',async()=>{
 const tcp=net.createServer();tcp.listen(0,'127.0.0.1');await once(tcp,'listening');const port=tcp.address().port;tcp.close();await once(tcp,'close');
 const origin='http://127.0.0.1:'+port, invite=randomBytes(32).toString('hex');
 const child=spawn(process.execPath,['phone-pilot.mjs'],{env:{...process.env,PORT:String(port),RENDER_EXTERNAL_URL:'',CL_PILOT_ORIGIN:origin,CL_PILOT_EXPIRES_AT:String(Date.now()+60000),CL_PILOT_INVITE_DIGEST:createHash('sha256').update(invite).digest('hex')},stdio:'ignore'});
 const x=(path,opt)=>fetch(origin+path,{redirect:'manual',...opt});
 try{
 let healthy=false;
 for(let i=0;i<30;i++){try{if((await x('/healthz')).ok){healthy=true;break}}catch{}await new Promise(r=>setTimeout(r,65))}
 assert.ok(healthy);
 assert.equal((await x('/admin-app/')).status,303);
 const page=await (await x('/')).text();assert.match(page,/Tiada pesanan, pembayaran atau resit sebenar/);
 const headers={Origin:origin,'Sec-Fetch-Site':'same-origin','Content-Type':'text/plain'};
 assert.equal((await x('/pilot-session',{method:'POST',body:invite,headers:{...headers,Origin:'https://foreign.example.test'}})).status,403);
 const ok=await x('/pilot-session',{method:'POST',body:invite,headers});assert.equal(ok.status,204);
 const cookie=ok.headers.get('set-cookie');assert.match(cookie,/; Secure; HttpOnly; SameSite=Strict/);
 assert.equal((await x('/pilot-session',{method:'POST',body:invite,headers})).status,403);
 const mine={Cookie:cookie.split(';')[0]};
 const r=await x('/admin-app/',{headers:mine});assert.equal(r.status,200);const html=await r.text();
 assert.match(html,/Uji notifikasi telefon/);assert.doesNotMatch(html,/href="\/(?:transisi|bright-minds)\//);
 assert.deepEqual(await (await x('/admin-app/summary',{headers:mine})).json(),{transisi:{pending:0,waiting:0},bright:{pending:0,waiting:0}});
 assert.equal((await x('/transisi/admin/confirm',{method:'POST',headers:mine})).status,404);
 assert.equal((await x('/admin-app/push-test',{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:'{}'})).status,401);
 }finally{if(child.exitCode===null){const done=once(child,'exit');child.kill('SIGTERM');await done;}}
});
