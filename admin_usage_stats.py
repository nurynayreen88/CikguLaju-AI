"""Non-destructive usage-event storage for CikguLaju admin analytics.

Integrate explicitly at existing bot handlers; importing this module does not
change the database or register routes.
"""
import sqlite3
import os
import re
from datetime import datetime, timedelta, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin_usage_events (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 telegram_user_id TEXT NOT NULL,
 event_type TEXT NOT NULL CHECK(event_type IN ('bot_active','rph_success','rph_failed')),
 subject TEXT,
 grade TEXT,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS admin_usage_delivery_keys (
 telegram_message_key TEXT PRIMARY KEY,
 recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_admin_usage_events_time
 ON admin_usage_events(created_at);
CREATE INDEX IF NOT EXISTS idx_admin_usage_events_user_time
 ON admin_usage_events(telegram_user_id, created_at);
"""

def initialize(connection: sqlite3.Connection):
    """Add tables without dropping or changing existing tables."""
    connection.executescript(SCHEMA)

def record_event(connection, user_id, event_type, subject=None, grade=None, when=None):
    if event_type not in ('bot_active', 'rph_success', 'rph_failed'):
        raise ValueError('Unsupported usage event')
    instant = when or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        raise ValueError('Event timestamp must include timezone')
    stamp = instant.astimezone(timezone.utc).isoformat()
    connection.execute(
        'INSERT INTO admin_usage_events '
        '(telegram_user_id,event_type,subject,grade,created_at) VALUES (?,?,?,?,?)',
        (str(user_id), event_type, subject, grade, stamp),
    )
    connection.commit()

def analytics_excluded_ids(environ=None):
    """Read configured internal IDs; this function never grants access."""
    source = os.environ if environ is None else environ
    result = set()
    for key in ("ADMIN_CHAT_ID", "CIKGULAJU_WEB_ADMIN_IDS",
                "CIKGULAJU_ANALYTICS_EXCLUDED_IDS"):
        raw = source.get(key, "").strip()
        if not raw:
            continue
        parts = [part.strip() for part in raw.split(",")]
        if any(not re.fullmatch(r"[1-9][0-9]{0,17}", part) for part in parts):
            raise ValueError("Invalid analytics exclusion configuration")
        result.update(parts)
    return result


def summary(connection, now=None, excluded_ids=None):
    """Counts are based only on recorded events, not inferred history."""
    excluded = sorted(analytics_excluded_ids() if excluded_ids is None
                      else {str(uid) for uid in excluded_ids})
    where = (' WHERE telegram_user_id NOT IN (' + ','.join('?' for _ in excluded) + ')'
             if excluded else '')
    cte = 'WITH customer_events AS (SELECT * FROM admin_usage_events' + where + ') '
    def query(sql, params=()):
        return connection.execute(cte + sql, (*excluded, *params))
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError('Summary timestamp must include timezone')
    now = now.astimezone(timezone.utc)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    def unique_since(since):
        return query(
            'SELECT COUNT(DISTINCT telegram_user_id) FROM customer_events '
            'WHERE created_at >= ? AND created_at <= ?',
            (since.isoformat(), now.isoformat()),
        ).fetchone()[0]
    counts = dict(query(
        'SELECT event_type, COUNT(*) FROM customer_events GROUP BY event_type'
    ).fetchall())
    subjects = query(
        "SELECT subject, COUNT(*) AS total FROM customer_events "
        "WHERE event_type='rph_success' AND subject IS NOT NULL "
        "GROUP BY subject ORDER BY total DESC, subject ASC LIMIT 10"
    ).fetchall()
    # User conversion is derived from recorded events, not inferred from signups.
    user_counts = query(
        "SELECT COUNT(DISTINCT telegram_user_id) FROM customer_events"
    ).fetchone()[0]
    successful_users = query(
        "SELECT COUNT(DISTINCT telegram_user_id) FROM customer_events "
        "WHERE event_type='rph_success'"
    ).fetchone()[0]
    active_without_rph = query(
        "SELECT COUNT(DISTINCT a.telegram_user_id) FROM customer_events a "
        "WHERE a.event_type='bot_active' AND NOT EXISTS ("
        "SELECT 1 FROM customer_events b WHERE b.telegram_user_id=a.telegram_user_id "
        "AND b.event_type='rph_success')"
    ).fetchone()[0]
    return {
        'tracked_users': user_counts,
        'users_with_rph': successful_users,
        'active_without_rph': active_without_rph,
        'active_today': unique_since(day),
        'active_7d': unique_since(now - timedelta(days=7)),
        'active_30d': unique_since(now - timedelta(days=30)),
        'rph_success': counts.get('rph_success', 0),
        'rph_failed': counts.get('rph_failed', 0),
        'top_subjects': subjects,
    }

def record_confirmed_delivery(connection, user_id, telegram_message_id, subject=None, grade=None):
    """Exactly once per Telegram chat/message; atomic with the event insert.

    Returns True if recorded, False if this Telegram message was already seen.
    """
    if telegram_message_id is None:
        return False
    if connection.in_transaction:
        raise sqlite3.OperationalError(
            'Delivery recording requires a fresh database connection')
    key = f'{user_id}:{telegram_message_id}'
    stamp = datetime.now(timezone.utc).isoformat()
    with connection:
        inserted = connection.execute(
            'INSERT OR IGNORE INTO admin_usage_delivery_keys '
            '(telegram_message_key, recorded_at) VALUES (?,?)', (key, stamp)
        ).rowcount
        if not inserted:
            return False
        connection.execute(
            'INSERT INTO admin_usage_events '
            '(telegram_user_id,event_type,subject,grade,created_at) VALUES (?,?,?,?,?)',
            (str(user_id), 'rph_success', subject, grade, stamp),
        )
    return True

def record_daily_active(connection, user_id, when=None):
    """Record only the first activity per user per UTC date."""
    instant = when or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        raise ValueError('Activity timestamp must include timezone')
    stamp = instant.astimezone(timezone.utc).isoformat()
    day = stamp[:10]
    if connection.in_transaction:
        raise sqlite3.OperationalError(
            'Daily activity recording requires a fresh database connection')
    with connection:
        connection.execute('BEGIN IMMEDIATE')
        inserted = connection.execute(
            "INSERT INTO admin_usage_events "
            "(telegram_user_id,event_type,subject,grade,created_at) "
            "SELECT ?, 'bot_active', NULL, NULL, ? "
            "WHERE NOT EXISTS (SELECT 1 FROM admin_usage_events "
            "WHERE telegram_user_id=? AND event_type='bot_active' "
            "AND substr(created_at,1,10)=?)",
            (str(user_id), stamp, str(user_id), day),
        ).rowcount
    return bool(inserted)
