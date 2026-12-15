import csv
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from flask import Flask, request
from web import kp2027_bc_sjkc_admin_review as m

def fixture(path):
    headings = ["ID teras","Unit","Nama unit","Tajuk","SP","Separuh tahun cadangan","Buku teks (hlm. cetak)","Catatan"]
    buff = StringIO()
    w = csv.writer(buff); w.writerow(headings)
    with ZipFile(path, "w") as z:
        z.writestr("Buka semakan.html","unused")
        for fmt in m.MIME:
            z.writestr(m.RPT+"."+fmt, b"%PDF-Test" if fmt=="pdf" else b"PK\x03\x04Test")
        for n in range(1,88):
            unit=(n-1)%21+1
            w.writerow([str(n),str(unit),"单元 "+str(unit),"课题 "+str(n),"4.3.1" if n==87 else "1.1.1","2" if n==87 else "1","1",""])
            for fmt in m.MIME:
                z.writestr(m.member_name(n,fmt), b"%PDF-Test" if fmt=="pdf" else b"PK\x03\x04Test")
        z.writestr(m.INDEX,buff.getvalue())

class Review(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        pack=os.getenv("BC_REAL_TEST_ARCHIVE")
        if not pack:
            archive=Path(self.tmp.name)/"fixture.zip";fixture(archive); data=archive.read_bytes()
            pack=str(archive)
            patched=patch.multiple(m,ARCHIVE_SHA=sha256(data).hexdigest(),ARCHIVE_SIZE=len(data))
            patched.start();self.addCleanup(patched.stop)
        cfg=patch.dict(os.environ,{m.FLAG:"1",m.ARCHIVE:pack})
        cfg.start();self.addCleanup(cfg.stop)
        admin=types.ModuleType("web.admin_usage_web");admin.allowed_admin_ids=lambda:{11}
        auth=types.ModuleType("web.teacher_profile_routes")
        def check():
            role=request.headers.get("X-Test-Role")
            if not role:return None,None,("please sign in",401)
            return {},11 if role=="admin" else 12,None
        auth._auth=check
        app=Flask(__name__);app.testing=True
        with patch.dict(sys.modules,{admin.__name__:admin,auth.__name__:auth}):
            app.register_blueprint(m.create_blueprint())
        self.c=app.test_client()
        self.addCleanup(m._archive.cache_clear)

    def get(self, suffix="", role="admin"):
        return self.c.get(m.BASE+suffix, headers={"X-Test-Role":role} if role else {})

    def test_disabled_and_no_nonadmin_download(self):
        for suffix in ["","/rph/1/docx","/rpt/pdf"]:
            self.assertEqual(self.get(suffix,None).status_code,401)
            self.assertEqual(self.get(suffix,"teacher").status_code,403)
            with patch.dict(os.environ,{m.FLAG:"0"}):
                self.assertEqual(self.get(suffix).status_code,404)

    def test_catalogue_and_each_21_filters(self):
        r=self.get()
        self.assertEqual(r.status_code,200)
        self.assertIn("private",r.headers["Cache-Control"])
        self.assertEqual(r.get_data(as_text=True).count("/rph/"),174)
        count=0
        for u in range(1,22):
            r=self.get("?unit="+str(u))
            self.assertEqual(r.status_code,200)
            self.assertIn(" selected",r.get_data(as_text=True))
            n=r.get_data(as_text=True).count("/rph/")
            self.assertGreater(n,0);count+=n
        self.assertEqual(count,174)

    def test_downloads_match_archive_for_every_lesson_and_rpt(self):
        _,rows=m._load()
        self.assertEqual(len(rows),87)
        with ZipFile(os.environ[m.ARCHIVE]) as z:
            for n in range(1,88):
                for fmt in m.MIME:
                    r=self.get(f"/rph/{n}/{fmt}")
                    self.assertEqual(r.status_code,200)
                    self.assertEqual(r.data,z.read(m.member_name(n,fmt)))
                    self.assertEqual(r.mimetype,m.MIME[fmt])
                    self.assertEqual(r.headers["X-RPH-QA-Status"],"DRAFT-HOLD")
            for fmt in m.MIME:
                r=self.get(f"/rpt/{fmt}")
                self.assertEqual(r.data,z.read(m.RPT+"."+fmt))
                self.assertEqual(r.status_code,200)

    def test_invalid_selection_or_missing_archive_fails_closed(self):
        for suffix in ["?unit=22","?unit=1&unit=2","?bad=1"]:
            self.assertEqual(self.get(suffix).status_code,400)
        for suffix in ["/rph/88/pdf","/rph/1/zip","/rpt/zip"]:
            self.assertEqual(self.get(suffix).status_code,404)
        p=Path(self.tmp.name)/"wrong.zip";p.write_bytes(b"not the audited file")
        with patch.dict(os.environ,{m.ARCHIVE:str(p)}):
            self.assertEqual(self.get().status_code,503)
            self.assertEqual(self.get("/rph/1/docx").status_code,503)

if __name__ == "__main__":
    unittest.main()
