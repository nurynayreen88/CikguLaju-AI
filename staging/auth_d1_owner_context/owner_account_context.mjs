/** Draft insertion, Worker source a22c89ab. Invoke ONLY after existing trusted app bearer gate,
 * exact POST path /account-context and existing body size/JSON guard.
 * No new routes outside authenticated dispatcher, no DDL, no ZIP access. */
const SQL = `WITH auth_verified_provenance_v1 AS (
SELECT
  g.id AS gate_id,
  p.digest AS source_snapshot_digest,
  p.checked_at AS source_checked_at,
  g.manifest_digest AS gate_manifest_digest,
  g.source_checked_at AS gate_checked_at,
  CASE WHEN log.roster_digest=p.digest AND g.manifest_digest=log.identity_digest
    AND g.source_checked_at=log.checked_at
    AND length(log.roster_digest)=64 AND log.roster_digest NOT GLOB '*[^a-f0-9]*'
    AND length(log.identity_digest)=64 AND log.identity_digest NOT GLOB '*[^a-f0-9]*'
    AND typeof(log.checked_at)='integer' AND log.checked_at>=p.checked_at
    AND log.linked_email_count=(SELECT COUNT(*) FROM auth_identity WHERE provider='email')
    AND log.telegram_candidate_count=(SELECT COUNT(*) FROM auth_identity WHERE provider='telegram')
    AND log.unlinked_email_count=(SELECT COUNT(*) FROM auth_unlinked_email)
    AND log.linked_email_count=(SELECT COALESCE(SUM(confirmed_email_count),0) FROM auth_source_roster)
    AND log.telegram_candidate_count=(SELECT COALESCE(SUM(CASE WHEN telegram_range=1 AND guest_marker_review=0 THEN 1 ELSE 0 END),0) FROM auth_source_roster)
    AND typeof(g.source_checked_at)='integer' AND g.source_checked_at>0
    AND length(g.manifest_digest)=64 AND g.manifest_digest NOT GLOB '*[^a-f0-9]*'
    THEN 1 ELSE 0 END AS verified
FROM auth_source_snapshot AS p
JOIN auth_identity_import_log AS log ON log.id=1
JOIN auth_import_lock AS lock ON lock.id=1
JOIN auth_release_gate AS g ON g.id=1
WHERE p.id=1
), auth_context_authority_v1 AS (
SELECT
  s.digest AS session_digest,
  a.subject,
  g.state AS gate_mode,
  g.owner_subject AS gate_subject,
  CASE WHEN a.source_kind='telegram'
       AND r.telegram_range=1 AND r.guest_marker_review=0
       AND i.subject IS NOT NULL
       AND provenance.verified=1
       AND length(p.digest)=64 AND p.digest NOT GLOB '*[^a-f0-9]*'
       -- The live gate and source snapshot use different digests/timestamps.
       -- The verified import log links them; do not compare those directly.
       AND typeof(p.checked_at)='integer' AND p.checked_at>0
       AND typeof(g.source_checked_at)='integer' AND g.source_checked_at>0
       AND typeof(a.source_checked_at)='integer' AND a.source_checked_at>=p.checked_at
       AND p.source_count=(SELECT COUNT(*) FROM auth_source_roster)
       AND p.rakan_count=(SELECT COALESCE(SUM(rakan_lifetime),0) FROM auth_source_roster)
       THEN 1 ELSE 0 END AS source_identity_verified,
  a.state AS account_state,
  CASE WHEN al.subject IS NOT NULL AND al.revoked_at IS NULL
    THEN 1 ELSE 0 END AS app_login_live,
  al.expires_at AS app_login_expires_at,
  s.expires_at AS session_expires_at,
  -- Existing broker signout removes the session row. A missing row cannot
  -- appear in this view; there is no real revoked_at column on auth_session.
  NULL AS session_revoked_at,
  s.generation AS session_generation,
  a.generation AS account_generation,
  CASE WHEN r.rakan_lifetime=0 AND (rk.subject IS NULL OR rk.revoked_at IS NOT NULL)
    THEN 1
    WHEN r.rakan_lifetime=1 AND rk.subject IS NOT NULL
      AND rk.revoked_at IS NULL AND rk.expires_at IS NULL
      AND typeof(rk.source_checked_at)='integer' AND rk.source_checked_at>=p.checked_at
    THEN 1 ELSE 0 END AS rakan_known,
  CASE WHEN r.rakan_lifetime=1 AND rk.subject IS NOT NULL
      AND rk.revoked_at IS NULL AND rk.expires_at IS NULL
      AND typeof(rk.source_checked_at)='integer' AND rk.source_checked_at>=p.checked_at
    THEN 1 ELSE 0 END AS rakan_lifetime,
  CASE WHEN r.vip_expires IS NULL AND (sub.subject IS NULL OR sub.revoked_at IS NOT NULL)
    THEN 1
    WHEN typeof(r.vip_expires)='integer' AND sub.subject IS NOT NULL
      AND sub.revoked_at IS NULL AND sub.expires_at=r.vip_expires
      AND typeof(sub.source_checked_at)='integer' AND sub.source_checked_at>=p.checked_at
    THEN 1 ELSE 0 END AS subscription_known,
  CASE WHEN sub.revoked_at IS NULL AND sub.expires_at=r.vip_expires
    THEN sub.expires_at ELSE NULL END AS subscription_expires_at,
  CASE WHEN typeof(b.free_remaining)='integer' AND b.free_remaining BETWEEN 0 AND 10
      AND b.free_remaining=r.free_remaining
      AND typeof(b.source_checked_at)='integer' AND b.source_checked_at>=p.checked_at
    THEN 1 ELSE 0 END AS trial_known,
  b.free_remaining AS trial_remaining
FROM auth_session AS s
JOIN auth_account AS a ON a.subject=s.subject
JOIN auth_source_roster AS r ON r.subject=a.subject
JOIN auth_source_snapshot AS p ON p.id=1
JOIN auth_release_gate AS g ON g.id=1
-- Require the independently verified roster/identity import chain.
JOIN auth_verified_provenance_v1 AS provenance ON provenance.gate_id=g.id
  AND provenance.source_snapshot_digest=p.digest AND provenance.source_checked_at=p.checked_at
  AND provenance.gate_manifest_digest=g.manifest_digest AND provenance.gate_checked_at=g.source_checked_at
LEFT JOIN auth_identity AS i ON i.subject=a.subject AND i.provider='telegram'
LEFT JOIN auth_account_balance AS b ON b.subject=a.subject
LEFT JOIN auth_grant AS al ON al.subject=a.subject AND al.scope='app-login'
LEFT JOIN auth_grant AS rk ON rk.subject=a.subject AND rk.scope='rakan-download'
LEFT JOIN auth_grant AS sub ON sub.subject=a.subject AND sub.scope='subscription'
), active AS (
 SELECT * FROM auth_context_authority_v1
 WHERE session_digest=?1 AND gate_mode='owner-only' AND gate_subject=subject
 AND source_identity_verified=1 AND account_state='active'
 AND app_login_live=1 AND (app_login_expires_at IS NULL OR app_login_expires_at>?2)
 AND session_expires_at>?2 AND session_revoked_at IS NULL
 AND session_generation=account_generation
)
SELECT subject,rakan_known,rakan_lifetime,subscription_known,subscription_expires_at,trial_known,trial_remaining
FROM active WHERE (SELECT COUNT(*) FROM active)=1`;
const HEX=/^[a-f0-9]{64}$/;
const ID=/^[1-9][0-9]{0,18}$/;
const int=(v,min,max=Number.MAX_SAFE_INTEGER)=>Number.isSafeInteger(v)&&v>=min&&v<=max;
export async function ownerAccountContext(db,payload,now=Math.floor(Date.now()/1000)){
  if(!payload||typeof payload!=='object'||Array.isArray(payload)
      ||Object.keys(payload).length!==1||typeof payload.session!=='string'||!HEX.test(payload.session))
    return false;
  if(!int(now,1))throw Error('context unavailable');
  const r=await db.prepare(SQL).bind(payload.session,now).first();
  if(!r||typeof r.subject!=='string'||!ID.test(r.subject))return false;
  const rakan=r.rakan_known===1&&(r.rakan_lifetime===0||r.rakan_lifetime===1);
  const sub=r.subscription_known===1&&(r.subscription_expires_at===null||int(r.subscription_expires_at,1));
  const trial=r.trial_known===1&&int(r.trial_remaining,0,10);
  // Server-to-server only. The Flask bridge checks the canonical subject against its
  // independently configured owner. Browser response must omit subject.
  return {subject:r.subject,rakan_pembangun:rakan?r.rakan_lifetime===1:null,
    subscription_known:sub,subscription_expires_at:sub?r.subscription_expires_at:null,
    subscription_active:sub?r.subscription_expires_at!==null&&r.subscription_expires_at>now:null,
    free_remaining:trial?r.trial_remaining:null,zip_daily_remaining:null};
}
