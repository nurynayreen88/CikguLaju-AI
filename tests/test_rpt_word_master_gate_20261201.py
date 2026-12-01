import json
from pathlib import Path
from unittest.mock import patch
from web import rpt_word_master_release_gate as g
from web import rpt_kssr_unified_private_candidate as p
def test_per_year_gate(tmp_path,monkeypatch):
    root=Path("rpt_2027/kssr_unified_private_2027/word_master_20.json")
    manifest=json.loads(root.read_text())
    manifest["status"]="RELEASE_VERIFIED"
    d=tmp_path/"kssr_unified_private_2027";d.mkdir()
    raw=json.dumps(manifest).encode();(d/"word_master_20.json").write_bytes(raw)
    e=manifest["files"]["pendidikan_moral:3"]
    monkeypatch.setenv("CIKGULAJU_WORD_MASTER_YEAR_PINS",json.dumps({"pendidikan_moral:3":p.digest(raw)}))
    monkeypatch.delenv("CIKGULAJU_WORD_MASTER_RUNTIME_VERIFIED",raising=False)
    assert g.entry("pendidikan_moral",3,e["source_sha256"],"DRAF",tmp_path) is None
    monkeypatch.setenv("CIKGULAJU_WORD_MASTER_RUNTIME_VERIFIED","1")
    with patch.object(g.shutil,"which",return_value=None):
        assert not g.ready()
    with patch.object(g.shutil,"which",return_value="/usr/bin/soffice"):
        assert g.entry("pendidikan_moral",3,e["source_sha256"],"DRAF",tmp_path)==e
        assert g.entry("pendidikan_moral",2,e["source_sha256"],"DRAF",tmp_path) is None
        assert g.entry("pendidikan_moral",3,"0"*64,"DRAF",tmp_path) is None
        assert g.entry("pendidikan_moral",3,e["source_sha256"],"TERSEDIA",tmp_path) is None
        (d/"word_master_20.json").write_bytes(raw+b" ")
        assert g.entry("pendidikan_moral",3,e["source_sha256"],"DRAF",tmp_path) is None
