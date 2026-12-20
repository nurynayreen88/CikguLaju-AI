"""Scoped access to one already-approved Transisi order. No payment/admin capability."""
import re
from uuid import UUID

from itsdangerous import BadData, URLSafeSerializer

PREFIX = 'paid1:'
_REVISION = re.compile(r'[a-f0-9]{32}')


def _codec(key):
    if not key:
        raise ValueError('Missing signing key')
    return URLSafeSerializer(key, salt='CikguLaju Transisi approved order link v1')


def encode(key, item):
    if item.get('status') != 'approved':
        raise ValueError('Order not approved')
    order_id = UUID(str(item['id']))
    rev = item['revision']
    if not isinstance(rev, str) or not _REVISION.fullmatch(rev):
        raise ValueError('Invalid order revision')
    return PREFIX + _codec(key).dumps([order_id.hex, rev])


def decode(key, token):
    if not isinstance(token, str) or not token.startswith(PREFIX) or len(token) > 240:
        raise ValueError('Not a paid order link')
    try:
        pair = _codec(key).loads(token[len(PREFIX):])
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError('Bad payload')
        order_id, rev = pair
        if not isinstance(order_id, str) or not isinstance(rev, str):
            raise ValueError('Bad payload')
        if not _REVISION.fullmatch(order_id) or not _REVISION.fullmatch(rev):
            raise ValueError('Bad payload')
        return UUID(hex=order_id), rev
    except BadData as exc:
        raise ValueError('Invalid paid order link') from exc
