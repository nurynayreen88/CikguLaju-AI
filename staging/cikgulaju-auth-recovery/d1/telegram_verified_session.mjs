// Caller must invoke only after the real Telegram verifier has accepted the
// provider's proof and the existing host validated origin and browser binding.
// No direct public broker operation or grant creation is exposed here.
const hex = x => typeof x==='string' && /^[a-f0-9]{64}$/.test(x);
const realUID = x => typeof x==='string' && /^[1-9][0-9]{0,17}$/.test(x);
const consume = `INSERT INTO pilot_telegram_use
  (challenge_digest,proof_digest,session_digest,subject,generation,session_expires)
  SELECT c.challenge_digest,?3,?5,a.subject,a.generation,?6+3600
  FROM pilot_telegram_challenge c
  JOIN pilot_telegram_binding b ON b.uid=?4
  JOIN pilot_account a ON a.subject=b.subject AND a.enabled=1
  WHERE c.challenge_digest=?1 AND c.browser_digest=?2 AND c.expires>?6
    AND EXISTS (SELECT 1 FROM pilot_grant g WHERE g.subject=a.subject AND g.scope='app-login'
      AND g.revoked_at IS NULL AND (g.expires IS NULL OR g.expires>?6))
    AND EXISTS (SELECT 1 FROM pilot_grant g WHERE g.subject=a.subject AND g.scope='rakan-download'
      AND g.revoked_at IS NULL AND (g.expires IS NULL OR g.expires>?6))
  ON CONFLICT DO NOTHING`;
export function verifiedTelegramSessionStore(db,{now=()=>Date.now()}={}){
  return async function startVerifiedSession({challenge,browser,proof,uid,session}){
    if(![challenge,browser,proof,session].every(hex)||!realUID(uid))return false;
    const time=Math.floor(now()/1000);
    if(!Number.isSafeInteger(time)||time<1)return false;
    try{
      const args=[challenge,browser,proof,uid,session,time];
      const result=await db.prepare(consume).bind(...args).run();
      return result.success===true && result.meta?.changes===1;
    }catch{ return false; }
  };
}
