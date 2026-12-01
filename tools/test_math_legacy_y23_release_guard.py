"""Default-off and QA_HOLD safeguards for the native Maths release adapter."""
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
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
    def synthetic_reviewed_fixture(self, root):
        # Test fixture only: real manifest remains QA_HOLD and is never edited.
        import shutil
        source=Path(__file__).resolve().parents[1]
        manifest=json.loads((source/release.MANIFEST).read_bytes())
        for name in manifest["candidate_git_blobs"]:
            target=root/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/name,target)
        manifest["status"]="APPROVED_FOR_RELEASE"
        manifest["ready"]=True
        manifest["release_conditions"]={k:True for k in release.CONDITIONS}
        manifest["combined_evidence"]={"status":"PASS"}
        manifest["header_evidence"]={"status":"PASS"}
        path=root/release.MANIFEST
        path.parent.mkdir(parents=True,exist_ok=True)
        data=json.dumps(manifest).encode()
        path.write_bytes(data)
        return {release.FLAG:"1",release.PIN:hashlib.sha256(data).hexdigest()}

    def test_exact_blobs_accept_only_untampered_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            env=self.synthetic_reviewed_fixture(root)
            self.assertEqual(release.reviewed_manifest(root,env)["expected"],release.EXPECTED)
            target=root/"web/math_legacy_y23_premium_header.py"
            target.write_bytes(target.read_bytes()+b"\n# tampered")
            with self.assertRaisesRegex(ValueError,"candidate hash mismatch"):
                release.reviewed_manifest(root,env)

    def test_partial_install_rolls_back_all_five_hooks(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            env=self.synthetic_reviewed_fixture(root)
            db=root/"fixture.db"
            db.touch()
            originals={name:object() for name in release.HOOKS}
            runtime=SimpleNamespace(CIKGULAJU_DB_V2600_ACTIVE=True,
                DB_PATH=str(db),**originals)
            def partial_install(runtime,*args,**kwargs):
                for name in release.HOOKS[:3]:
                    setattr(runtime,name,object())
            def fail_header(runtime,*args,**kwargs):
                for name in release.HOOKS[3:]:
                    setattr(runtime,name,object())
                raise RuntimeError("synthetic header failure")
            with patch("web.math_legacy_y23_candidate_runtime.install_year2_candidate",side_effect=partial_install), patch("web.math_legacy_y23_premium_header.install_private_header",side_effect=fail_header):
                with self.assertRaisesRegex(RuntimeError,"synthetic header failure"):
                    release.install(runtime,root=root,environ=env)
            for name,value in originals.items():
                self.assertIs(getattr(runtime,name),value)
            self.assertEqual(db.read_bytes(),b"")

if __name__=="__main__":
    unittest.main()
