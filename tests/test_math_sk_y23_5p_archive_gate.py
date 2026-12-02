import os, unittest
from unittest.mock import patch
from web import math_sk_y23_5p_archive as archive
class Gate(unittest.TestCase):
    def test_default_denied_even_flag_on(self):
        with patch.dict(os.environ,{archive.FLAG:"1"}):
            self.assertEqual(len(archive.IDS),222)
            self.assertTrue(all(not archive.is_released(int(k[2]),k) for k in archive.IDS))
    def test_scope(self):
        with patch.dict(os.environ,{archive.FLAG:"1"}),patch.object(archive,"APPROVED",frozenset({"MT2-PDP-001"})):
            self.assertTrue(archive.is_released(2,"MT2-PDP-001"))
            for year,lesson in [(3,"MT2-PDP-001"),(2,"MT2-PDP-002"),(2,"SK27-DPK3-MATH-Y2-L001"),(4,"MT2-PDP-001")]:
                self.assertFalse(archive.is_released(year,lesson))
    def test_no_storage_read_when_closed(self):
        with patch.dict(os.environ,{archive.FLAG:"0"}),patch.object(archive,"fetch_locked",side_effect=AssertionError("unexpected storage access")):
            with self.assertRaises(ValueError): archive.select_verified(2,"u"+"0"*24,"MT2-PDP-001")
if __name__=="__main__":unittest.main()
