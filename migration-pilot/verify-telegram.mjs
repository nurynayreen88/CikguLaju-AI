// Generic isolated proof. No config, owner ID, secret, or live endpoint included.
const ISS='https://oauth.telegram.org';
const enc=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true});
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,17}$/.test(x);
const base64url=x=>{const b=typeof x==='string'?enc.encode(x):new Uint8Array(x);return btoa(String.fromCharCode(...b)).replace(/=/g,'').replace(/\+/g,'-').replace(/\//g,'_')};
function decode(s){if(typeof s!=='string'||!/^[A-Za-z0-9_-]+$/.test(s))throw Error('encoding');const v=Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));if(base64url(v)!==s)throw Error('canonical');return v}
const same=(a,b)=>{if(typeof a!=='string'||typeof b!=='string'||a.length!==b.length)return false;let n=0;for(let i=0;i<a.length;i++)n|=a.charCodeAt(i)^b.charCodeAt(i);return n===0}
export async function verifiedTelegram(token,keys,c,now){
 try{
  if(!c||!id(c.owner)||!id(c.client)||typeof c.nonce!=='string'||!/^[A-Za-z0-9_-]{43}$/.test(c.nonce)||!Number.isSafeInteger(now)||typeof token!=='string'||token.length>16384||!Array.isArray(keys)||keys.length>32)return null;
  const parts=token.split('.');if(parts.length!==3)return null;
  const h=JSON.parse(dec.decode(decode(parts[0]))),p=JSON.parse(dec.decode(decode(parts[1])));
  if(h.alg!=='RS256'||typeof h.kid!=='string'||h.kid.length>256||h.crit||h.jku||h.x5u)return null;
  const cand=keys.filter(k=>k.kid===h.kid&&k.kty==='RSA'&&(!k.alg||k.alg==='RS256')&&(!k.use||k.use==='sig'));if(cand.length!==1)return null;
  const pub=await crypto.subtle.importKey('jwk',cand[0],{name:'RSASSA-PKCS1-v1_5',hash:'SHA-256'},false,['verify']);
  if(!await crypto.subtle.verify('RSASSA-PKCS1-v1_5',pub,decode(parts[2]),enc.encode(parts[0]+'.'+parts[1])))return null;
  const subject=typeof p.id==='number'&&Number.isSafeInteger(p.id)?String(p.id):p.id;
  if(p.iss!==ISS||p.aud!==c.client||!id(subject)||!same(subject,c.owner)||typeof p.sub!=='string'||!p.sub||!Number.isSafeInteger(p.iat)||!Number.isSafeInteger(p.exp)||p.iat>now+10||now-p.iat>300||p.exp<=now||p.exp<=p.iat||!same(p.nonce,c.nonce)||(p.nbf!==undefined&&(!Number.isSafeInteger(p.nbf)||p.nbf>now+10)))return null;
  return {subject,auth_date:p.iat,proof:base64url(await crypto.subtle.digest('SHA-256',enc.encode(token)))};
 }catch{return null}
}
