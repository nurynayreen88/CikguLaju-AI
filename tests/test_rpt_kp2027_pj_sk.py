"""Exercise the scoped RPT route without real teacher accounts."""
import io,os
from pathlib import Path
from unittest.mock import patch
from flask import Flask,jsonify
import fitz
from docx import Document
from web import rpt_2027_all_http as appmod
from web import rpt_kp2027_pj_sk as bank

URL="/api/rpt/2027/kp2027/tahun-1/gabungan/pj_sk."
def test_delivery_gates_and_cover():
    app=Flask(__name__)
    account={}
    def fake():
        if not account:return None,(jsonify(error="AUTH_REQUIRED"),401)
        return account,None
    if not os.environ.get("PJ_RPT_QA_KEY_FILE"):
        import pytest
        pytest.skip("Requires the authorised PJ SK sealed-asset QA key")
    key=Path(os.environ["PJ_RPT_QA_KEY_FILE"]).read_text()
    assert len(key)==64
    with patch.object(appmod,"_account",side_effect=fake),patch.object(appmod,"_has_paid_access",side_effect=lambda a:a["paid"]), patch("web_v1_telegram_auth_routes._config",return_value={}),patch("web.rpt_school_cover.school_identity",return_value={"school":"SK Rujukan","teacher":"Guru Semakan"}) as cover,patch.dict(os.environ,{bank.FLAG:"0",bank.KEY:key}):
        app.register_blueprint(appmod.create_all_rpt_blueprint())
        c=app.test_client()
        assert c.get(URL+"pdf").status_code==401
        account.update(paid=False,telegram_user_id=50)
        assert c.get(URL+"pdf").status_code==404
        os.environ[bank.FLAG]="1"
        assert c.get(URL+"json").status_code==404
        assert c.get(URL+"docx").status_code==403
        res=c.get(URL+"pdf")
        assert res.status_code==200 and "private" in res.headers["Cache-Control"] and res.headers["X-RPT-Personalization-Applied"]=="0"
        assert cover.call_count==0
        account["paid"]=True
        q=c.get(URL+"pdf");w=c.get(URL+"docx")
        assert q.status_code==w.status_code==200,(q.status_code,w.status_code)
        assert q.headers["X-RPT-Personalization-Applied"]==w.headers["X-RPT-Personalization-Applied"]=="1"
        with fitz.open(stream=q.data,filetype="pdf") as made,fitz.open(stream=res.data,filetype="pdf") as source:
            assert len(made)==len(source)==19
            for name in ("SK Rujukan","Guru Semakan"):assert made[0].get_text().count(name)==1
            assert [p.get_text() for p in list(made)[1:]]==[p.get_text() for p in list(source)[1:]]
        normal_doc=Document(io.BytesIO(bank.document("docx")[0]))
        personalized=Document(io.BytesIO(w.data))
        assert len(personalized.tables)==32
        assert [t._tbl.xml for t in personalized.tables]==[t._tbl.xml for t in normal_doc.tables]
        os.environ[bank.KEY]="0"*64
        assert c.get(URL+"pdf").status_code==404
