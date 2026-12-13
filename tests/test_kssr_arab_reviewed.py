from hashlib import sha256
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from web import kssr_arab_reviewed as release

class ArabicPrivateTests(unittest.TestCase):
    cfg={"account_backend":"supabase"}
    reviewer={"authenticated":True,"telegram_user_id":12}
    other={"authenticated":True,"telegram_user_id":17}

    def test_catalogue_identity(self):
        for year,total in ((2,60),(3,60),(4,58),(5,60),(6,60)):
            units=release.choices(year)
            self.assertEqual(len(units),4)
            self.assertEqual(sum(len(release.choices(year,r["value"])) for r in units),total)
            with self.assertRaises(release.NativeRPHUnavailable):
                release.selection(year,"u04","001")
            with self.assertRaises(ValueError):
                release.choices(year,"../u01")

    def test_controls_fail_closed(self):
        with patch.object(release,"_server_settings",return_value=("https://storage.test","fake")):
            with patch.object(release,"_control",return_value=("preview",12)):
                self.assertTrue(release.ready(4,self.reviewer,True,self.cfg))
                self.assertFalse(release.ready(4,self.reviewer,False,self.cfg))
                self.assertFalse(release.ready(4,self.other,True,self.cfg))
                self.assertFalse(release.ready(4,{"telegram_user_id":12},True,self.cfg))
                self.assertTrue(release.ready(3,self.reviewer,True,self.cfg))
                self.assertFalse(release.ready(3,self.other,True,self.cfg))
                self.assertFalse(release.ready(3,self.reviewer,False,self.cfg))
                with patch.dict(os.environ, {"CIKGULAJU_ARAB_SK_Y3_PRIVATE_READY":"0"}):
                    self.assertFalse(release.ready(3,self.reviewer,True,self.cfg))
            with patch.object(release,"_control",return_value=None):
                self.assertFalse(release.ready(4,self.reviewer,True,self.cfg))
                self.assertFalse(release.ready(2,self.reviewer,True,self.cfg))
            with patch.object(release,"_control",return_value=("live",None)):
                self.assertTrue(release.ready(5,self.other,False,self.cfg))
                with patch.dict(os.environ,{"CIKGULAJU_ARAB_SK_Y5_PRIVATE_READY":"0"}):
                    self.assertFalse(release.ready(5,self.reviewer,True,self.cfg))

    def test_exact_asset_and_scoped_menu(self):
        data=b"PK\x03\x04example"
        pin={"bytes":len(data),"sha256":sha256(data).hexdigest()}
        self.assertEqual(release._matched(data,pin,b"PK"),data)
        with self.assertRaises(ValueError):
            release._matched(b"PK"+data[2:-1]+b"z",pin,b"PK")
        root=Path(__file__).resolve().parents[1]
        self.assertIn('if subject == "ARAB":',(root/"web/unified_rph_web.py").read_text())
        self.assertIn(release.SOURCE,(root/"web_v1_static_preview/index.html").read_text())
        self.assertIn('arabic.ready(year, account, _has_paid_access(account), config)',(root/"tools/run_web_v1_preview.py").read_text())
