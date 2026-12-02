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
    def test_hold_cannot_activate_even_with_matching_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            path=root/release.MANIFEST
            path.parent.mkdir(parents=True)
            data=json.dumps({"status":"QA_HOLD","ready":False}).encode()
            path.write_bytes(data)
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
        manifest["approved_lesson_ids"]=[f"MT2-PDP-{n:03d}" for n in range(1,11)]
        manifest["release_conditions"]={k:True for k in release.CONDITIONS}
        manifest.pop("startup_native_review",None)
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

    def test_startup_review_failure_rolls_back(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            env=self.synthetic_reviewed_fixture(root)
            path=root/release.MANIFEST
            manifest=json.loads(path.read_bytes())
            manifest["release_conditions"]["native_authenticated_review"]=False
            manifest["startup_native_review"]=True
            data=json.dumps(manifest).encode()
            path.write_bytes(data)
            env[release.PIN]=hashlib.sha256(data).hexdigest()
            db=root/"fixture.db";db.touch()
            originals={name:object() for name in release.HOOKS}
            runtime=SimpleNamespace(CIKGULAJU_DB_V2600_ACTIVE=True,DB_PATH=str(db),**originals)
            with patch("web.math_legacy_y23_candidate_runtime.install_year2_candidate"), patch("web.math_legacy_y23_premium_header.install_private_header"), patch.object(release,"restrict_installed_hooks"), patch("web.math_y2_batch01_preflight.verify_delivery",return_value=False):
                with self.assertRaisesRegex(RuntimeError,"Native release smoke failed"):
                    release.install(runtime,root=root,environ=env)
            for name,value in originals.items():self.assertIs(getattr(runtime,name),value)

    def test_batch_scope_and_original_fallback(self):
        allowed=release.batch_lesson_ids({"approved_lesson_ids":[f"MT2-PDP-{n:03d}" for n in range(1,11)]})
        for ids in ([],["MT2-PDP-001"]*10,[f"MT2-PDP-{n:03d}" for n in range(2,12)]):
            with self.assertRaises(ValueError):
                release.batch_lesson_ids({"approved_lesson_ids":ids})
        before=[{"pdp_sequence_code":f"MT2-PDP-{n:03d}","version":"old"} for n in range(1,112)]
        after=[{**r,"version":"new"} for r in before]
        runtime=SimpleNamespace()
        def writer(tag):
            return lambda state,*a,**kw: (tag,runtime._dedup_standard_lines_v25216("text"))
        original={"_math_sk_y2_rph_rows":lambda *a,**kw: before,
                  "_dedup_standard_lines_v25216":lambda value:"old:"+value,
                  "_rph_rows":writer("old-rows"),"create_word_file":writer("old-word"),
                  "create_pdf_file":writer("old-pdf")}
        installed={"_math_sk_y2_rph_rows":lambda *a,**kw: after,
                   "_dedup_standard_lines_v25216":lambda value:"new:"+value,
                   "_rph_rows":writer("new-rows"),"create_word_file":writer("new-word"),
                   "create_pdf_file":writer("new-pdf")}
        for key,value in installed.items():setattr(runtime,key,value)
        release.restrict_installed_hooks(runtime,original,allowed)
        rows=runtime._math_sk_y2_rph_rows("Tahun 2","Matematik")
        self.assertEqual(rows,after[:10]+before[10:])
        self.assertEqual(runtime._math_sk_y2_rph_rows("Tahun 3","Matematik"),before)
        base={"task":"rph","year":"Tahun 2","subject":"Matematik","pdp_sequence_code":"MT2-PDP-010"}
        for name,suffix in (("_rph_rows","rows"),("create_word_file","word"),("create_pdf_file","pdf")):
            fn=getattr(runtime,name)
            self.assertEqual(fn(base),("new-"+suffix,"new:text"))
            for changes in ({"pdp_sequence_code":"MT2-PDP-011"},{"year":"Tahun 3"},{"subject":"Sains"},{"task":"worksheet"}):
                self.assertEqual(fn({**base,**changes}),("old-"+suffix,"old:text"))
        self.assertEqual(runtime._dedup_standard_lines_v25216("text"),"old:text")

class ConverterGuardTests(unittest.TestCase):
    def test_remote_opt_in_and_exact_word_payload(self):
        from web import math_legacy_y23_premium_header as header
        from web import rpt_word_master_remote as remote
        from unittest.mock import MagicMock
        fake_fitz=MagicMock()
        fake_fitz.open.return_value.__enter__.return_value=[
            SimpleNamespace(rect=SimpleNamespace(width=595.28,height=841.89))]
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"lesson.docx"
            path.write_bytes(b"exact synthetic Word")
            with patch("shutil.which",return_value=None), patch.dict("sys.modules",{"fitz":fake_fitz}), patch.object(remote,"convert",return_value=b"synthetic PDF") as convert:
                with patch.dict("os.environ",{"CIKGULAJU_MATH_Y2_REMOTE_CONVERTER":"0"}):
                    with self.assertRaisesRegex(RuntimeError,"unavailable"):
                        header.word_to_pdf(path)
                convert.assert_not_called()
                with patch.dict("os.environ",{"CIKGULAJU_MATH_Y2_REMOTE_CONVERTER":"1"}):
                    with patch.object(remote,"configured",return_value=False):
                        with self.assertRaisesRegex(RuntimeError,"not configured"):
                            header.word_to_pdf(path)
                    convert.assert_not_called()
                    with patch.object(remote,"configured",return_value=True):
                        output=Path(header.word_to_pdf(path))
                        convert.assert_called_once_with(b"exact synthetic Word",1,timeout=90)
                        self.assertEqual(output.read_bytes(),b"synthetic PDF")
                        output.unlink()
                        fake_fitz.open.return_value.__enter__.return_value=[]
                        with self.assertRaisesRegex(ValueError,"geometry"):
                            header.word_to_pdf(path)
                        self.assertFalse(output.exists())
                        convert.side_effect=RuntimeError("synthetic conversion error")
                        with self.assertRaisesRegex(RuntimeError,"synthetic conversion error"):
                            header.word_to_pdf(path)
                        self.assertFalse(output.exists())
                        self.assertFalse(path.with_suffix(".pdf.tmp").exists())

    def test_native_pdf_uses_original_writer_without_conversion(self):
        from web import math_legacy_y23_premium_header as header
        from unittest.mock import Mock
        runtime=SimpleNamespace(create_word_file=Mock(),create_pdf_file=Mock(return_value="native"))
        prepare=Mock(side_effect=lambda rt,s,txt:(s,txt+" reviewed"))
        state={"task":"rph","subject":"Matematik","year":"Tahun 2","pdp_sequence_code":"MT2-PDP-003"}
        with patch.object(header,"word_to_pdf") as converter:
            header.install_private_header(runtime,private_qa=True,prepare_input=prepare,native_pdf=True)
            self.assertEqual(runtime.create_pdf_file(state,"source",123),"native")
            prepare.assert_called_once_with(runtime,state,"source")
            converter.assert_not_called()

    def test_scope_and_cleanup_without_native_pdf_fallback(self):
        from web import math_legacy_y23_premium_header as header
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"lesson.docx"
            def writer(*args):
                path.write_bytes(b"synthetic Word")
                return str(path)
            runtime=SimpleNamespace(create_word_file=Mock(side_effect=writer),
                                    create_pdf_file=Mock(return_value="legacy"))
            original_pdf=runtime.create_pdf_file
            state={"task":"rph","subject":"Matematik","year":"Tahun 2",
                   "pdp_sequence_code":"MT2-PDP-001"}
            with patch.object(header,"emphasize_word_header",side_effect=lambda raw:raw), patch.object(header,"word_to_pdf",side_effect=RuntimeError("synthetic fail")) as converter:
                header.install_private_header(runtime,private_qa=True)
                with self.assertRaisesRegex(RuntimeError,"synthetic fail"):
                    runtime.create_pdf_file(state,"",123)
                self.assertFalse(path.exists())
                converter.assert_called_once_with(str(path))
                original_pdf.assert_not_called()
                for changes in ({"year":"Tahun 3"},{"subject":"Sains"},{"task":"worksheet"},
                                {"pdp_sequence_code":"MT2-PDP-112"}):
                    self.assertEqual(runtime.create_pdf_file({**state,**changes},"",123),"legacy")
                self.assertEqual(original_pdf.call_count,4)

if __name__=="__main__":
    unittest.main()
