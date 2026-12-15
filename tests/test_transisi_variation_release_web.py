import hashlib
from io import BytesIO
from zipfile import ZipFile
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
        self.assertEqual(r.json["download_mode"],"separate")
        root=self.c.get("/").get_data(as_text=True)
        for phrase in ["Transisi Tahun 1","RPT 2027","RPH Aktiviti Khas"]:self.assertIn(phrase,root)
        menu = self.c.get(m.BASE,query_string=dict(self.args,bahan="rph-pdf")).get_data(as_text=True)
        self.assertIn("RUANG GURU",menu)
        for phrase in ("RPH Word","RPH PDF"):self.assertIn(phrase,menu)
        self.assertNotIn("Muat Turun Semua",menu)
        self.assertNotIn("Bank templat",menu)
        raw = BytesIO()
        with ZipFile(raw,"w") as archive:
            archive.writestr("RPH.pdf",b"%PDF-1.4\n")
        with patch.object(m,"_verified_blob",return_value=raw.getvalue()) as get:
            for suffix in ["/muat-turun-pdp"]:
                self.assertEqual(self.c.get(m.BASE+suffix,query_string=dict(self.args,bahan="rph-pdf")).status_code,200)
            self.assertEqual(self.c.get(m.BASE+"/muat-turun-semua").status_code,404)
            self.assertEqual(self.c.get(m.BASE+"/bank-templat").status_code,404)
            self.assertEqual([x.args[0] for x in get.call_args_list],[self.row["file"]])
            for self.paid in [401,403]:
                for suffix in ["","/muat-turun-pdp","/muat-turun-semua","/bank-templat"]:
                    self.assertEqual(self.c.get(m.BASE+suffix,query_string=dict(self.args,bahan="rph-pdf")).status_code,self.paid)
                self.assertNotIn("Transisi Tahun 1",self.c.get("/").get_data(as_text=True))
            self.assertEqual(get.call_count,1)

    def test_reject_duplicate_member_and_missing_file(self):
        from warnings import catch_warnings,simplefilter
        raw = BytesIO()
        with catch_warnings():
            simplefilter("ignore", UserWarning)
            with ZipFile(raw,"w") as archive:
                archive.writestr("RPH.pdf",b"A")
                archive.writestr("RPH.pdf",b"B")
        for fname in ["RPH.pdf","missing.pdf"]:
            with self.assertRaises(ValueError):
                m._member(raw.getvalue(),fname)

    @patch.dict("os.environ", {m.LIVE_FLAG:"1"})
    def test_wrong_selection_and_private_storage_failure_fail_closed(self):
        self.assertEqual(self.c.get(m.BASE+"/muat-turun-pdp",query_string=dict(self.args,tema="Tema salah",bahan="rph-pdf")).status_code,404)
        with patch.object(m,"_verified_blob",side_effect=ValueError("bad content")):
            self.assertEqual(self.c.get(m.BASE+"/muat-turun-pdp",query_string=dict(self.args,bahan="rph-pdf")).status_code,503)
            self.assertEqual(self.c.get(m.BASE+"/muat-turun-semua").status_code,404)
