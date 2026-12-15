"""Public synthetic tests: no teacher data or private RPT files required."""
from hashlib import sha256
from io import BytesIO
import sys
from types import ModuleType
import unittest
from unittest.mock import patch
from zipfile import ZipFile

def fixture(name, **attrs):
    stub = ModuleType(name)
    stub.__dict__.update(attrs)
    return stub


stubs = {
    "web.ppki_pi_duration_release": fixture("web.ppki_pi_duration_release", read_private_publication=lambda *_: None),
    "web.rpt_kssr_bm_private_storage": fixture("web.rpt_kssr_bm_private_storage", NoRedirects=object,
                                               _server_settings=lambda _: ("https://fixture.invalid", "fixture")),
    "web.kp2027_pj_private_web": fixture("web.kp2027_pj_private_web", NoRedirects=object,
                                        _settings=lambda _: None, _headers=lambda _: None),
}
with patch.dict(sys.modules, stubs):
    from web import rpt_kp2027_core_allocation as allocation
    from web import rpt_kp2027_core_transisi as core


class Allocation(unittest.TestCase):
    def fake_bundle(self):
        idx = {"subjects": {}}
        out = BytesIO()
        with ZipFile(out, "w") as z:
            for subject in allocation.SUBJECTS:
                idx["subjects"][subject] = {}
                for fmt, magic in allocation.FORMATS.items():
                    sample = magic + subject.encode()
                    idx["subjects"][subject][fmt] = [sha256(sample).hexdigest(), len(sample)]
                    z.writestr(f"{subject}.{fmt}", sample)
        raw = out.getvalue()
        idx.update(bytes=len(raw), sha256=sha256(raw).hexdigest())
        return idx, raw

    def test_exact_bundle_and_bad_bytes(self):
        idx, raw = self.fake_bundle()
        pair = allocation._validated(raw, idx)
        self.assertEqual(set(pair), allocation.SUBJECTS)
        self.assertEqual(sum(len(v) for v in pair.values()), 6)
        changed = raw[:-1] + bytes([raw[-1] ^ 1])
        with self.assertRaises(ValueError):
            allocation._validated(changed, idx)

    def test_preview_and_missing_marker_never_read_new_bundle(self):
        for mode in (None, ("preview", 12)):
            with patch.object(allocation, "read_private_publication", return_value=mode), patch.object(allocation, "_bundle") as read:
                self.assertIsNone(allocation.candidate({}, "matematik"))
                read.assert_not_called()

    def test_failed_candidate_uses_existing_source(self):
        with patch.object(allocation, "candidate", side_effect=ValueError("bad candidate")), patch.object(core, "_candidate_pair", return_value={"pdf": b"older"}) as original:
            self.assertEqual(core.document({"account_backend": "supabase"}, "bahasa_melayu", "pdf", ("", "", "", None)), b"older")
            original.assert_called_once()

    def test_pins_only_revise_three_sk_subjects(self):
        _, idx = allocation._index()
        self.assertEqual(set(idx["subjects"]), {"bahasa_melayu", "matematik", "alam_dan_manusia"})
        self.assertIsNone(allocation.candidate({}, "pendidikan_moral"))


if __name__ == "__main__":
    unittest.main()
