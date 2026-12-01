"""Route QA using actual regenerated RBT 4–6 pairs, isolated from production."""
import io,json,tempfile,os,unittest,shutil
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
from flask import Flask
from PIL import Image
from docx import Document
import fitz
from web import rpt_2027_all_http as web
from tools.stage_kssr_unified_private_20261201 import build
def digest(b):return sha256(b).hexdigest()
class RBTIncrementalRoutes(unittest.TestCase):
    def test_actual_paid_free_downloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/"rpt_2027";root.mkdir()
            manifest,objects=build(base/"generated","route-rbt-20261201","rbt")
            manifest["status"]="RELEASE_VERIFIED" # local fixture only
            target=root/"kssr_unified_private_2027";target.mkdir()
            raw=json.dumps(manifest).encode();(target/"rbt.json").write_bytes(raw)
            original=web.ROOT/web.V2
            staged=root/web.V2;staged.mkdir()
            shutil.copyfile(original/"manifest.json",staged/"manifest.json")
            for year in (4,5,6):
                path=staged/f"rbt/tahun_{year}.pdf";path.parent.mkdir(exist_ok=True)
                shutil.copyfile(original/f"rbt/tahun_{year}.pdf",path)
            app=Flask(__name__);app.register_blueprint(web.create_all_rpt_blueprint(root=root));client=app.test_client()
            image=io.BytesIO();Image.new("RGB",(48,48),"#28553a").save(image,format="PNG")
            identity={"school":"SEKOLAH KEBANGSAAN CONTOH","teacher":"GURU CONTOH","state":"Johor","logo":image.getvalue()}
            paid={"telegram_user_id":9,"rakan_pembangun":True};free={"telegram_user_id":10,"free_generations_remaining":10}
            flags={"CIKGULAJU_RPT_KSSR_UNIFIED_PRIVATE":"1","CIKGULAJU_RPT_KSSR_UNIFIED_MANIFEST_SHA256":"","CIKGULAJU_RPT_KSSR_SUBJECT_MANIFEST_PINS":json.dumps({"rbt":digest(raw)})}
            def fetch(subject,year,fmt,source_sha,account,config,*,root):
                e=manifest["files"][f"{subject}:{year}"];assert source_sha==e["source_sha256"]
                return objects[e[fmt]["path"]].read_bytes(),e
            with patch.dict(os.environ,flags),patch("web.rpt_kssr_unified_private_candidate.fetch",side_effect=fetch) as read,patch("web_v1_telegram_auth_routes._config",return_value={"account_backend":"supabase"}),patch("web.rpt_school_cover.school_identity",return_value=identity) as profile:
                for year in (4,5,6):
                    url=f"/api/rpt/2027/all/rbt/{year}"
                    with patch("web.rpt_2027_all_http._account",return_value=(free,None)):
                        read.reset_mock();profile.reset_mock()
                        self.assertEqual(client.get(url+".docx").status_code,403)
                        self.assertEqual(read.call_count,0)
                        pdf=client.get(url+".pdf")
                        self.assertEqual(pdf.status_code,200)
                        self.assertEqual(pdf.headers["X-RPT-Personalization-Allowed"],"0")
                        self.assertEqual(pdf.headers["X-RPT-Source-SHA256"],digest(pdf.data))
                        self.assertEqual(profile.call_count,0)
                    with patch("web.rpt_2027_all_http._account",return_value=(paid,None)):
                        pp=client.get(url+".pdf");word=client.get(url+".docx")
                        for res in (pp,word):
                            self.assertEqual(res.status_code,200)
                            self.assertEqual(res.headers["X-RPT-Personalization-Applied"],"1")
                            self.assertEqual(res.headers["X-RPT-Source-SHA256"],digest(res.data))
                            self.assertIn("no-store",res.headers["Cache-Control"])
                        self.assertEqual(pp.headers["X-RPT-Personalization-Mode"],"server-unified-v1")
                        with fitz.open(stream=pp.data,filetype="pdf") as p,fitz.open(stream=pdf.data,filetype="pdf") as original:
                            self.assertIn(identity["school"],p[0].get_text())
                            self.assertIn(identity["teacher"],p[0].get_text())
                            self.assertEqual([x.get_text() for x in list(p)[1:]],[x.get_text() for x in list(original)[1:]])
                            from web.rpt_kssr_unified_cover_candidate import word_image_part
                            self.assertEqual(word_image_part(Document(io.BytesIO(word.data))).blob,p[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).tobytes("png"))
                    print("RBT_ROUTE_OK",year,flush=True)
                self.assertIsNone(web._unified_entry("psv",2,root))
                self.assertIsNone(web._unified_entry("rbt",2,root))
                with patch.dict(os.environ,{"CIKGULAJU_RPT_KSSR_UNIFIED_PRIVATE":"0"}):
                    self.assertIsNone(web._unified_entry("rbt",4,root))
if __name__=="__main__":unittest.main()
