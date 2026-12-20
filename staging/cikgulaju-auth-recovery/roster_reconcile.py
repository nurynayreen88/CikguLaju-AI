"""Audit a private, server-supplied migration manifest without writing accounts.

Snapshots supplied to this module must have already excluded service/guest rows
and must identify source accounts by canonical immutable ID. No password inputs.
"""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Source:
    subject: str
    origin: str
    verified_email_flag: bool
    rakan_lifetime_flag: bool


@dataclass(frozen=True)
class Pending:
    subject: str
    scope: str
    requirement: str


def reconcile(rows, staged_subjects):
    """Produce a read-only plan; do not disable or replace legacy access."""
    expected = set()
    new_subjects = []
    email_enrolment = []
    pending_telegram = []
    for row in rows:
        if (not isinstance(row, Source) or not re.fullmatch(r'[1-9][0-9]{0,18}', row.subject)
            or row.origin not in {'telegram','web'} or type(row.verified_email_flag) is not bool
            or type(row.rakan_lifetime_flag) is not bool or row.subject in expected):
            raise ValueError('Unverified or duplicate migration account')
        uid = int(row.subject)
        if ((row.origin == 'telegram') != (uid < 10**18)) or uid > 2**63-1:
            raise ValueError('Conflicting immutable account origin')
        expected.add(row.subject)
        if row.subject not in staged_subjects:
            new_subjects.append(row.subject)
        if row.rakan_lifetime_flag:
            if row.verified_email_flag:
                email_enrolment.append(row.subject)
            else:
                pending_telegram.append(Pending(
                    row.subject, 'rakan-download',
                    'verified-telegram-control-or-admin-approved-ownership'))
    return {
        'missing_in_stage': frozenset(new_subjects),
        'unexpected_in_stage_review_only': frozenset(staged_subjects) - expected,
        'rakan_email_enrolment': frozenset(email_enrolment),
        'rakan_ownership_pending': tuple(pending_telegram),
    }
