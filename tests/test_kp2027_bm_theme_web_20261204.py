import os
import unittest
from unittest.mock import patch
from flask import Flask
from web import kp2027_bm_rph_web as web
from web import kp2027_bm_rpt_aligned as bm
from web import kp2027_bm_theme_candidate_20261204 as candidate
from web import kp2027_bm_premium_candidate_20261204 as premium
from web import rpt_word_master_remote as converter
from docx import Document
from io import BytesIO

class TestThemeBank(unittest.TestCase):
    def test_opt_in_catalogue_and_download_identity(self):
        app=Flask(__name__)
        app.testing=True
        app.register_blueprint(web.create_blueprint())
        client=app.test_client()
        base="/api/kp2027/sk/tahun-1/bahasa-melayu-sk"
        config={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"x"*40,
                "supabase_url":"https://example.invalid","supabase_key":"unused"}
        account={"telegram_user_id":42,"authenticated":True,"free_remaining":10,"rakan_pembangun":True}
        payload={"group":"A","lesson":1,"format":"word","bank":web.THEME_BANK}
        headers={"Origin":web.ORIGIN}
        with (patch.object(web,"_config",return_value=config),
              patch.object(web,"verify_session_ticket",return_value=42),
              patch.object(web,"_lookup",return_value=account),
              patch.object(web,"has_active_paid_access",return_value=True),
              patch.object(web,"authorize_rendered_document") as debit,
              patch.object(web.release,"released_groups",return_value={"A":[1],"B":[]})):
            with patch.dict(os.environ,{web.THEME_FLAG:"0"}):
                legacy=client.get(base+"/available").get_json()
                self.assertEqual(legacy["items"]["A"][0]["tajuk"],bm.lesson("A",1)["title"])
                self.assertEqual(legacy["five_p_groups"]["A"],[1])
                self.assertEqual(client.post(base+"/download",json=payload,headers=headers).status_code,404)
            with patch.dict(os.environ,{web.THEME_FLAG:"1"}):
                response=client.get(base+"/available")
                self.assertEqual(response.status_code,200)
                data=response.get_json()
                self.assertEqual(data["catalog_mode"],web.THEME_BANK)
                self.assertEqual(data["items"]["A"],candidate.candidate_catalogue())
                self.assertEqual(data["groups"]["B"],[])
                self.assertEqual(data["rph_variants"],["lengkap"])
                self.assertEqual(client.get(base+"/available?bank=legacy").get_json(),legacy)
                self.assertEqual(client.post(base+"/download",json={**payload,"rph_variant":"5p"},headers=headers).status_code,404)
                self.assertEqual(client.post(base+"/download",json={**payload,"group":"B"},headers=headers).status_code,404)
                res=client.post(base+"/download",json=payload,headers=headers)
                self.assertEqual(res.status_code,200)
                self.assertEqual(res.headers["X-RPH-Bank"],web.THEME_BANK)
                doc=Document(BytesIO(res.data))
                self.assertIn("Subjek",doc.tables[0].cell(0,0).text)
                self.assertIn("Maklumat Kelas",doc.tables[0].cell(0,1).text)
                self.assertIn("Aktiviti 1",doc.tables[2].cell(1,1).text)
                self.assertIn("3.\t",doc.tables[2].cell(1,1).text)
                with patch.object(converter,"convert",return_value=b"%PDF-"+b"x"*9000) as convert:
                    pdf=client.post(base+"/download",json={**payload,"format":"pdf"},headers=headers)
                    self.assertEqual(pdf.status_code,200)
                    source=Document(BytesIO(convert.call_args.args[0]))
                    self.assertEqual(source.tables[2].cell(1,1).text,doc.tables[2].cell(1,1).text)
                    self.assertEqual(convert.call_args.args[1],1)
                with patch.object(converter,"convert",side_effect=RuntimeError("unavailable")):
                    failed=client.post(base+"/download",json={**payload,"format":"pdf"},headers=headers)
                    self.assertEqual(failed.status_code,503)
                    self.assertEqual(failed.get_json()["code"],"RPH_RENDER_UNAVAILABLE")
                with patch.object(bm,"render",return_value=b"PK"+b"x"*3000) as old:
                    res=client.post(base+"/download",json={"group":"A","lesson":1,"format":"word"},headers=headers)
                    self.assertEqual(res.status_code,200)
                    old.assert_called_once()
                debit.assert_not_called()

if __name__=="__main__":
    unittest.main()
