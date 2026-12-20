// Thin internal adapter for a Cloudflare D1 binding. Not a public request handler.
// Callers pass digests of high-entropy tokens and a library-created password hash.
// Existing identities/grants are seeded only through separately verified provisioning.
export function recoveryStore(db) {
  if (!db || typeof db.prepare !== 'function') throw new Error('D1 unavailable');
  const query = (sql, ...values) => db.prepare(sql).bind(...values);
  return {
    // Internal only, never select a subject from a user-provided role or email claim.
    issueInvite(subject, digest, expires) {
      return query(
        'UPDATE pilot_account SET invite_digest=?, invite_expires=? WHERE subject=? AND enabled=1 RETURNING subject',
        digest, expires, subject).first();
    },
    // Atomic single-use commit; concurrent or obsolete codes fail without updating.
    consumeInvite(digest, hash, now) {
      return query(
        `UPDATE pilot_account
          SET password_hash=?, generation=generation+1, invite_digest=NULL, invite_expires=NULL
          WHERE invite_digest=? AND invite_expires>? AND enabled=1 RETURNING subject,generation`,
        hash, digest, now).first();
    },
    accountForLogin(emailKey) {
      return query(
        'SELECT subject,password_hash,generation FROM pilot_account WHERE email_key=? AND enabled=1 AND password_hash IS NOT NULL',
        emailKey).first();
    },
    // The generation must be the one whose password passed verification, not re-read later.
    async openSession(subject, generation, digest, expires) {
      const result=await query(
        `INSERT INTO pilot_session(digest,subject,generation,expires)
          SELECT ?,subject,generation,? FROM pilot_account
          WHERE subject=? AND generation=? AND enabled=1 AND password_hash IS NOT NULL`,
        digest, expires, subject, generation).run();
      return result.success === true && result.meta.changes === 1;
    },
    // Recheck the session, its account and the specific requested grant in one statement.
    authorize(digest, scope, now) {
      return query(
        `SELECT a.subject FROM pilot_session s JOIN pilot_account a
           ON s.subject=a.subject AND s.generation=a.generation AND a.enabled=1
         JOIN pilot_grant g ON g.subject=a.subject AND g.scope=? AND g.revoked_at IS NULL
         WHERE s.digest=? AND s.expires>? AND (g.expires IS NULL OR g.expires>?)`,
        scope, digest, now, now).first();
    },
    async signOut(digest) {
      await query('DELETE FROM pilot_session WHERE digest=?',digest).run();
    }
  };
}
