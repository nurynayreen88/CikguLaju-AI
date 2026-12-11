"""The catalog can verify eligibility without loading the document renderer."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import builtins
from web import rpt_dlp_native_pins, rpt_native_word_batch as word


class DlpLightweightEligibility(TestCase):
    def test_pin_verification_does_not_import_renderer(self):
        original_import=builtins.__import__
        def reject_renderer(module,*args,**kwargs):
            if module == "tools.build_rpt_dlp_native_20261126":
                raise AssertionError("The catalogue imported the renderer")
            return original_import(module,*args,**kwargs)

        with TemporaryDirectory() as temp:
            path=Path(temp)/"fixture.pdf"
            path.write_bytes(b"approved source fixture")
            with patch.object(builtins,"__import__",side_effect=reject_renderer), \
                 patch.object(word,"enabled",return_value=True), \
                 patch("rpt_2027.dlp.documents.document_path",return_value=path), \
                 patch.dict(rpt_dlp_native_pins.PINS,{"science_dlp:2":sha256(path.read_bytes()).hexdigest()}):
                self.assertTrue(word.eligible_dlp("science_dlp",2,root=temp))
                path.write_bytes(b"changed bytes")
                self.assertFalse(word.eligible_dlp("science_dlp",2,root=temp))
                self.assertFalse(word.eligible_dlp("science_dlp",1,root=temp))
