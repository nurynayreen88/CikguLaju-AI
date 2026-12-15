import json
import os
import unittest
from unittest.mock import patch

from web.ppki_release_env import BUNDLE, release_setting

FLAG = "CIKGULAJU_PPKI_PSSAS5_REVIEWED"
KEY = "CIKGULAJU_RPT_PPKI_PENDIDIKAN_MORAL_PPKI_T4_KEY"


class PpkiReleaseEnvironmentTests(unittest.TestCase):
    def test_bundle_fallback_and_legacy_override(self):
        with patch.dict(os.environ, {BUNDLE: json.dumps({FLAG: "1", KEY: "a" * 64})}, clear=True):
            self.assertEqual(release_setting(FLAG), "1")
            self.assertEqual(release_setting(KEY), "a" * 64)
            self.assertEqual(release_setting("CIKGULAJU_PPKI_OTHER", ""), "")
            with patch.dict(os.environ, {FLAG: "0", KEY: ""}):
                self.assertEqual(release_setting(FLAG), "0")
                self.assertEqual(release_setting(KEY), "")

    def test_invalid_bundle_preserves_direct_settings(self):
        for malformed in ("[", "[]", '{"CIKGULAJU_PPKI_SETTING":true}', '{"DATABASE_URL":"1"}', " " * 16385):
            with self.subTest(case=malformed[:40]), patch.dict(os.environ, {BUNDLE: malformed, KEY: "b" * 64}, clear=True):
                self.assertIsNone(release_setting(FLAG))
                self.assertEqual(release_setting(KEY), "b" * 64)
