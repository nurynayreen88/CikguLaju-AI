import { timingSafeEqual } from 'node:crypto';
import { recoveryStore } from './store.mjs';

const hex = x => typeof x === 'string' && /^[a-f0-9]{64}$/.test(x);
const normalized = x => typeof x === 'string' && x.length >= 3 && x.length <= 254;
const hash = x => typeof x === 'string' && /^scrypt:32768:8:1\$[a-zA-Z0-9]{16}\$[a-f0-9]{128}$/.test(x);
const scopes = new Set(['app-login', 'rakan-download', 'admin-review']);
const reply = (status, data) => Response.json(data ?? null, {status,headers:{'cache-control':'no-store'}});
function allowed(request, key) {
  if (typeof key !== 'string' || !/^[a-f0-9]{64}$/.test(key)) return false;
  const got = request.headers.get('Authorization') ?? '';
  const expected = 'Bearer '+key;
  return /^[ -~]{71}$/.test(got) && timingSafeEqual(Buffer.from(got),Buffer.from(expected));
}
async function limit(db, keys, caps, now) {
  const window=Math.floor(now/900);
  if (keys.length!==caps.length || !keys.every(hex)) return false;
  const out = await db.batch([
    db.prepare('DELETE FROM pilot_attempt WHERE window<?').bind(window-1),
    ...keys.map(k=>db.prepare('INSERT INTO pilot_attempt(limiter,window,total) VALUES(?,?,1) ON CONFLICT(limiter,window) DO UPDATE SET total=total+1 RETURNING total').bind(k,window)),
  ]);
  return caps.every((cap,i)=>out[i+1].results[0].total<=cap);
}
export default {async fetch(request, env) {
  if (request.method!=='POST' || !allowed(request,env.PILOT_BROKER_SECRET)) return reply(404);
  if (!request.headers.get('content-type')?.startsWith('application/json')) return reply(415);
  // No public provisioning, and no caller-supplied clock or session lifetime.
  const inputs = await request.text();
  if (inputs.length>2048) return reply(413);
  let b;
  try { b=JSON.parse(inputs); if (!b || Object.getPrototypeOf(b)!==Object.prototype) return reply(400); }
  catch { return reply(400); }
  const now=Math.floor(Date.now()/1000);
  try {
    const store=recoveryStore(env.DB);
    switch(new URL(request.url).pathname) {
      case '/consume':
        if (!hex(b.invite) || !hash(b.hash) || !hex(b.ip)) return reply(400);
        if (!await limit(env.DB,[b.ip],[10],now)) return reply(429);
        return reply(200,Boolean(await store.consumeInvite(b.invite,b.hash,now)));
      case '/login':
        if (!hex(b.ip) || !hex(b.emailLimiter) || b.ip===b.emailLimiter || !normalized(b.email)) return reply(400);
        if (!await limit(env.DB,[b.ip,b.emailLimiter],[45,8],now)) return reply(429);
        return reply(200,await store.accountForLogin(b.email));
      case '/session':
        if (!hex(b.session) || !normalized(b.subject) || !Number.isSafeInteger(b.generation)||b.generation<0) return reply(400);
        await env.DB.prepare('DELETE FROM pilot_session WHERE expires<=?').bind(now).run();
        return reply(200,await store.openSession(b.subject,b.generation,b.session,now+3600));
      case '/authorize':
        if (!hex(b.session) || !scopes.has(b.scope)) return reply(400);
        return reply(200,Boolean(await store.authorize(b.session,b.scope,now)));
      case '/signout':
        if (!hex(b.session)) return reply(400);
        await store.signOut(b.session);
        return reply(200,true);
      default: return reply(404);
    }
  } catch {
    return reply(503);
  }
}};
