import {telegramRakanBroker} from './rakan_telegram_broker.mjs';
const HEX=/^[a-f0-9]{64}$/;
const PATH='/rakan-telegram-claim';
const reply=(status,body=null)=>new Response(body===null?null:JSON.stringify(body),{status,headers:{
  'Cache-Control':'no-store','Content-Type':'application/json','X-Content-Type-Options':'nosniff','X-Robots-Tag':'noindex, nofollow'
}});
export function rakanTelegramReady(env) {
 const key=env.RAKAN_TELEGRAM_ATTEST_KEY;
 return env.RAKAN_TELEGRAM_ENABLED==='1'&&typeof key==='string'&&HEX.test(key)&&
 ![env.AUTH_APP_SECRET,env.AUTH_OPERATOR_SECRET,env.AUTH_LOOKUP_SECRET].includes(key);
}
export const focusedTelegramBroker=env=>telegramRakanBroker({db:env.DB,enabled:rakanTelegramReady(env)});
export async function rakanTelegramHttp(request,env,constantTimeEqual){
 const u=new URL(request.url);if(u.pathname!==PATH)return null;
 if(u.search||request.method!=='POST'||!rakanTelegramReady(env))return reply(404);
 const m=/^Bearer ([a-f0-9]{64})$/.exec(request.headers.get('Authorization')||'');
 if(!m||!await constantTimeEqual(env.RAKAN_TELEGRAM_ATTEST_KEY,m[1]))return reply(404);
 if((request.headers.get('content-type')||'').split(';')[0].trim().toLowerCase()!=='application/json'||!request.body)return reply(400);
 const reader=request.body.getReader(),decoder=new TextDecoder('utf-8',{fatal:true});
 try{
  let n=0,s='';
  while(true){const q=await reader.read();if(q.done)break;n+=q.value.byteLength;if(n>1024){await reader.cancel();return reply(413)}s+=decoder.decode(q.value,{stream:true});}
  const obj=JSON.parse(s+decoder.decode());
  if(!obj||Array.isArray(obj)||Object.keys(obj).sort().join(',')!=='auth_date,proof,state,subject')return reply(400);
  const proof=await focusedTelegramBroker(env).claimVerifiedTelegram(obj);
  return proof?reply(200,{proof}):reply(403);
 }catch{return reply(503)}
}
