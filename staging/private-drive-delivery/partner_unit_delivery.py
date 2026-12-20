"""Opt-in staging contract. Not mounted in the app.

Existing partner route must still check Origin, SKU, approval and account.
The configured path returns same-origin ZIP bytes and never returns Drive URLs.
A separate paid order path must not call this partner quota routine.
"""
from dataclasses import dataclass

from private_drive_assets import Unavailable, verified_stream
from private_drive_unit_registry import resolve_unit_blob


@dataclass
class PreparedPartnerZip:
    status: str
    blob: object = None
    stream: object = None


def prepare_partner_unit_zip(registry, *, selection, layout, filename, size,
                             digest, allow, session_factory, reserve_once):
    """Prepare the existing partner button's response after its request checks.

    allow() checks current account eligibility and resolved product readiness; it
    must not debit any quota. reserve_once() is the existing authoritative atomic
    debit, bound by the caller to this account and its retry/invocation identity.
    This helper does not enable a parallel quota, a public link or a fallback
    after an opted-in read fails. Caller must close or send successful streams.
    """
    if allow() is not True:
        return PreparedPartnerZip("denied")
    blob = resolve_unit_blob(registry, selection, layout, filename, size, digest)
    if blob is None:
        return PreparedPartnerZip("unconfigured")
    with session_factory() as session:
        stream = verified_stream(blob, session)
    try:
        if allow() is not True:
            stream.close()
            return PreparedPartnerZip("denied")
        reservation = reserve_once()
        if reservation is False:
            stream.close()
            return PreparedPartnerZip("limit")
        if reservation is not True:
            raise Unavailable("Bahan belum tersedia")
        return PreparedPartnerZip("ready", blob, stream)
    except BaseException:
        stream.close()
        raise
