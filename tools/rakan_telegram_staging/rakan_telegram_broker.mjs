const FLOW='auth_rakan_telegram_flow_v1';
const AUTH='auth_transisi_rakan_authority_v1';
const SESS='auth_transisi_rakan_session_v1';
const HEX=/^[a-f0-9]{64}$/;
const SUBJECT=/^[1-9][0-9]{0,17}$/;
const h=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,'0')).join('');
const random=()=>h(crypto.getRandomValues(new Uint8Array(32)));
const d=async (scope,value)=>h(await crypto.subtle.digest('SHA-256',new TextEncoder().encode('transisi:rakan:'+scope+':v1\0'+value)));
const match='a.identity_digest=f.identity_digest AND a.subject=f.subject AND a.generation=f.generation';
const changes=r=>r?.meta?.changes===1;
export function telegramRakanBroker({ db, enabled=false, clock=()=>Math.floor(Date.now()/1000) }) {
 const st=(query,...args)=>db.prepare(query).bind(...args);
 return {
  async beginTelegram(browser){
   if(!enabled||typeof browser!=='string'||!HEX.test(browser))return null;
   const now=clock(), state=random();
   const result=await db.batch([
    st('DELETE FROM '+FLOW+' WHERE state_digest IN (SELECT state_digest FROM '+FLOW+' WHERE expires_at<=? LIMIT 32)',now-600),
    st('INSERT INTO '+FLOW+' (state_digest,browser_digest,expires_at) VALUES (?,?,?)',
       await d('telegram-state',state),await d('telegram-browser',browser),now+300)
   ]);
   return changes(result[1])?state:null;
  },
  async claimVerifiedTelegram({state,subject,auth_date,proof}={}){
   if(!enabled||typeof state!=='string'||!HEX.test(state)||typeof subject!=='string'||!SUBJECT.test(subject)||
      !Number.isSafeInteger(auth_date)||typeof proof!=='string'||!HEX.test(proof))return null;
   const now=clock();
   if(auth_date>now+10||now-auth_date>300)return null;
   const handoff=random();
   try{
    const result=await st('UPDATE '+FLOW+' SET (proof_digest,telegram_claim_digest,identity_digest,subject,generation,claimed_at)='+
      "(SELECT ?,?,a.identity_digest,a.subject,a.generation,? FROM "+AUTH+" a WHERE a.provider='telegram' AND a.subject=?)"+
      " WHERE state_digest=? AND expires_at>? AND claimed_at IS NULL AND used_at IS NULL"+
      " AND (SELECT COUNT(*) FROM "+AUTH+" WHERE provider='telegram' AND subject=?)=1",
      await d('telegram-proof',handoff),await d('telegram-claim',proof),now,subject,
      await d('telegram-state',state),now,subject).run();
    return changes(result)?handoff:null;
   }catch{return null}
  },
  async consumeTelegram(handoff,browser){
   if(!enabled||typeof handoff!=='string'||!HEX.test(handoff)||typeof browser!=='string'||!HEX.test(browser))return null;
   const p=await d('telegram-proof',handoff), b=await d('telegram-browser',browser), now=clock(), session=random();
   const sd=await d('session',session);
   const result=await db.batch([
    st('INSERT INTO '+SESS+' (digest,identity_digest,subject,generation,expires_at)'+
       ' SELECT ?,f.identity_digest,f.subject,f.generation,? FROM '+FLOW+' f JOIN '+AUTH+' a ON '+match+
       " WHERE f.proof_digest=? AND f.browser_digest=? AND f.expires_at>? AND f.used_at IS NULL AND f.claimed_at IS NOT NULL"+
       " AND a.provider='telegram' AND (SELECT COUNT(*) FROM "+AUTH+" WHERE identity_digest=f.identity_digest)=1",
       sd,now+900,p,b,now),
    st('UPDATE '+FLOW+' SET used_at=? WHERE proof_digest=? AND browser_digest=? AND used_at IS NULL'+
       ' AND EXISTS (SELECT 1 FROM '+SESS+' WHERE digest=?)',now,p,b,sd)
   ]);
   return changes(result[0])&&changes(result[1])?session:null;
  }
 };
}
