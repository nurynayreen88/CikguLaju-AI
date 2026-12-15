"""Validate PPKI local cohort isolation without any production credentials."""
from unittest import TestCase
from unittest.mock import patch
import os

from web import ppki_reviewed_release as rph
from web import rpt_ppki_reviewed_banks as rpt


class ReviewedWave2Test(TestCase):
    def test_catalogues_exact_and_year_switches_are_independent(self):
        for ident, flag, subject, year, expected in (
            ("2pi", "PI2", "PENDIDIKAN_ISLAM_PPKI", 2, 29),
            ("3moral", "MORAL3", "PENDIDIKAN_MORAL_PPKI", 3, 42),
            ("5ptmk", "PTMK5", "PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI", 5, 19),
            ("6ptmk", "PTMK6", "PENDIDIKAN_TEKNOLOGI_MAKLUMAT_KOMUNIKASI_PPKI", 6, 17),
        ):
            with self.subTest(ident=ident), patch.dict(
                os.environ, {getattr(rph, f"FLAG_{flag}"): "1",
                             getattr(rph, f"KEY_{flag}"): "0" * 64}, clear=True
            ):
                rows = rph.local_catalog(year, subject)
                self.assertEqual(sum(len(row["lessons"]) for row in rows), expected)
                first = {"year": year, "subject": subject, "unit": rows[0]["value"],
                         "lesson": rows[0]["lessons"][0]["value"]}
                self.assertTrue(rph.enabled(first))
                self.assertFalse(rph.enabled({**first, "year": 1}))
                self.assertFalse(rph.enabled({**first, "unit": "invalid"}))
                del os.environ[getattr(rph, f"FLAG_{flag}")]
                self.assertEqual(rph.local_catalog(year, subject), [])

    def test_annual_plan_projection_has_exact_enabled_years(self):
        code = "pendidikan_teknologi_maklumat_komunikasi_ppki"
        bank = rpt.REVIEWED_RPT_BANKS[code]
        vars = {rpt._key(code, n): "1" * 64 for n in (4, 5, 6)}
        vars.update({f"CIKGULAJU_PPKI_PTMK{n}_REVIEWED": "1" for n in (4, 5, 6)})
        with patch.dict(os.environ, vars, clear=True):
            self.assertEqual([x["year"] for x in bank.catalog_entry(True)["years"]], [4, 5, 6])
            os.environ["CIKGULAJU_PPKI_PTMK5_REVIEWED"] = "0"
            free = bank.catalog_entry(False)["years"]
            self.assertEqual([x["year"] for x in free], [4, 6])
            self.assertTrue(all(not x["docx_download_enabled"] and x["docx_ready"] for x in free))
            self.assertFalse(bank.bbm_available(5, "001"))

    def test_pi_card_is_only_available_for_the_matching_lesson(self):
        code = "pendidikan_islam_ppki"
        with patch.dict(os.environ, {rpt._key(code, 2): "1" * 64, rph.FLAG_PI2: "1"}, clear=True):
            bank = rpt.REVIEWED_RPT_BANKS[code]
            self.assertTrue(bank.bbm_available(2, "001"))
            self.assertFalse(bank.bbm_available(2, "002"))


    def test_fixed_rpt_retries_only_a_transient_openssl_timeout(self):
        from base64 import b64encode
        from hashlib import sha256
        from subprocess import CalledProcessError, TimeoutExpired
        from types import SimpleNamespace
        from unittest.mock import mock_open

        cipher, docx = b"pinned-test-cipher", b"PK\x03\x04read-test"
        spec = {4: {"pins": {"docx": (len(cipher), sha256(cipher).hexdigest(),
                                     sha256(docx).hexdigest())}}}
        key = "1" * 64
        with patch.object(rpt, "_by_year", return_value=spec), patch.object(
            rpt.Path, "open", mock_open(read_data=b64encode(cipher))
        ):
            rpt._read.cache_clear()
            try:
                with patch.object(rpt.subprocess, "run", side_effect=[
                    TimeoutExpired("openssl", 12), SimpleNamespace(stdout=docx)
                ]) as run:
                    self.assertEqual(rpt._read("test", 4, "docx", key), (docx, sha256(docx).hexdigest()))
                    self.assertEqual(run.call_count, 2)
                rpt._read.cache_clear()
                with patch.object(rpt.subprocess, "run", side_effect=CalledProcessError(1, "openssl")) as run:
                    with self.assertRaises(CalledProcessError):
                        rpt._read("test", 4, "docx", key)
                    self.assertEqual(run.call_count, 1)
            finally:
                rpt._read.cache_clear()
