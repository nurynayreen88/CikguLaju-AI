import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch

from flask import Flask
from web import transisi_review_web as m

class TransisiReleaseTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.paid = 200

        @self.app.get("/")
        def preview():
            return '<nav>'+m.NAV_ANCHOR+'>RPT 2027</button><button>RPH Aktiviti Khas</button></nav>'

        m.install(self.app, check_admin=lambda: 403, check_paid=lambda: self.paid)
        self.c = self.app.test_client()
        self.row = next(iter(m._release_manifest()[0].values()))
        self.args = {k: self.row[v] for k,v in (("fasa","phase"),("tema","theme"),("tajuk","file"))}

    @patch.dict("os.environ", {m.LIVE_FLAG:"1",m.FLAG:"0"})
    def test_real_release_menu_and_paid_front_door(self):
        r = self.c.get(m.BASE+"/status")
        self.assertEqual(r.json["eligible_downloads"],110)
        self.assertEqual(r.json["access"],"verified-paid")
        root=self.c.get("/").get_data(as_text=True)
        for phrase in ["Transisi Tahun 1","RPT 2027","RPH Aktiviti Khas"]:self.assertIn(phrase,root)
        menu = self.c.get(m.BASE,query_string=self.args).get_data(as_text=True)
        self.assertIn("RUANG GURU",menu)
        for phrase in ("Muat Turun PdP","Muat Turun Semua","Bank templat"):self.assertIn(phrase,menu)
        with patch.object(m,"_verified_blob",return_value=b"PKfake-verified") as get:
            for suffix in ["/muat-turun-pdp","/muat-turun-semua","/bank-templat"]:
                self.assertEqual(self.c.get(m.BASE+suffix,query_string=self.args).status_code,200)
            self.assertEqual([x.args[0] for x in get.call_args_list],[self.row["file"],m.FULL,m.BANK])
            for self.paid in [401,403]:
                for suffix in ["","/muat-turun-pdp","/muat-turun-semua","/bank-templat"]:
                    self.assertEqual(self.c.get(m.BASE+suffix,query_string=self.args).status_code,self.paid)
                self.assertNotIn("Transisi Tahun 1",self.c.get("/").get_data(as_text=True))
            self.assertEqual(get.call_count,3)

    @patch.dict("os.environ", {m.LIVE_FLAG:"1"})
    def test_wrong_selection_and_private_storage_failure_fail_closed(self):
        self.assertEqual(self.c.get(m.BASE+"/muat-turun-pdp",query_string=dict(self.args,tema="Tema salah")).status_code,404)
        with patch.object(m,"_verified_blob",side_effect=ValueError("bad content")):
            self.assertEqual(self.c.get(m.BASE+"/muat-turun-pdp",query_string=self.args).status_code,503)
            self.assertEqual(self.c.get(m.BASE+"/muat-turun-semua").status_code,503)
