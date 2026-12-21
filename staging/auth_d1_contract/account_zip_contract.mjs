/**
 * STAGING ONLY. Internal D1 contract; never registered as a Worker route.
 *
 * The adapter view is deliberately NOT a production-schema implementation.
 * Map it only after the existing broker SQL/schema has been inspected. The
 * production router must authenticate its existing app bearer before calling
 * this module; browser payloads must never choose the adapter or the clock.
 */
const HEX64=/^[a-f0-9]{64}$/;
const KEY=/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$/;
const ID=/^[1-9][0-9]{0,18}$/;
const LIMIT=5;

function exact(payload,fields){
  return payload!==null&&typeof payload==='object'&&!Array.isArray(payload)
    && Object.keys(payload).length===fields.length&&fields.every(k=>Object.hasOwn(payload,k));
}
function integer(v,min,max=Number.MAX_SAFE_INTEGER){
  return Number.isSafeInteger(v)&&v>=min&&v<=max;
}
function dayInfo(now){
  if(!integer(now,1)) throw new Error('unavailable clock');
  // The Worker controls the clock; Malaysia civil day is UTC+08:00.
  const day=new Date((now+8*3600)*1000).toISOString().slice(0,10);
  return {day,start:Date.parse(day+'T00:00:00+08:00')/1000};
}

// Only owner-only is implemented. A general release/member cohort is a
// separate reviewed contract, not an alternate value accepted here.
const AUTH = `WITH candidates AS (
  SELECT * FROM auth_context_authority_v1 WHERE session_digest=?1
), active AS (
  SELECT * FROM candidates
  WHERE (SELECT COUNT(*) FROM candidates)=1
    AND typeof(subject)='text' AND length(subject) BETWEEN 1 AND 19
    AND subject NOT GLOB '*[^0-9]*' AND substr(subject,1,1)<>'0'
    AND gate_mode='owner-only' AND gate_subject=subject
    AND source_identity_verified=1 AND account_state='active'
    AND app_login_live=1
    AND (app_login_expires_at IS NULL OR (typeof(app_login_expires_at)='integer' AND app_login_expires_at>?2))
    AND typeof(session_expires_at)='integer' AND session_expires_at>?2
    AND session_revoked_at IS NULL
    AND typeof(session_generation)='integer' AND session_generation>=0
    AND typeof(account_generation)='integer' AND session_generation=account_generation
), quota AS (
  SELECT a.subject, b.source_used,
    (SELECT COUNT(*) FROM auth_zip_reservation_v1 AS r
      WHERE r.subject=a.subject AND r.myt_day=?3) AS held
  FROM active AS a
  JOIN auth_zip_cutover_day_v1 AS b ON b.subject=a.subject AND b.myt_day=?3
  LEFT JOIN auth_zip_prior_usage_floor_v1 AS prior ON prior.subject=a.subject AND prior.myt_day=b.myt_day
  WHERE b.source_verified=1 AND b.cutover_active=1 AND b.legacy_blocked=1
    AND typeof(b.source_used)='integer' AND b.source_used BETWEEN 0 AND 5
    AND typeof(b.source_checked_at)='integer' AND b.source_checked_at BETWEEN ?4 AND ?2
    AND typeof(b.legacy_blocked_at)='integer' AND b.legacy_blocked_at>0
    AND b.legacy_blocked_at<=b.source_checked_at
    AND length(b.source_snapshot_sha256)=64 AND b.source_snapshot_sha256 NOT GLOB '*[^a-f0-9]*'
    AND (prior.subject IS NULL OR (typeof(prior.source_used_floor)='integer'
      AND prior.source_used_floor BETWEEN 0 AND 5 AND b.source_used>=prior.source_used_floor
      AND typeof(prior.source_checked_at)='integer' AND b.source_checked_at>=prior.source_checked_at))
), valid_quota AS (
  SELECT * FROM quota WHERE source_used+held<=5
)`;
const RAKAN=`a.rakan_known=1 AND a.rakan_lifetime=1 AND typeof(a.rakan_known)='integer' AND typeof(a.rakan_lifetime)='integer'`;
const CONTEXT=AUTH+`
 SELECT a.subject, a.rakan_known, a.rakan_lifetime, a.subscription_known,
        a.subscription_expires_at, a.trial_known, a.trial_remaining,
        CASE WHEN ${RAKAN} AND q.subject IS NOT NULL THEN 5-q.source_used-q.held ELSE NULL END AS zip_remaining
 FROM active AS a LEFT JOIN valid_quota AS q ON q.subject=a.subject`;

