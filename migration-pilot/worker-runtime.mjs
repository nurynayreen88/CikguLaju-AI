// Deployment-shaped private candidate. No credentials, real owner data or config.
import {DurableObject} from 'cloudflare:workers';
import {makeClosedWorker,GateStore} from './private-gate.mjs';
import {signedEdgeRequest} from './edge-client.mjs';
const te=new TextEncoder(),hex=b=>[...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('');
const digest=async s=>hex(await crypto.subtle.digest('SHA-256',te.encode(s)));
const now=()=>Math.floor(Date.now()/1000);
const nonce=()=>hex(crypto.getRandomValues(new Uint8Array(32)));
const reply=(x,status=200)=>Response.json(x,{status,headers:{'Cache-Control':'private, no-store','X-Robots-Tag':'noindex, nofollow','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'}});
export class PilotState extends DurableObject {
 constructor(ctx,env){super(ctx,env);this.g=new GateStore(ctx.storage)}
 async put(k,v){return this.g.put(k,v)}
 async get(k,t){return this.g.get(k,t)}
 async take(k,t){return this.g.take(k,t)}
 async remove(k){return this.g.remove(k)}
}
const safeMenus=new Set('panduan profil rph-pantas sediakan-rph set-zip-rph rpt-2027 bayaran dokumen-kurikulum kalendar-akademik lembaran-kerja bbm-aktiviti latihan-uasa rekod-pbd aktiviti-khas komen affiliate pusat-admin dashboard-harian tugas-guru transisi-tahun-1 chat-admin'.split(' '));
export async function serveGatedAsset(r,assetBinding){
 const u=new URL(r.url),p=u.pathname;
 const special={'/contoh-rph.pdf':'/CikguLaju_Contoh_RPH.pdf','/contoh-rph-semua.pdf':'/CikguLaju_Contoh_RPH_Semua_16.pdf','/contoh-rph-semua':'/Contoh_RPH_Semua_16.html'};
 let target=p==='/'||p.startsWith('/menu/')&&safeMenus.has(p.split('/')[2])?'/index.html':Object.hasOwn(special,p)?special[p]:p.startsWith('/assets/')?p.slice(7):null;
 if(!target||!/^\/[A-Za-z0-9_./-]+$/.test(target)||target.includes('..'))return reply({error:'unavailable'},404);
 return assetBinding.fetch(new Request(new URL(target,u),{method:r.method}));
}
export default {async fetch(r,e){try{
  const u=new URL(r.url);
  if(e.PILOT_ENABLED!=='1'||u.origin!==e.PILOT_ORIGIN||typeof e.PILOT_OWNER!=='string'||typeof e.PILOT_CLIENT!=='string'||!e.PILOT_STATE||!e.ASSETS||typeof e.PILOT_PRIVATE_JWK!=='string'||typeof e.PILOT_EDGE_URL!=='string')return reply({error:'Ujian tertutup belum dibuka.'},403);
  const edgeUrl=new URL(e.PILOT_EDGE_URL),expectedEdge=new URL(e.PILOT_EDGE_ORIGIN);if(expectedEdge.protocol!=='https:'||!expectedEdge.hostname.endsWith('.supabase.co')||expectedEdge.pathname!=='/'||expectedEdge.search||expectedEdge.hash||expectedEdge.username||expectedEdge.password||edgeUrl.origin!==expectedEdge.origin||!/^\/functions\/v1\/[a-z0-9-]{1,80}$/.test(edgeUrl.pathname)||edgeUrl.search||edgeUrl.hash||edgeUrl.username||edgeUrl.password)return reply({error:'unavailable'},403);
  const j=JSON.parse(e.PILOT_PRIVATE_JWK);if(j.kty!=='EC'||j.crv!=='P-256'||typeof j.d!=='string')return reply({error:'unavailable'},403);
  const priv=await crypto.subtle.importKey('jwk',j,{name:'ECDSA',namedCurve:'P-256'},false,['sign']);
  const pub=await crypto.subtle.importKey('jwk',{kty:'EC',crv:'P-256',x:j.x,y:j.y},{name:'ECDSA',namedCurve:'P-256'},false,['verify']);
  const stub=e.PILOT_STATE.get(e.PILOT_STATE.idFromName('owner-gate-v1'));
  // Edge asks this exact callback to atomically consume a signed one-use request.
  // No data or user session is returned; caller supplies the original authenticated
  // signed request, not arbitrary nonce/owner claims.
  if(u.pathname==='/pilot/internal/consume-edge'){
   if(r.method!=='POST'||u.search||r.headers.get('Content-Type')!=='application/json')return reply({error:'denied'},403);
   const sig=r.headers.get('X-Pilot-Signature');if(typeof sig!=='string'||!/^[a-f0-9]{128}$/.test(sig))return reply({error:'denied'},403);
   const rd=r.body?.getReader();if(!rd)return reply({error:'denied'},403);
   let n=0,a=[];while(true){const {done,value}=await rd.read();if(done)break;n+=value.length;if(n>2048){await rd.cancel();return reply({error:'denied'},403)}a.push(value)}const bytes=new Uint8Array(n);let off=0;for(const x of a){bytes.set(x,off);off+=x.length}
   if(!await crypto.subtle.verify({name:'ECDSA',hash:'SHA-256'},pub,Uint8Array.from(sig.match(/../g),x=>parseInt(x,16)),bytes))return reply({error:'denied'},403);
   const b=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));if(Object.keys(b).sort().join(',')!=='aud,issued,nonce,op,payload,uid,v'||b.v!==1||b.aud!=='cikgulaju-main-owner-pilot-v1'||b.uid!==e.PILOT_OWNER||!['account','zip-catalogue','zip-sign','ordinary-readiness','individual-catalogue','individual-group','individual-download'].includes(b.op)||b.op.startsWith('individual-')&&e.PILOT_INDIVIDUAL_ENABLED!=='1'||!Number.isSafeInteger(b.issued)||now()-b.issued>30||b.issued>now()+2||typeof b.nonce!=='string'||!/^[a-f0-9]{64}$/.test(b.nonce))return reply({error:'denied'},403);
   return await stub.put('e:'+await digest(b.nonce),{exp:b.issued+32})?reply({consumed:true}):reply({error:'denied'},403);
  }
  const edge=async(op,uid,payload)=>{const q=await signedEdgeRequest(priv,nonce(),op,uid,payload,now(),edgeUrl.href);const res=await fetch(q,{redirect:'error',signal:AbortSignal.timeout(12000)});if(!res.ok)throw Error('edge');if(op==='individual-download'){const len=Number(res.headers.get('Content-Length'));if(res.headers.get('Content-Type')!=='application/vnd.openxmlformats-officedocument.wordprocessingml.document'||!Number.isInteger(len)||len<1||len>512*1024||!res.body)throw Error('individual transport');return res}return res.json()};
  const keys=async()=>{const r=await fetch('https://oauth.telegram.org/.well-known/jwks.json',{redirect:'error',signal:AbortSignal.timeout(8000)});if(!r.ok)throw Error('JWKS');const b=await r.arrayBuffer();if(b.byteLength>65536)throw Error('JWKS size');return JSON.parse(new TextDecoder().decode(b)).keys};
  return makeClosedWorker({owner:e.PILOT_OWNER,client:e.PILOT_CLIENT,origin:e.PILOT_ORIGIN,store:stub,keys,edge,individualEnabled:e.PILOT_INDIVIDUAL_ENABLED==='1',assets:r=>serveGatedAsset(r,e.ASSETS)}).fetch(r)
 }catch{return reply({error:'Ujian tertutup belum dibuka.'},503)}}};
