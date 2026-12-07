import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from flask import Flask
from web.transisi_review_web import BANK, BASE, FLAG, FULL, NAV_ANCHOR, ROOT_ENV, install

class TransisiReviewTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.root = Path(self.td.name)
        files = io.BytesIO()
        with ZipFile(files, "w") as z:
            z.writestr("RPH.pdf", b"%PDF-1.4\n"+b"x"*2000)
        self.contents = files.getvalue()
        self.rows = []
        for i in range(110):
            theme_index = i % 20
            f = f"pdp/tema-{theme_index}/tajuk-{i}.zip"
            self.rows.append({"file":f,"phase":"Fasa Penyesuaian" if theme_index<10 else "Fasa Kesediaan",
                "theme":f"Tema {theme_index}","title":f"Tajuk aktiviti {i}","minutes":60 if i%2==0 else 30,
                "worksheets":[7] if i%2==0 else [],"templates":["B01"],"bytes":len(self.contents)})
        (self.root/"katalog.json").write_text(json.dumps(self.rows))
        self.first = self.rows[0]
        f=self.root/self.first["file"]
        f.parent.mkdir(parents=True)
        f.write_bytes(self.contents)
        (self.root/FULL).write_bytes(self.contents)
        (self.root/BANK).write_bytes(b"%PDF-1.4\n")
        self.status=200
        self.ap=Flask(__name__)
        @self.ap.get("/")
        def preview():
            return '<nav>'+NAV_ANCHOR+'>RPT 2027</button><button>RPH Aktiviti Khas</button></nav>'
        install(self.ap,check_admin=lambda: self.status)
        self.client=self.ap.test_client()
        env=patch.dict("os.environ",{FLAG:"1",ROOT_ENV:str(self.root)})
        env.start()
        self.addCleanup(env.stop)
    def get(self, suffix="", row=None):
        q={"fasa":row["phase"],"tema":row["theme"],"tajuk":row["file"]} if row else None
        return self.client.get(BASE+suffix,query_string=q)
    def test_disabled_does_not_change_home_or_allow_download(self):
        with patch.dict("os.environ",{FLAG:"0"}):
            self.assertNotIn(b"Transisi Tahun 1",self.client.get("/").data)
            self.assertEqual(self.get().status_code,404)
            self.assertEqual(self.get("/muat-turun-semua").status_code,404)
    def test_permission_applies_to_nav_menu_and_downloads(self):
        self.status=403
        self.assertNotIn(b"Transisi Tahun 1", self.client.get("/").data)
        for x in ["","/muat-turun-semua","/bank-templat","/muat-turun-pdp"]:
            self.assertEqual(self.get(x,self.first).status_code,403)
    def test_both_downloads_are_distinct_and_old_nav_retained(self):
        home=self.client.get("/")
        for x in [b"Transisi Tahun 1",b"RPT 2027",b"Aktiviti Khas"]:self.assertIn(x,home.data)
        menu=self.get(row=self.first)
        self.assertIn("Muat Turun PdP (ZIP)",menu.get_data(as_text=True))
        self.assertIn("Muat Turun Semua (ZIP)",menu.get_data(as_text=True))
        self.assertIn("Lembaran hlm. 7",menu.get_data(as_text=True))
        self.assertIn("no-store",menu.headers["Cache-Control"])
        for suffix,row in [("/muat-turun-pdp",self.first),("/muat-turun-semua",None)]:
            with self.get(suffix,row) as r:
                self.assertEqual(r.status_code,200)
                self.assertTrue(r.data.startswith(b"PK"))
                self.assertIn("attachment",r.headers["Content-Disposition"])
    def test_invalid_selection_missing_file_and_storage(self):
        no=dict(self.first);no["theme"]="wrong"
        self.assertEqual(self.get("/muat-turun-pdp",no).status_code,404)
        self.assertEqual(self.get("/muat-turun-pdp",self.rows[1]).status_code,404)
        (self.root/"katalog.json").unlink()
        self.assertEqual(self.get().status_code,503)
        self.assertNotIn(b"Transisi Tahun 1",self.client.get("/").data)