// Capacity, revocation, generation, gate, grant and baseline checks are
// inside the SAME write statement. No preflight SELECT+blind write.
const RESERVE=AUTH+`
 INSERT INTO auth_zip_reservation_v1
   (subject,request_id,myt_day,session_digest,session_generation,archive_key,archive_sha256,created_at)
 SELECT a.subject,?5,?3,?1,a.session_generation,?6,?7,?2
 FROM active AS a JOIN valid_quota AS q ON q.subject=a.subject
 WHERE ${RAKAN} AND q.source_used+q.held<5
 ON CONFLICT(subject,request_id) DO NOTHING
 RETURNING request_id`;
const RESERVATION_STATUS=AUTH+`
 SELECT 5-q.source_used-q.held AS remaining, r.request_id, r.myt_day,
   r.session_digest, r.session_generation, a.session_generation AS active_generation,
   r.archive_key, r.archive_sha256, r.delivery_claimed_at
 FROM active AS a JOIN valid_quota AS q ON q.subject=a.subject
 LEFT JOIN auth_zip_reservation_v1 AS r ON r.subject=a.subject AND r.request_id=?5
 WHERE ${RAKAN}`;

// Reservation alone cannot mint a link. Claim one delivery at most once;
// after any revocation, generation change, expiry or grant loss it fails.
const CLAIM=AUTH+`
 UPDATE auth_zip_reservation_v1
 SET delivery_claimed_at=?2
 WHERE request_id=?5 AND myt_day=?3 AND session_digest=?1
   AND archive_key=?6 AND archive_sha256=?7 AND delivery_claimed_at IS NULL
   AND EXISTS (
     SELECT 1 FROM active AS a JOIN valid_quota AS q ON q.subject=a.subject
     WHERE ${RAKAN} AND a.subject=auth_zip_reservation_v1.subject
       AND a.session_generation=auth_zip_reservation_v1.session_generation
   )
 RETURNING request_id`;

function contextProjection(row,now){
  if(!row||typeof row.subject!=='string'||!ID.test(row.subject)) return null;
  const rakanKnown=row.rakan_known===1&&(row.rakan_lifetime===0||row.rakan_lifetime===1);
  const subscriptionKnown=row.subscription_known===1&&(
    row.subscription_expires_at===null||integer(row.subscription_expires_at,1));
  const trialKnown=row.trial_known===1&&integer(row.trial_remaining,0,10);
  return {
    authenticated:true,
    // INTERNAL only: an existing canonical subject is needed by the server
    // account adapter. Do not expose it in frontend JSON/logs.
    subject:row.subject,
    rakan_pembangun:rakanKnown?row.rakan_lifetime===1:null,
    subscription_known:subscriptionKnown,
    subscription_expires_at:subscriptionKnown?row.subscription_expires_at:null,
    subscription_active:subscriptionKnown?(row.subscription_expires_at!==null&&row.subscription_expires_at>now):null,
    free_remaining:trialKnown?row.trial_remaining:null,
    // null means not proven; must NOT render as 0 or authorize a download.
    zip_daily_remaining:rakanKnown&&row.rakan_lifetime===1&&integer(row.zip_remaining,0,LIMIT)?row.zip_remaining:null
  };
}
export function publicContext(internal){
  if(!internal||internal.authenticated!==true)return {authenticated:false};
  // Allow-list output rather than spreading arbitrary internal fields.
  return {
    authenticated:true,
    rakan_pembangun:internal.rakan_pembangun,
    subscription_known:internal.subscription_known,
    subscription_expires_at:internal.subscription_expires_at,
    subscription_active:internal.subscription_active,
    free_remaining:internal.free_remaining,
    zip_daily_remaining:internal.zip_daily_remaining
  };
}

