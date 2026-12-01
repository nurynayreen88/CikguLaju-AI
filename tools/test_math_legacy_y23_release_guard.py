"""Default-off and QA_HOLD safeguards for the native Maths release adapter."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from web import math_legacy_y23_release as release

class ReleaseGuardTests(unittest.TestCase):
    def test_default_off_does_not_touch_runtime(self):
        self.assertFalse(release.install(object(),environ={}))
        self.assertFalse(release.install(object(),environ={release.FLAG:"0"}))
    def test_actual_hold_cannot_activate_even_with_matching_pin(self):
        root=Path(__file__).resolve().parents[1]
        data=(root/release.MANIFEST).read_bytes()
        manifest=json.loads(data)
        self.assertEqual(manifest["status"],"QA_HOLD")
        with self.assertRaisesRegex(ValueError,"not approved"):
            release.install(object(),root=root,environ={
                release.FLAG:"1",release.PIN:hashlib.sha256(data).hexdigest()})
    def test_pin_mismatch_cannot_activate(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            path=root/release.MANIFEST
            path.parent.mkdir(parents=True)
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError,"pin mismatch"):
                release.install(object(),root=root,environ={release.FLAG:"1",release.PIN:"0"*64})
    def test_approved_label_alone_cannot_activate(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            path=root/release.MANIFEST
            path.parent.mkdir(parents=True)
            data=json.dumps({"status":"APPROVED_FOR_RELEASE","ready":True,"expected":release.EXPECTED}).encode()
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError,"conditions incomplete"):
                release.install(object(),root=root,environ={release.FLAG:"1",release.PIN:hashlib.sha256(data).hexdigest()})
if __name__=="__main__":
    unittest.main()
