import os, unittest
from unittest.mock import Mock,patch
from flask import Flask
from web.telegram_verified_sequence_rph_bridge import create_native_sequence_rph_blueprint,_unit_catalog
class Identity(unittest.TestCase):
    def test_exact_scope_auth_and_no_generation(self):
        rt=Mock()
        rt.CIKGULAJU_DB_V2600_ACTIVE=True
        rt._sm2542_unique_units.return_value=[("1","Nombor")]
        rt._sm2542_rows.side_effect=lambda year,subject:[{"unit_code":"1","unit_title":"Nombor","pdp_sequence_code":f"MT{year[-1]}-PDP-001","pdp_title":"Kenali Nombor","sk_code":"1.1","sp_code":"1.1.1(i)"}]
        app=Flask(__name__)
        app.register_blueprint(create_native_sequence_rph_blueprint(rt))
        c=app.test_client()
        unit=_unit_catalog([("1","Nombor")])[0]["value"]
        route="/internal/rph/v1/sequence/math-sk-y23-5p-identity"
        headers={"Authorization":"Bearer "+"x"*48}
        with patch.dict(os.environ,{"CIKGULAJU_WEB_NATIVE_RPH_ENABLED":"1","CIKGULAJU_AUTHORITATIVE_API_TOKEN":"x"*48}):
            for year in (2,3):
                args={"year":year,"subject":"MATH","unit":unit,"lesson":f"MT{year}-PDP-001"}
                self.assertEqual(c.get(route,query_string=args).status_code,401)
                r=c.get(route,query_string=args,headers=headers)
                self.assertEqual(r.status_code,200,r.json)
                self.assertEqual(r.json["standards"],[{"sk":"1.1","sp":"1.1.1(i)"}])
                for bad in ({"year":4},{"subject":"SCIENCE"},{"lesson":"MT2-PDP-112"},{"unit":"u"+"0"*24},{"lesson":"SK27-DPK3-MATH-Y2-L001"}):
                    self.assertEqual(c.get(route,query_string={**args,**bad},headers=headers).status_code,404)
                if year==3:
                    self.assertEqual(c.get("/internal/rph/v1/sequence/worksheet-identity",query_string=args,headers=headers).status_code,404)
        rt.create_word_file.assert_not_called()
        rt.create_pdf_file.assert_not_called()
        rt._local_rph_text.assert_not_called()
if __name__=="__main__": unittest.main()
