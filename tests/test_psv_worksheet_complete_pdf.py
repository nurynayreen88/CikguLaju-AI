import json
import unittest
from unittest.mock import patch
from flask import Flask
from web import psv_worksheet_complete_pdf as m
from web.unified_rph_web import create_blueprint

class PSVWorksheetTests(unittest.TestCase):
    def test_scoped_pairs_and_exact_native_identity(self):
        records = json.loads(m.CATALOG.read_text())["records"]
        self.assertEqual([r["pdp"] for r in records], list(range(1,14)))
        for rec in records:
            token = f"v-2-{rec['pdp']:03d}"
            unit = rec["unit_title"]
            row = {**{k:rec[k] for k in m.FIELDS}, "available":True,
                   "year":2, "subject":"PSV", "lesson":rec["pdp"]}
            with patch.object(m, "_read", return_value=row), patch.object(m, "_pdf", return_value=b"%PDF-1.7") as pdf:
                self.assertTrue(m.available_psv(2,unit,token))
                for kind,key in (("murid","student"),("skema","teacher_key")):
                    raw,name=m.complete_psv_pdf(2,unit,token,kind)
                    self.assertEqual(raw,b"%PDF-1.7")
                    self.assertTrue(name.endswith(kind.upper()+".pdf"))
                    asset=rec[key]
                    pdf.assert_called_with(asset["drive_file_id"],asset["sha256"],asset["size_bytes"])
                self.assertIsNone(m.resolve_psv(3,unit,token))
                self.assertIsNone(m.resolve_psv(2,unit,"v-2-014"))
                self.assertIsNone(m.resolve_psv(2,"wrong unit",token))
            for field in m.FIELDS:
                with patch.object(m,"_read",return_value={**row,field:"wrong"}):
                    self.assertIsNone(m.resolve_psv(2,unit,token))

    def test_authenticated_listing_and_download(self):
        rec=json.loads(m.CATALOG.read_text())["records"][0]
        app=Flask(__name__)
        app.register_blueprint(create_blueprint())
        client=app.test_client()
        args={"year":2,"subject":"PSV","unit":rec["unit_title"],"lesson":"v-2-001"}
        account={"telegram_user_id":1,"authenticated":True,"free_remaining":1}
        row={**{k:rec[k] for k in m.FIELDS},"available":True,"year":2,"subject":"PSV","lesson":1}
        with patch("web.unified_rph_web._account",return_value=(account,None)):
            with patch.object(m,"_read",return_value=row), patch.object(m,"_pdf",return_value=b"%PDF-1.7"):
                resp=client.get("/api/web/rph/extra-materials",query_string=args)
                self.assertEqual(resp.status_code,200)
                items=resp.json["items"]
                self.assertEqual(len(items),2)
                for item in items:
                    result=client.get(item["url"])
                    self.assertEqual(result.status_code,200)
                    self.assertEqual(result.data,b"%PDF-1.7")
                bad={**args,"lesson":"v-2-014"}
                self.assertEqual(client.get("/api/web/rph/extra-materials",query_string=bad).json["items"],[])
            with patch.object(m,"_read",return_value=row), patch.object(m,"_pdf",side_effect=ValueError("missing asset")):
                resp=client.get("/api/web/rph/extra-materials",query_string=args)
                self.assertEqual(resp.json.get("items",[]),[])

if __name__=="__main__":
    unittest.main()
