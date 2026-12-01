"""Admin summary of registration, Pioneer, subscriptions and referrals.
Read-only; no entitlement changes and no destructive migrations.
"""
from admin_usage_stats import initialize, summary, analytics_excluded_ids
from admin_usage_telegram import format_usage_summary

def customer_business_counts(sb_request, excluded, now=None):
    """Read-only, paginated counts, with both referral parties filtered."""
    from datetime import datetime, timezone
    from urllib.parse import urlencode
    now = now or datetime.now(timezone.utc)
    excluded = {str(uid) for uid in excluded}
    specs = {
        'subscriptions': ('subscriptions', 'telegram_user_id',
                          {'status': 'eq.active', 'expires_at': 'gt.' + now.isoformat()}),
        'referral_signups': ('referral_signups', 'referred_user_id',
                             {}),
        'referral_rewards': ('referral_point_events', 'id', {}),
    }
    result = {}
    for key, (table, order, conditions) in specs.items():
        columns = ('telegram_user_id',) if key == 'subscriptions' else (
            'referrer_user_id', 'referred_user_id')
        filters = {col: 'not.in.(' + ','.join(sorted(excluded)) + ')'
                   for col in columns} if excluded else {}
        try:
            total = offset = 0
            while True:
                params = {'select': ','.join(dict.fromkeys((*columns, order))),
                          'order': order + '.asc', 'limit': 500, 'offset': offset,
                          **conditions, **filters}
                rows = sb_request('GET', table + '?' + urlencode(params))
                if not isinstance(rows, list) or len(rows) > 500:
                    raise RuntimeError('Incomplete customer analytics')
                total += sum(all(str(row[col]) not in excluded for col in columns)
                             for row in rows)
                if len(rows) < 500:
                    break
                offset += len(rows)
                if offset > 100000:
                    raise RuntimeError('Customer analytics report limit exceeded')
            result[key] = total
        except Exception:
            result[key] = None
    return result


def show_business_usage(cid, is_admin, db_factory, send, registered_users, sb_request):
    if not is_admin(cid):
        return send(cid, '⛔ Panel ini hanya untuk admin CikguLaju.')
    excluded = analytics_excluded_ids() | {str(cid)}
    con = db_factory()
    try:
        initialize(con)
        stats = summary(con, excluded_ids=excluded)
    finally:
        con.close()
    # Supabase is the durable source for confirmed RPH deliveries.
    try:
        deliveries = sb_request('GET', 'admin_rph_deliveries?select=telegram_user_id,subject,created_at') or []
        deliveries = [row for row in deliveries if str(row['telegram_user_id']) not in excluded]
        from collections import Counter
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        unique_rph = {str(row['telegram_user_id']) for row in deliveries}
        stats['rph_success'] = len(deliveries)
        stats['users_with_rph'] = len(unique_rph)
        stats['tracked_users'] = len(unique_rph | set()) if not stats['tracked_users'] else max(stats['tracked_users'],len(unique_rph))
        stats['active_without_rph'] = max(0,stats['tracked_users'] - stats['users_with_rph'])
        subjects = Counter(str(row['subject']) for row in deliveries if row.get('subject'))
        stats['top_subjects'] = subjects.most_common(10)
    except Exception as exc:
        print('ADMIN DURABLE RPH SUMMARY WARNING:', repr(exc), flush=True)
    # Registered users come from the existing persistent directory, not event logs.
    try:
        total_users = sum(str(row['chat_id']) not in excluded for row in registered_users())
        registered = f'<b>{total_users}</b>'
    except Exception as exc:
        print('ADMIN REGISTRATION COUNT WARNING:', repr(exc), flush=True)
        registered = '<i>Tidak dapat disemak</i>'
    # Count confirmed Pioneer entitlements only; never count pending receipts.
    try:
        # Report-only count; never modify the operational availability RPC.
        count = 0
        offset = 0
        while True:
            rows = sb_request('GET', 'pioneer_entitlements?select=telegram_user_id&revoked_at=is.null&order=telegram_user_id.asc&limit=500&offset=' + str(offset)) or []
            count += sum(str(row['telegram_user_id']) not in excluded for row in rows)
            if len(rows) < 500:
                break
            offset += len(rows)
        pioneers = f'<b>{count}</b>'
    except Exception as exc:
        print('ADMIN PIONEER COUNT WARNING:', repr(exc), flush=True)
        pioneers = '<i>Tidak dapat disemak</i>'
    business = customer_business_counts(sb_request, excluded)
    def display(key):
        value = business[key]
        return f'<b>{value}</b>' if value is not None else '<i>Tidak dapat disemak</i>'
    lines = format_usage_summary(stats).split('\n')
    lines[2:2] = [
        f'👥 Jumlah pengguna berdaftar: {registered}',
        f'🏆 Pioneer aktif (disahkan): {pioneers}',
        f'💳 Langganan aktif: {display("subscriptions")}',
        f'🔗 Pendaftaran referral: {display("referral_signups")}',
        f'📊 Rekod ganjaran referral: {display("referral_rewards")}',
        'Akaun admin dan ujian dalaman dikecualikan daripada analitik pengguna.',
        ''
    ]
    # Clarify the event-based count so it is not mistaken for total registration.
    message = '\n'.join(lines)
    return send(cid, message, kb=[
        [{'text':'🔄 Muat Semula','callback_data':'admin_usage_stats'}],
        [{'text':'⬅️ Kembali ke Admin','callback_data':'admin_panel'}]
    ])
