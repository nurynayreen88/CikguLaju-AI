from io import BytesIO
from unittest.mock import patch
import json
import fitz
import pytest
from web import rpt_word_master_remote as r
from web import rpt_word_master_release_gate as g

def test_remote_requires_secret_and_flag(monkeypatch):
    monkeypatch.delenv("CIKGULAJU_WORD_MASTER_CONVERTER_TOKEN",raising=False)
    monkeypatch.setenv("CIKGULAJU_WORD_MASTER_RUNTIME_VERIFIED","1")
    with patch.object(g.shutil,"which",return_value=None):
        assert not g.ready()
        monkeypatch.setenv("CIKGULAJU_WORD_MASTER_CONVERTER_TOKEN","x"*64)
        assert g.ready()
        monkeypatch.delenv("CIKGULAJU_WORD_MASTER_RUNTIME_VERIFIED")
        assert not g.ready()

def test_remote_pdf_validated(monkeypatch):
    from email.message import Message
    monkeypatch.setenv("CIKGULAJU_WORD_MASTER_CONVERTER_TOKEN","x"*64)
    with fitz.open() as d:
        p=d.new_page();p.insert_text((40,40),"Synthetic sample")
        d.set_metadata({"subject":"x"*10000})
        pdf=d.tobytes()
    class Reply(BytesIO):
        status=200
        headers=Message()
    Reply.headers["Content-Type"]="application/pdf"
    class Opener:
        def open(self,req,timeout):
            assert req.full_url==r.URL
            assert req.get_header("Authorization")=="Bearer "+"x"*64
            assert timeout==22
            return Reply(pdf)
    with patch.object(r,"build_opener",return_value=Opener()):
        assert r.convert(b"x"*9000,1)==pdf
        with pytest.raises(ValueError,match="Pagination"):r.convert(b"x"*9000,2)


def test_warmup_fixed_public_endpoint():
    class Reply(BytesIO):
        status=200
    class Opener:
        def open(self, req, timeout):
            assert req.full_url==r.HEALTH_URL
            assert req.get_method()=="GET"
            assert req.get_header("Authorization") is None
            assert req.data is None
            assert timeout==90
            return Reply()
    with patch.object(r,"build_opener",return_value=Opener()):
        r.warmup()

def test_smoke_stops_if_warmup_fails():
    with patch.object(r,"warmup",side_effect=TimeoutError),patch.object(r,"convert") as convert:
        with pytest.raises(TimeoutError):
            r.smoke()
        convert.assert_not_called()
