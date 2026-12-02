import os, unittest
from unittest.mock import patch
from web import math_sk_y23_5p_archive as archive
class Gate(unittest.TestCase):
    def test_default_denied_and_exact_pilot_scope(self):
        self.assertEqual(len(archive.IDS),222)
        expected={f"MT2-PDP-{n:03d}" for n in range(1,11)}
        self.assertEqual(archive.APPROVED,expected)
        with patch.dict(os.environ,{archive.FLAG:"0"}):
            self.assertTrue(all(not archive.is_released(int(k[2]),k) for k in archive.IDS))
        with patch.dict(os.environ,{archive.FLAG:"1"}):
            self.assertEqual({k for k in archive.IDS if archive.is_released(int(k[2]),k)},expected)
    def test_scope(self):
        with patch.dict(os.environ,{archive.FLAG:"1"}),patch.object(archive,"APPROVED",frozenset({"MT2-PDP-001"})):
            self.assertTrue(archive.is_released(2,"MT2-PDP-001"))
            for year,lesson in [(3,"MT2-PDP-001"),(2,"MT2-PDP-002"),(2,"SK27-DPK3-MATH-Y2-L001"),(4,"MT2-PDP-001")]:
                self.assertFalse(archive.is_released(year,lesson))
    def test_no_storage_read_when_closed(self):
        with patch.dict(os.environ,{archive.FLAG:"0"}),patch.object(archive,"fetch_locked",side_effect=AssertionError("unexpected storage access")):
            with self.assertRaises(ValueError): archive.select_verified(2,"u"+"0"*24,"MT2-PDP-001")
    def test_storage_prefix(self):
        self.assertEqual(archive.PREFIX,"rph-premium/matematik-sk/20261202/")
    def test_probe_never_changes_gate(self):
        with patch.object(archive,"check_storage_integrity",return_value=222),patch.object(archive,"inventory",return_value={k:{"lesson_id":k} for k in archive.IDS}),patch.object(archive,"check_native_identity") as identity:
            before=archive.APPROVED
            archive.check_production()
            self.assertEqual(identity.call_count,4)
            self.assertEqual(archive.APPROVED,before)
    def test_converter_probe_failure_does_not_open_gate(self):
        before=archive.APPROVED
        with patch.dict(os.environ,{archive.FLAG:"0"}),patch.object(archive,"inventory",return_value={}),patch.object(archive.rpt_word_master_remote,"warmup",side_effect=RuntimeError("unavailable")),patch.object(archive,"locked_file") as locked:
            self.assertFalse(archive.check_pilot_conversion())
            locked.assert_not_called()
            self.assertFalse(any(archive.is_released(2,k) for k in before))
        self.assertEqual(archive.APPROVED,before)
if __name__=="__main__":unittest.main()