export function createAccountZipContract({db,resolveVerifiedArchive,clock=()=>Math.floor(Date.now()/1000)}){
  // No default archive resolver: client-supplied ID/URL/hash cannot prove a pack.
  if(!db||typeof db.prepare!=='function'||typeof db.batch!=='function'
     ||typeof resolveVerifiedArchive!=='function')throw new Error('adapter required');
  const bind=(sql,values)=>db.prepare(sql).bind(...values);
  const args=(session,now)=>{const t=dayInfo(now); return [session,now,t.day,t.start];};
  async function archive(key){
    const a=await resolveVerifiedArchive(key);
    if(!a||a.verified!==true||a.key!==key||typeof a.sha256!=='string'||!HEX64.test(a.sha256))return null;
    return a.sha256;
  }
  function validZipInput(payload){
    return exact(payload,['session','request_id','archive_key'])
      &&typeof payload.session==='string'&&HEX64.test(payload.session)
      &&typeof payload.request_id==='string'&&HEX64.test(payload.request_id)
      &&typeof payload.archive_key==='string'&&KEY.test(payload.archive_key);
  }
  return {
    async accountContext(payload){
      if(!exact(payload,['session'])||typeof payload.session!=='string'||!HEX64.test(payload.session))
        return {status:'denied'};
      try{
        const now=clock();
        const row=await bind(CONTEXT,args(payload.session,now)).first();
        const account=contextProjection(row,now);
        return account?{status:'ok',account}:{status:'denied'};
      }catch{
        return {status:'unavailable'}; // no secrets, SQL text or account IDs
      }
    },
    async reserveZip(payload){
      if(!validZipInput(payload))return {status:'denied'};
      try{
        const sha=await archive(payload.archive_key);
        if(!sha)return {status:'denied'};
        const now=clock();const values=[...args(payload.session,now),payload.request_id,payload.archive_key,sha];
        // D1 batch runs both statements in one transaction. The write is itself
        // conditional/atomic; status only interprets the outcome. The later claim
        // revalidates all authorization, so this hold is NOT a delivery token.
        const results=await db.batch([bind(RESERVE,values),bind(RESERVATION_STATUS,values.slice(0,5))]);
        if(results?.length!==2||results.some(r=>r?.success!==true||!Array.isArray(r.results)))throw Error('unconfirmed D1 result');
        const [insert,read]=results.map(r=>r.results);
        if(insert.length>1||read.length>1)throw Error('ambiguous result');
        const row=read[0];
        if(!row||!integer(row.remaining,0,LIMIT))return {status:'denied'};
        if(row.request_id!==null){
          const same=row.request_id===payload.request_id&&row.myt_day===values[2]
            &&row.session_digest===payload.session&&row.session_generation===row.active_generation
            &&row.archive_key===payload.archive_key&&row.archive_sha256===sha;
          if(!same)return {status:'conflict'};
          if(insert.length===1&&insert[0].request_id===payload.request_id&&row.delivery_claimed_at===null)
            return {status:'reserved',request_id:payload.request_id,day:values[2],archive_key:payload.archive_key,archive_sha256:sha,remaining:row.remaining};
          // Never allow a retry to create another reservation or give an extra
          // delivery. A later claim is separate and one-time; already claimed
          // may only reuse an existing exact secured artifact response, not
          // generate another signed URL.
          return {status:row.delivery_claimed_at===null?'already-reserved':'already-claimed',remaining:row.remaining};
        }
        return row.remaining===0?{status:'limit',remaining:0}:{status:'denied'};
      }catch{return {status:'unavailable'};}
    },
    async claimZip(payload){
      if(!validZipInput(payload))return {status:'denied'};
      try{
        const sha=await archive(payload.archive_key);
        if(!sha)return {status:'denied'};
        const now=clock();const values=[...args(payload.session,now),payload.request_id,payload.archive_key,sha];
        const got=await bind(CLAIM,values).first();
        return got?.request_id===payload.request_id
          ?{status:'claimed',request_id:payload.request_id,day:values[2],archive_key:payload.archive_key,archive_sha256:sha}
          :{status:'denied'};
      }catch{return {status:'unavailable'};}
    }
  };
}
