const PINNED_ARCHIVE = 'math2-tahun-unit-v3';
const digest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value);

// Both statements run in one D1 batch transaction. Bind clocks/day only on the
// server and never accept an unverified user's UID or retry key from the UI.
const eligible = `SELECT a.subject, o.cutover_day, o.used_before_cutover
  FROM pilot_session s
  JOIN pilot_account a ON a.subject=s.subject AND a.generation=s.generation
  JOIN pilot_grant g ON g.subject=a.subject AND g.scope='rakan-download'
  JOIN pilot_partner_quota_opening o ON o.subject=a.subject AND o.ready=1
  WHERE s.digest=?1 AND s.expires>?2 AND a.enabled=1 AND
        g.revoked_at IS NULL AND (g.expires IS NULL OR g.expires>?2)
        AND EXISTS (SELECT 1 FROM pilot_grant login WHERE login.subject=a.subject
          AND login.scope='app-login' AND login.revoked_at IS NULL
          AND (login.expires IS NULL OR login.expires>?2))
        AND o.cutover_day<=?3`;
const reserve = `WITH member AS (${eligible})
  INSERT INTO pilot_partner_quota_debit(subject,kl_day,request_key,archive)
  SELECT m.subject,?3,?4,?5 FROM member m
  WHERE (CASE WHEN m.cutover_day=?3 THEN m.used_before_cutover ELSE 0 END)
    + (SELECT count(*) FROM pilot_partner_quota_debit d WHERE d.subject=m.subject AND d.kl_day=?3) < 5
  ON CONFLICT(subject,kl_day,request_key) DO NOTHING`;
const status = `WITH member AS (${eligible})
  SELECT CASE WHEN EXISTS (
    SELECT 1 FROM pilot_partner_quota_debit d
    WHERE d.subject=m.subject AND d.kl_day=?3 AND d.request_key=?4 AND d.archive=?5
  ) THEN 1 ELSE 0 END AS allowed
  FROM member m`;
export function createPartnerQuotaPilot(db,{now=()=>Date.now()}={}){
  return async function debitVerifiedZip(sessionDigest, requestKey){
    if(!digest(sessionDigest)||!digest(requestKey)) return 'denied';
    const milliseconds=now();
    if(!Number.isSafeInteger(milliseconds)||milliseconds<0) return 'unavailable';
    const epoch=Math.floor(milliseconds/1000);
    const day=new Date(milliseconds+8*3600000).toISOString().slice(0,10);
    const args=[sessionDigest,epoch,day,requestKey,PINNED_ARCHIVE];
    let results;
    try { results=await db.batch([db.prepare(reserve).bind(...args),db.prepare(status).bind(...args)]); }
    catch { return 'unavailable'; }
    if(!Array.isArray(results)||results.length!==2||results.some(r=>r.success!==true))return 'unavailable';
    const rows=results[1].results;
    if(!Array.isArray(rows)||rows.length>1)return 'unavailable';
    if(rows.length===0)return 'denied';
    if(rows[0].allowed===1)return 'allowed';
    if(rows[0].allowed===0)return 'limit';
    return 'unavailable';
  };
}
