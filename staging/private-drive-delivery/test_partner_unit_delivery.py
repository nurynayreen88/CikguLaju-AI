import unittest
from hashlib import sha256
from unittest.mock import patch
from private_drive_assets import ApprovedBlob, Unavailable
from partner_unit_delivery import prepare_partner_unit_zip

DATA = b"ZIP fixture bytes only"
ENTRY = ApprovedBlob("isolatedFixtureId", "RPH Matematik Tahun 2.zip",
                     len(DATA), sha256(DATA).hexdigest())


class Source:
    def __init__(self, entries, status=200):
        self.entries = entries
        self.status_code = status

    def __enter__(self): return self
    def __exit__(self, *args): pass

    def get(self, url, **opts):
        self.entries.append("read")
        assert opts["allow_redirects"] is False
        return self

    def iter_content(self, chunk_size):
        yield DATA


class Tests(unittest.TestCase):
    def test_verified_bytes_before_existing_quota(self):
        calls = []
        with patch("partner_unit_delivery.resolve_unit_blob", return_value=ENTRY):
            r = self.invoke(calls, (True, True))
        with r.stream:
            self.assertEqual(r.stream.read(), DATA)
        self.assertEqual(r.status, "ready")
        self.assertEqual(calls, ["allow", "read", "allow", "quota"])

    def test_denied_revoked_failed_and_unconfigured_do_not_debit(self):
        for gates, configured, status, outcome, expected in (
            ((False,), True, 200, "denied", ["allow"]),
            ((True,False), True, 200, "denied", ["allow","read","allow"]),
            ((True,), False, 200, "unconfigured", ["allow"]),
            ((True,), True, 503, None, ["allow","read"]),
        ):
            calls = []
            with self.subTest(gates=gates,configured=configured,status=status), patch(
                "partner_unit_delivery.resolve_unit_blob", return_value=ENTRY if configured else None
            ):
                if outcome is None:
                    with self.assertRaises(Unavailable): self.invoke(calls, gates, status)
                else:
                    self.assertEqual(self.invoke(calls, gates, status).status,outcome)
                self.assertEqual(calls, expected)

    def test_limit_never_exposes_stream(self):
        calls = []
        with patch("partner_unit_delivery.resolve_unit_blob", return_value=ENTRY):
            self.assertIsNone(self.invoke(calls, (True,True), quota=False).stream)
        self.assertEqual(calls, ["allow","read","allow","quota"])

    def invoke(self, calls, gates, status=200, quota=True):
        gate = iter(gates)
        def allow():
            calls.append("allow")
            return next(gate)
        def reserve():
            calls.append("quota")
            return quota
        return prepare_partner_unit_zip({},selection=("kssr","2","MATH"),layout="tahun-unit",
            filename=ENTRY.filename,size=ENTRY.size,digest=ENTRY.digest,allow=allow,
            session_factory=lambda:Source(calls,status),reserve_once=reserve)
