const APP='/admin-app/';
const names={transisi:'Set Transisi Tahun 1',bright:'Bright Minds Year 1'};
const digits=/^[A-Za-z0-9_-]+$/;
function goodEndpoint(url){
 if(typeof url!=='string'||url.length>1024)return false;
 try{const u=new URL(url);return u.origin==='https://fcm.googleapis.com'&&u.href===url&&!u.username&&!u.password&&!u.search&&!u.hash&&/^\/(?:fcm\/send|wp)\/[A-Za-z0-9_:\-]{24,900}$/.test(u.pathname)}catch{return false;}
}
function bytes(v,n){if(typeof v!=='string'||!digits.test(v)||v.length!==Math.ceil(n*8/6))return false;try{return atob(v.replace(/-/g,'+').replace(/_/g,'/')).length===n}catch{return false}}
function clean(v){
 if(!v||!goodEndpoint(v.endpoint)||!bytes(v.keys?.p256dh,65)||!bytes(v.keys?.auth,16))return null;
 return {endpoint:v.endpoint,expirationTime:null,keys:{p256dh:v.keys.p256dh,auth:v.keys.auth}};
}
async function smallJson(req){
 if(req.headers.get('content-type')?.split(';')[0].trim()!=='application/json'||!req.body)return null;
 const read=req.body.getReader();const d=new TextDecoder('utf-8',{fatal:true});let s='',n=0;
 try{while(true){const r=await read.read();if(r.done)break;n+=r.value.byteLength;if(n>2048){await read.cancel();return null;}s+=d.decode(r.value,{stream:true});}return JSON.parse(s+d.decode())}catch{return null}
}
const sw=`'use strict';
self.addEventListener('push',event=>{let v;try{v=event.data?.json()}catch{return}
 if(!v||!['transisi','bright','pilot'].includes(v.product)||!/^[a-f0-9-]{36}$/.test(v.tag))return;
 const name=v.product==='transisi'?'Set Transisi Tahun 1':'Bright Minds Year 1';
 event.waitUntil(self.registration.showNotification(v.product==='pilot'?'CikguLaju · Ujian notifikasi':'CikguLaju · Resit baharu',{body:v.product==='pilot'?'Notifikasi ujian sahaja. Tiada pembelian atau resit baharu.':name+' menunggu semakan. Tekan untuk buka aplikasi admin.',icon:'/admin-app/icon-192.png',tag:'cl-admin-'+v.tag,renotify:false}));});
self.addEventListener('notificationclick',event=>{event.notification.close();event.waitUntil((async()=>{
 const destination=new URL('/admin-app/',self.location.origin).href;
 const list=await self.clients.matchAll({type:'window',includeUncontrolled:true});
 const old=list.find(x=>x.url===destination);if(old){await old.focus()}else{await self.clients.openWindow(destination)}
})());});`;
export const clientPush=`(()=>{
 const b=document.querySelector('#activate-notice'),off=document.querySelector('#deactivate-notice'),line=document.querySelector('#notice-status');
 if(!b||!off||!line)return;
 if(!('serviceWorker'in navigator)||!('PushManager'in window)||!('Notification'in window)){b.disabled=true;off.disabled=true;line.textContent='Pelayar ini tidak menyokong notifikasi aplikasi.';return}
 const keyBytes=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));
 const post=(method,data)=>fetch('/admin-app/push-device',{method,credentials:'same-origin',cache:'no-store',headers:{'content-type':'application/json'},body:JSON.stringify(data)});
 async function known(){const r=await navigator.serviceWorker.getRegistration('/admin-app/');return r?await r.pushManager.getSubscription():null}
 b.onclick=async()=>{b.disabled=true;try{
  const p=await Notification.requestPermission();if(p!=='granted'){line.textContent='Notifikasi belum dibenarkan. Semak tetapan Chrome.';return}
  const k=await fetch('/admin-app/push-key',{credentials:'same-origin',cache:'no-store',redirect:'error'});if(!k.ok)throw Error();
  const {key}=await k.json();await navigator.serviceWorker.register('/admin-app/sw.js',{scope:'/admin-app/'});
  const r=await Promise.race([navigator.serviceWorker.ready,new Promise((_,reject)=>setTimeout(reject,10000))]);
  if(new URL(r.scope).pathname!=='/admin-app/')throw Error();
  let sub=await r.pushManager.getSubscription();const created=!sub;
  if(created)sub=await r.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:keyBytes(key)});
  const saved=await post('POST',sub.toJSON());if(!saved.ok){if(created)await sub.unsubscribe();throw Error()}
  line.textContent='Notifikasi aktif pada telefon ini.';
 }catch{line.textContent='Belum dapat diaktifkan. Cuba semula atau semak izin telefon.'}finally{b.disabled=false}};
 const test=document.querySelector('#test-notice');
 if(test)test.onclick=async()=>{test.disabled=true;try{
  const sub=await known();if(!sub){line.textContent='Aktifkan notifikasi pada telefon ini dahulu.';return}
  const r=await fetch('/admin-app/push-test',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'content-type':'application/json'},body:JSON.stringify({endpoint:sub.endpoint})});
  if(!r.ok){line.textContent=r.status===429?'Tunggu seminit sebelum mencuba lagi.':'Ujian belum tersedia.';return}
  line.textContent='Ujian dijadualkan. Tutup app sekarang dan tunggu notifikasi.';
 }catch{line.textContent='Ujian belum tersedia.'}finally{test.disabled=false}};
 off.onclick=async()=>{off.disabled=true;try{const sub=await known();if(sub){const r=await post('DELETE',{endpoint:sub.endpoint});if(!r.ok&&r.status!==404)throw Error();if(!await sub.unsubscribe())throw Error()}line.textContent='Notifikasi dimatikan pada telefon ini.'}
 catch{line.textContent='Belum berjaya dimatikan. Cuba lagi atau matikan kebenaran dalam Chrome.'}finally{off.disabled=false}};
})();`;
export function makeAdminPush({isAdmin,allowedOrigin,payload,deliver=fetch,clock=Date.now}){
 const active=env=>env.CL_ADMIN_PUSH_ENABLED==='1'&&bytes(env.CL_ADMIN_VAPID_PUBLIC,65)&&bytes(env.CL_ADMIN_VAPID_PRIVATE,32)&&typeof payload==='function';
 const bind=(env,q,...args)=>env.DB.prepare(q).bind(...args);
 const get=(env,q,...args)=>bind(env,q,...args).all();
 const run=(env,q,...args)=>bind(env,q,...args).run();
 const reply=(body,status=200,type='application/json',rest={})=>new Response(body,{status,headers:{'content-type':type,'cache-control':'private, no-store','x-content-type-options':'nosniff','x-robots-tag':'noindex, nofollow',...rest}});
 async function route(req,env,ctx){
  const u=new URL(req.url),p=u.pathname;
  if(![APP+'push-key',APP+'push-device',APP+'sw.js',APP+'push-test'].includes(p))return null;
  if(u.origin!==allowedOrigin(env)||u.search||!active(env))return reply(null,404);
  if(p===APP+'sw.js')return req.method==='GET'?reply(sw,200,'application/javascript; charset=utf-8'):reply(null,405);
  if(!await isAdmin(req,env))return reply(null,401,undefined,{'WWW-Authenticate':'Basic realm="CikguLaju"'});
  if(p===APP+'push-key')return req.method==='GET'?reply(JSON.stringify({key:env.CL_ADMIN_VAPID_PUBLIC})):reply(null,405);
  if(!['POST','DELETE'].includes(req.method)||p.endsWith('/push-test')&&req.method!=='POST')return reply(null,405);
  if(req.headers.get('Origin')!==u.origin||req.headers.get('Sec-Fetch-Site')!=='same-origin')return reply(null,403);
  const data=await smallJson(req);
  try{
   if(!goodEndpoint(data?.endpoint))return reply(null,400);
   if(p===APP+'push-test'){
    if(env.CL_ADMIN_PUSH_PILOT!=='1')return reply(null,404);
    const stamp=clock(), id=crypto.randomUUID();
    const results=await env.DB.batch([
     bind(env,"INSERT INTO cl_admin_push_queue_v1(id,endpoint,product,created_at,next_at) SELECT ?,endpoint,'pilot',?,? FROM cl_admin_push_device_v1 WHERE endpoint=? AND pilot_at<=?",id,stamp,stamp+12000,data.endpoint,stamp-60000),
     bind(env,"UPDATE cl_admin_push_device_v1 SET pilot_at=? WHERE endpoint=? AND EXISTS (SELECT 1 FROM cl_admin_push_queue_v1 WHERE id=?)",stamp,data.endpoint,id)
    ]);
    if(results[0]?.meta?.changes!==1)return reply(null,429);
    // The existing cron can recover the delayed row even if this invocation ends.
    try{ctx?.waitUntil(new Promise(resolve=>setTimeout(resolve,12500)).then(()=>drain(env)).catch(()=>{}));}catch{}
    return reply(null,202);
   }
   if(req.method==='DELETE'){
    await env.DB.batch([bind(env,'DELETE FROM cl_admin_push_device_v1 WHERE endpoint=?',data.endpoint),bind(env,'DELETE FROM cl_admin_push_queue_v1 WHERE endpoint=?',data.endpoint)]);
    return reply(null,204);
   }
   const sub=clean(data);if(!sub)return reply(null,400);
   const res=await run(env,'INSERT INTO cl_admin_push_device_v1(endpoint,subscription,added_at) SELECT ?,?,? WHERE (SELECT COUNT(*) FROM cl_admin_push_device_v1)<4 OR EXISTS (SELECT 1 FROM cl_admin_push_device_v1 WHERE endpoint=?) ON CONFLICT(endpoint) DO UPDATE SET subscription=excluded.subscription',sub.endpoint,JSON.stringify(sub),clock(),sub.endpoint);
   return reply(null,res.meta?.changes===1?204:409);
  }catch{return reply(null,503)}
 }
 async function queue(env,product){
  if(!active(env)||!Object.hasOwn(names,product))return;
  const now=clock(),id=crypto.randomUUID();
  await run(env,'INSERT INTO cl_admin_push_queue_v1(id,endpoint,product,created_at,next_at) SELECT ? || \'-\' || rowid,endpoint,?,?,? FROM cl_admin_push_device_v1 ORDER BY added_at LIMIT 4',id,product,now,now);
 }
 async function drain(env){
  if(!active(env))return;
  const now=clock();
  await run(env,'DELETE FROM cl_admin_push_queue_v1 WHERE created_at<?',now-6*60*60*1000);
  const due=(await get(env,'SELECT q.id,q.product,q.attempts,d.subscription FROM cl_admin_push_queue_v1 q JOIN cl_admin_push_device_v1 d USING(endpoint) WHERE q.next_at<=? ORDER BY q.next_at,q.created_at LIMIT 8',now)).results??[];
  for(const row of due){
   const lease=crypto.randomUUID();const claimed=await run(env,'UPDATE cl_admin_push_queue_v1 SET lease=?,next_at=?,attempts=attempts+1 WHERE id=? AND next_at<=?',lease,now+90000,row.id,now);
   if(claimed.meta?.changes!==1)continue;
   const remove=()=>run(env,'DELETE FROM cl_admin_push_queue_v1 WHERE id=? AND lease=?',row.id,lease);
   let sub;try{sub=clean(JSON.parse(row.subscription));}catch{}
   if(!sub||row.attempts>=5||!(Object.hasOwn(names,row.product)||row.product==='pilot')){await remove();continue}
   try{
    const init=await payload({data:{product:row.product,tag:row.id.slice(0,36)},options:{ttl:21600,urgency:'normal'}},sub,{subject:'mailto:cikgulaju@gmail.com',publicKey:env.CL_ADMIN_VAPID_PUBLIC,privateKey:env.CL_ADMIN_VAPID_PRIVATE});
    const res=await deliver(sub.endpoint,{...init,redirect:'error',signal:AbortSignal.timeout(3000)});
    if(res.status===404||res.status===410){await env.DB.batch([bind(env,'DELETE FROM cl_admin_push_device_v1 WHERE endpoint=?',sub.endpoint),bind(env,'DELETE FROM cl_admin_push_queue_v1 WHERE endpoint=?',sub.endpoint)]);continue}
    if(res.ok){await remove();continue}
   }catch{}
   await run(env,'UPDATE cl_admin_push_queue_v1 SET next_at=?,lease=NULL WHERE id=? AND lease=?',clock()+90000*2**row.attempts,row.id,lease);
  }
 }
 return {route,queue,drain};
}
