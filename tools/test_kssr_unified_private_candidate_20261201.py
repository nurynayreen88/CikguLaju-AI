"""Offline security regression for the private KSSR RPT release reader.
No credentials, network, real profiles, or production mutation.
"""
import io,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from web import rpt_kssr_unified_private_candidate as r

def docx():
    buf=io.BytesIO()
    with ZipFile(buf,"w") as z:
        z.writestr("word/document.xml","<document/>")
        z.writestr("padding","x"*10000)
    return buf.getvalue()
class Response(io.BytesIO):
    status=200
class TestPrivateRelease(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.path=self.root/"kssr_unified_private_2027"/"manifest.json"
        self.path.parent.mkdir()
        self.word=docx();self.pdf=b"%PDF-1.7\n"+b"x"*10000
        self.source="a"*64
        files={}
        for key in r.KEYS:
            subject,year=key.split(":")
            files[key]={"source_sha256":self.source,"cover_image_sha256":"b"*64,"academic_status":"DRAF"}
            for fmt,data in (("docx",self.word),("pdf",self.pdf)):
                files[key][fmt]={"path":f"test-release-2027/{subject}/tahun_{year}.{fmt}","sha256":r.digest(data),"bytes":len(data)}
        self.data={"status":"RELEASE_VERIFIED","release_id":"test-release-2027","year":2027,"groups":["A","B"],"files":files}
        self.env=patch.dict(os.environ,{"CIKGULAJU_RPT_KSSR_UNIFIED_PRIVATE":"1"});self.env.start();self.addCleanup(self.env.stop)
        self.publish()
        self.config={"account_backend":"supabase","supabase_url":"https://"+r._server_settings.__globals__["HOST"],"supabase_key":"sb_secret_"+"x"*48}
    def publish(self):
        raw=json.dumps(self.data).encode();self.path.write_bytes(raw)
        os.environ["CIKGULAJU_RPT_KSSR_UNIFIED_MANIFEST_SHA256"]=r.digest(raw)
    def read(self,fmt,account,opener,source=None):
        return r.fetch("psv",2,fmt,self.source if source is None else source,account,self.config,root=self.root,opener=opener)
    def test_manifest_56_complete(self):
        self.assertEqual(len(r.manifest(self.root)["files"]),56)
        self.assertIsNone(r.entry("psv",2,"f"*64,root=self.root))
        self.assertIsNone(r.entry("psv",1,self.source,root=self.root))
    def test_disabled_or_tampered_manifest(self):
        with patch.dict(os.environ,{"CIKGULAJU_RPT_KSSR_UNIFIED_PRIVATE":"0"}):
            self.assertIsNone(r.manifest(self.root))
        self.path.write_bytes(self.path.read_bytes()+b" ")
        self.assertIsNone(r.manifest(self.root))
    def test_incomplete_hold_and_invalid_paths(self):
        e=self.data["files"].pop("psv:2");self.publish()
        self.assertIsNone(r.manifest(self.root))
        self.data["files"]["psv:2"]=e
        self.data["status"]="HOLD";self.publish()
        self.assertIsNone(r.manifest(self.root))
        self.data["status"]="RELEASE_VERIFIED"
        e["docx"]["path"]="../other.docx";self.publish()
        self.assertIsNone(r.manifest(self.root))
    def test_no_network_without_access(self):
        with patch("web.english_rpt_2027_http._has_paid_access",return_value=False):
            with self.assertRaises(PermissionError):self.read("docx",{"id":1},lambda *a,**k:self.fail("Unexpected network"))
        with self.assertRaises(PermissionError):self.read("pdf",None,lambda *a,**k:self.fail("Unexpected network"))
    def test_paid_word_and_free_pdf(self):
        for fmt,data,paid in (("docx",self.word,True),("pdf",self.pdf,False)):
            def opener(req,timeout):
                self.assertEqual(req.get_method(),"GET")
                self.assertIn("/object/authenticated/cikgulaju-materials/rpt-premium/kssr-unified-2027/test-release-2027/psv/tahun_2.",req.full_url)
                self.assertEqual(req.get_header("Cache-control"),"no-store")
                return Response(data)
            with patch("web.english_rpt_2027_http._has_paid_access",return_value=paid):
                self.assertEqual(self.read(fmt,{"id":1},opener)[0],data)
    def test_wrong_hash_and_changed_source(self):
        with patch("web.english_rpt_2027_http._has_paid_access",return_value=True):
            with self.assertRaises(r.ReleaseUnavailable):self.read("docx",{"id":1},lambda *a,**k:Response(b"x"*len(self.word)))
            with self.assertRaises(r.ReleaseUnavailable):self.read("pdf",{"id":1},lambda *a,**k:self.fail("Unexpected network"),"f"*64)
    def test_incremental_subject_release_does_not_enable_other_subjects(self):
        self.path.unlink()
        self.data["subject"]="rbt"
        self.data["files"]={k:v for k,v in self.data["files"].items() if k.startswith("rbt:")}
        path=self.path.with_name("rbt.json")
        def pin_batch():
            raw=json.dumps(self.data).encode();path.write_bytes(raw)
            return json.dumps({"rbt":r.digest(raw)})
        with patch.dict(os.environ,{"CIKGULAJU_RPT_KSSR_SUBJECT_MANIFEST_PINS":pin_batch()}):
            self.assertEqual(set(r.manifest(self.root,"rbt")["files"]),{"rbt:4","rbt:5","rbt:6"})
            self.assertIsNotNone(r.entry("rbt",4,self.source,root=self.root))
            self.assertIsNone(r.entry("psv",2,self.source,root=self.root))
            self.assertIsNone(r.entry("rbt",2,self.source,root=self.root))
            self.assertIsNone(r.manifest(self.root))
        self.data["files"].pop("rbt:6")
        with patch.dict(os.environ,{"CIKGULAJU_RPT_KSSR_SUBJECT_MANIFEST_PINS":pin_batch()}):
            self.assertIsNone(r.manifest(self.root,"rbt"))
        self.data["status"]="HOLD"
        with patch.dict(os.environ,{"CIKGULAJU_RPT_KSSR_SUBJECT_MANIFEST_PINS":pin_batch()}):
            self.assertIsNone(r.manifest(self.root,"rbt"))
if __name__=="__main__":unittest.main()
