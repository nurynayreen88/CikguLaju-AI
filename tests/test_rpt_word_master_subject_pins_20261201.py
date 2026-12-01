from pathlib import Path
import json
from unittest.mock import patch
from web import rpt_word_master_release_gate as g
from web import rpt_kssr_unified_private_candidate as p

def test_independent_subject_pins(tmp_path,monkeypatch):
    folder=tmp_path/"kssr_unified_private_2027";folder.mkdir()
    files={}
    for subject,name in (("pendidikan_moral","word_master_20.json"),("bahasa_melayu","word_master_bahasa_melayu.json")):
        raw=(Path("rpt_2027/kssr_unified_private_2027")/name).read_bytes()
        (folder/name).write_bytes(raw)
        entry=json.loads(raw)["files"][subject+":3"]
        files[subject]=(p.digest(raw),entry)
    monkeypatch.setenv("CIKGULAJU_WORD_MASTER_RUNTIME_VERIFIED","1")
    monkeypatch.setenv("CIKGULAJU_WORD_MASTER_YEAR_PINS",json.dumps({s+":3":v[0] for s,v in files.items()}))
    with patch.object(g.shutil,"which",return_value="/usr/bin/soffice"):
        for s,(_,e) in files.items():
            assert g.entry(s,3,e["source_sha256"],"DRAF",tmp_path)==e
        (folder/"word_master_bahasa_melayu.json").write_bytes(b"changed")
        assert g.entry("bahasa_melayu",3,files["bahasa_melayu"][1]["source_sha256"],"DRAF",tmp_path) is None
        assert g.entry("pendidikan_moral",3,files["pendidikan_moral"][1]["source_sha256"],"DRAF",tmp_path)==files["pendidikan_moral"][1]
