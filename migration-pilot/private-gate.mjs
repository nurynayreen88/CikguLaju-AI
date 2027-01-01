import {verifiedTelegram} from './verify-telegram.mjs';
// Public aliases already present in original member-complete-zip.js only.
const publicAliases=new Set(['transisi-perdana-2027','transisi-ppki-2027','bright-minds-english-year1','rph-terbeza-kssr-sk-draf']);
const te=new TextEncoder(),hex=b=>[...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join(''),rand=()=>hex(crypto.getRandomValues(new Uint8Array(32)));
const digest=async s=>hex(await crypto.subtle.digest('SHA-256',te.encode(s)));
const nonce=()=>btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32)))).replace(/=/g,'').replace(/\+/g,'-').replace(/\//g,'_');
const ck='__Host-cikgulaju-pilot',flow='__Host-cikgulaju-pilot-flow';
const privateHeaders={'Cache-Control':'private, no-store','X-Robots-Tag':'noindex, nofollow','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Vary':'Cookie'};
const json=(x,status=200,h={})=>Response.json(x,{status,headers:{...privateHeaders,...h}}),deny=(status=403)=>json({error:'Akses ujian tertutup ditolak.'},status);
const c=(k,v,age)=>k+'='+v+'; Path=/; Max-Age='+age+'; HttpOnly; Secure; SameSite=Strict';
function getCookie(r,k){const x=(r.headers.get('cookie')||'').split(';').map(x=>x.trim()).filter(x=>x.startsWith(k+'='));const v=x.length===1?x[0].slice(k.length+1):'';return /^[a-f0-9]{64}$/.test(v)?v:null}
const exactId=x=>typeof x==='string'&&/^[1-9][0-9]{0,17}$/.test(x);
async function limitedJSON(r,limit){if((r.headers.get('content-type')||'').split(';')[0]!=='application/json')throw Error();const rd=r.body?.getReader();if(!rd)throw Error();let n=0,parts=[];while(true){const {done,value}=await rd.read();if(done)break;n+=value.length;if(n>limit){await rd.cancel();throw Error()}parts.push(value)}const b=new Uint8Array(n);let off=0;for(const p of parts){b.set(p,off);off+=p.length}return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b))}
// Durable Object storage is the required real atomic backend. Local tests inject
// the same transaction contract; no production D1/DB or KV permissions needed.
export class GateStore {
 constructor(storage,clock=()=>Math.floor(Date.now()/1000)){this.storage=storage;this.clock=clock}
 async put(k,v){return this.storage.transaction(async t=>{if(await t.get(k))return false;const rows=await t.list({limit:257});if(rows.size>256)return false;let count=0,flows=0;const now=this.clock();for(const [key,val] of rows){if(val.exp<=now)await t.delete(key);else{count++;if(key.startsWith('f:'))flows++}}if(count>=256||k.startsWith('f:')&&flows>=24)return false;await t.put(k,v);return true})}
 async take(k,now){return this.storage.transaction(async t=>{const v=await t.get(k);if(v)await t.delete(k);return v&&v.exp>now?v:null})}
 async get(k,now){const v=await this.storage.get(k);return v&&v.exp>now?v:null}
 async remove(k){await this.storage.delete(k)}
}
export function makeClosedWorker({owner,client,origin,store,keys,edge,assets,individualEnabled=false,clock=()=>Math.floor(Date.now()/1000)}){
 if(!exactId(owner)||!exactId(client)||!Number.isSafeInteger(Number(client))||typeof origin!=='string'||!origin.startsWith('https://'))throw Error('missing owner configuration');
 return {async fetch(r){try{
  const u=new URL(r.url),p=u.pathname,method=r.method,now=clock();if(u.origin!==origin)return deny();
  if(p==='/pilot/login'&&method==='GET'&&!u.search){
   const b=rand(),n=nonce(),sn=nonce();
   if(!await store.put('f:'+await digest(b),{nonce:n,exp:now+300}))return deny(503);
   const html='<!doctype html><html lang="ms"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CikguLaju – Ujian tertutup</title><main style="font:18px system-ui;max-width:590px;margin:10vh auto;padding:20px"><h1>Ujian tertutup CikguLaju</h1><p>Log masuk Telegram pemilik sahaja. Tiada akaun baharu.</p><button id="login">Log masuk dengan Telegram</button><p id="status" role="status"></p></main><script src="https://oauth.telegram.org/js/telegram-login.js?6"></script><script nonce="'+sn+'">const login=document.getElementById("login"),out=document.getElementById("status");login.onclick=()=>Telegram.Login.auth({client_id:'+JSON.stringify(Number(client))+',scope:["profile"],nonce:'+JSON.stringify(n)+'},async result=>{try{const r=await fetch("/pilot/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id_token:result.id_token})});if(!r.ok)throw Error();location.replace("/")}catch{out.textContent="Pengesahan tidak berjaya. Muat semula untuk cuba lagi."}})</script></html>';
   return new Response(html,{headers:{...privateHeaders,'Content-Type':'text/html; charset=utf-8','Set-Cookie':c(flow,b,300),'Cross-Origin-Opener-Policy':'same-origin-allow-popups','Content-Security-Policy':"default-src 'none'; script-src 'nonce-"+sn+"' https://oauth.telegram.org; connect-src 'self' https://oauth.telegram.org; frame-src https://oauth.telegram.org; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"}});
  }
  if(p==='/pilot/login'&&method==='POST'){
   if(u.search||r.headers.get('Origin')!==origin)return deny();
   const b=getCookie(r,flow);if(!b)return deny();
   const f=await store.take('f:'+await digest(b),now);if(!f)return deny();
   const body=await limitedJSON(r,18000);if(!body||Object.keys(body).join(',')!=='id_token')return deny(400);
   const who=await verifiedTelegram(body.id_token,await keys(),{owner,client,nonce:f.nonce},now);if(!who)return deny();
   // Exact owner-only shared account required, no new registration, no quota mutation.
   const a=await edge('account',who.subject,{});if(a?.authenticated!==true||a?.uid!==who.subject)return deny();
   const t=rand();if(!await store.put('s:'+await digest(t),{subject:who.subject,exp:now+3600}))return deny(503);
   const h=new Headers(privateHeaders);h.set('Content-Type','application/json');h.append('Set-Cookie',c(ck,t,3600));h.append('Set-Cookie',c(flow,'',0));return new Response('{"authenticated":true}',{headers:h});
  }
  // EVERY other route, including assets and unknown paths, passes the owner gate.
  const t=getCookie(r,ck),s=t&&await store.get('s:'+await digest(t),now);
  if(!s||s.subject!==owner){if(p==='/'&&method==='GET'&&!u.search)return new Response(null,{status:303,headers:{...privateHeaders,Location:'/pilot/login'}});return deny(401)}
  if(p==='/api/auth/telegram/logout'&&method==='POST'){if(r.headers.get('Origin')!==origin||u.search)return deny();await store.remove('s:'+await digest(t));return json({authenticated:false},200,{'Set-Cookie':c(ck,'',0)})}
  if(p==='/api/account/status'||p==='/api/auth/telegram/session'){if(method!=='GET'||u.search)return deny();const {uid,...account}=await edge('account',s.subject,{});if(uid!==s.subject||account.authenticated!==true)return deny();return json(account)}
  if(p==='/api/auth/capabilities'&&method==='GET'&&!u.search)return json({telegram_login_enabled:false,telegram_widget_enabled:false,bot_username:'',phone_qr_pairing_enabled:false,existing_account_lookup_enabled:true,session_cookie_enabled:true,status:'configured'});
  if(p==='/api/shared/status'&&method==='GET'&&!u.search)return json({shared_backend_connected:true,telegram_account_linked:true,generation_enabled:false,download_enabled:false});
  const indiv='/api/web/rph/member-individual';
  if(p===indiv||p===indiv+'/download'){
   if(!individualEnabled)return json({error:'RPH individu belum tersedia.',unavailable:true},503);
   if(r.headers.get('Range'))return deny(400);
   if(p===indiv&&method==='GET'){
    if(!u.search)return json(await edge('individual-catalogue',s.subject,{}));
    if([...u.searchParams.keys()].join(',')!=='group')return deny(400);
    const g=u.searchParams.get('group');if(!/^(?:kp2027-1-ENGLISH_BRIGHT|kssr-[2-6]-(?:BM|MATH|PSV))$/.test(g))return deny(400);
    return json(await edge('individual-group',s.subject,{group:g}))
   }
   if(p===indiv+'/download'&&method==='POST'&&!u.search&&r.headers.get('Origin')===origin){
    const b=await limitedJSON(r,160);if(!b||Object.keys(b).join(',')!=='id'||typeof b.id!=='string'||!/^(?:kp2027-1-ENGLISH_BRIGHT|kssr-[2-6]-(?:BM|MATH|PSV))-[0-9]{3}$/.test(b.id))return deny(400);
    const res=await edge('individual-download',s.subject,{id:b.id}),mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document',len=Number(res.headers.get('Content-Length'));
    const fname='CikguLaju-RPH-'+b.id+(b.id.startsWith('kssr-')?'-DRAF-SEMAKAN-GURU':'-TERBEZA')+'.docx';
    if(!(res instanceof Response)||res.status!==200||res.headers.get('Content-Type')!==mime||!Number.isInteger(len)||len<1||len>512*1024||res.headers.get('Content-Disposition')!=='attachment; filename="'+fname+'"'||!res.body)return deny(503);
    return new Response(res.body,{headers:{...privateHeaders,'Content-Type':mime,'Content-Length':String(len),'Content-Disposition':'attachment; filename="'+fname+'"'}})
   }
   return deny(400)
  }
  const api='/api/web/rph/member-complete-zip';
  if(p===api&&method==='GET'&&!u.search)return json(await edge('zip-catalogue',s.subject,{}));
  if(p===api&&method==='POST'&&!u.search&&r.headers.get('Origin')===origin){
   const b=await limitedJSON(r,200);if(!b||Object.keys(b).join(',')!=='alias'||typeof b.alias!=='string'||!publicAliases.has(b.alias))return deny(400);
   // one-use, session-bound download capability, no private URL until click.
   const k=rand();if(!await store.put('d:'+await digest(k),{subject:s.subject,session:await digest(t),alias:b.alias,exp:now+120}))return deny(503);
   return json({url:api+'/'+encodeURIComponent(b.alias)+'/download?token='+now+'.'+k});
  }
  const m=p.match(/^\/api\/web\/rph\/member-complete-zip\/([a-z0-9-]+)\/download$/);
  if(m&&method==='GET'&&[...u.searchParams.keys()].join(',')==='token'){
   const k=/^(\d{10})\.([a-f0-9]{64})$/.exec(u.searchParams.get('token')||'');if(!k)return deny();
   const d=await store.take('d:'+await digest(k[2]),now);if(!d||d.subject!==s.subject||d.session!==await digest(t)||d.alias!==m[1]||Number(k[1])!==d.exp-120)return deny();
   const out=await edge('zip-sign',s.subject,{alias:m[1]});if(!out?.url)return deny(503);return new Response(null,{status:302,headers:{...privateHeaders,Location:out.url}});
  }
  if(p==='/api/web/rph/partner-word-zip'){
   if(method!=='GET')return json({error:'Muat turun ZIP biasa belum dibuka; had 5 sehari asal kekal.'},503);
   if([...u.searchParams.keys()].sort().join(',')!=='curriculum,subject,year')return deny(400);
   return json(await edge('ordinary-readiness',s.subject,{curriculum:u.searchParams.get('curriculum'),year:u.searchParams.get('year'),subject:u.searchParams.get('subject')}));
  }
  if(p.startsWith('/api/'))return deny(503); // unported exact native routes never fabricated.
  if(method!=='GET'&&method!=='HEAD')return deny();
  const response=await assets(r);const h=new Headers(response.headers);Object.entries(privateHeaders).forEach(([k,v])=>h.set(k,v));if(method==='GET'&&response.ok&&(p==='/'||p.startsWith('/menu/'))){const text=await response.text();h.set('Content-Type','text/html; charset=utf-8');h.delete('Content-Length');return new Response(text.replace(/<body([^>]*)>/i,'<body$1><div role="status" id="closed-pilot-notice" style="padding:12px;background:#fff3cd;color:#5f4500;font-weight:700;text-align:center">UJIAN TERTUTUP: Set lengkap ZIP sahaja. RPH/RPT biasa, BBM, guru, pendaftaran dan bayaran belum dibuka. Jangan masukkan data pelanggan.</div>'),{status:response.status,headers:h})}return new Response(response.body,{status:response.status,headers:h});
 }catch{return deny(503)}}};
}
