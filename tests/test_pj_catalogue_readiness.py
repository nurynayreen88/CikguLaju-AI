"""Exercise PJ SK metadata gates without network, bank writes, or real users."""
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from web import kp2027_pj_30_single as rph
from web import rpt_kp2027_pj_sk as rpt


class PjReadinessConcurrencyTests(TestCase):
    cfg = {"supabase_url": "https://unused.invalid", "supabase_key": "test-only"}

    def test_both_independent_checks_start_together_and_pass(self):
        reading_rpt = Event()
        reading_inventory = Event()

        def verify_rpt():
            reading_rpt.set()
            return reading_inventory.wait(2)

        def verify_inventory(*args):
            reading_inventory.set()
            return reading_rpt.wait(2)

        with patch.object(rph, "_has_rpt", side_effect=verify_rpt), patch.object(
            rph, "_inventory", side_effect=verify_inventory
        ):
            self.assertTrue(rph.ready(self.cfg))

    def test_both_receipts_required(self):
        for receipt, inventory in ((False, True), (True, False), (False, False)):
            with self.subTest(receipt=receipt, inventory=inventory):
                with patch.object(rph, "_has_rpt", return_value=receipt), patch.object(
                    rph, "_inventory", return_value=inventory
                ):
                    self.assertFalse(rph.ready(self.cfg))

    def test_mismatched_release_pins_do_not_probe(self):
        with patch.object(rpt, "PINS", {}), patch.object(rph, "_inventory") as inventory:
            self.assertFalse(rph.ready(self.cfg))
            inventory.assert_not_called()

    def test_inventory_failure_does_not_open_release(self):
        with patch.object(rph, "_has_rpt", return_value=True), patch.object(
            rph, "_inventory", side_effect=rph.Unavailable("rejected")
        ):
            self.assertFalse(rph.ready(self.cfg))

    def test_rpt_failure_does_not_open_release(self):
        with patch.object(rph, "_has_rpt", side_effect=OSError("unavailable")), patch.object(
            rph, "_inventory", return_value=True
        ):
            self.assertFalse(rph.ready(self.cfg))

    def test_missing_storage_configuration_does_not_probe(self):
        with patch.object(rph, "_has_rpt") as receipt, patch.object(rph, "_inventory") as inventory:
            self.assertFalse(rph.ready({}))
            receipt.assert_not_called()
            inventory.assert_not_called()

    def test_fixed_catalogue_still_has_96_separately_numbered_lessons(self):
        before = rph.catalogue()
        self.assertEqual(before["catalog_mode"], "pj30-single")
        self.assertEqual(len(before["items"]), 96)
        self.assertEqual({x["lesson"] for x in before["items"]}, {1, 2, 3})
