"""Disabled-by-default adapter for securely resuming an existing Telegram account.

A web route must provide its verified origin and a cookie-bound, one-use CSRF
challenge, check limits, and pass this adapter no user-controlled lookup backend.
The existing repository verifier remains the authority for provider proof.
"""
from dataclasses import dataclass

from web_v1_telegram_login import verify_telegram_login


@dataclass(frozen=True)
class MigratedTelegram:
    uid: int
    subject: str
    enabled: bool
    rakan: bool


def begin_existing_telegram_recovery(*, claim, challenge, bot_token, lookup,
                                     consume_and_prepare, max_age=300, now=None):
    """No registration, email overwrite, grant minting or cookie issuance.

    consume_and_prepare must atomically consume the existing browser challenge
    and proof fingerprint, confirm the same active subject, and prepare a
    one-use setup handoff for the trusted route. All returned reasons are
    intentionally generic to avoid leaking customer membership.
    """
    if (not isinstance(claim, dict) or type(claim.get('hash')) is not str
            or not isinstance(challenge, str) or not 24 <= len(challenge) <= 128
            or type(max_age) is not int or not 1 <= max_age <= 300):
        return False
    uid = verify_telegram_login(claim, bot_token, now=now, max_age_seconds=max_age)
    if type(uid) is not int or not 0 < uid < 10**18:
        return False
    try:
        account = lookup(uid)
        if (not isinstance(account, MigratedTelegram) or account.uid != uid
            or account.enabled is not True or account.rakan is not True
            or not isinstance(account.subject, str) or not account.subject):
            return False
        return consume_and_prepare(challenge, claim["hash"].lower(), account) is True
    except (OSError, TypeError, ValueError, RuntimeError):
        return False
