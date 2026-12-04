"""Offline SK/SP candidate QA. Never promotes or calls production endpoints."""
import csv
import os
from unittest.mock import patch
import json
from pathlib import Path
from docx import Document
from tools.arabic_178_draft_shared_layout_20261124 import ROOT, BANK, INDEX, COUNTS, render
from web.telegram_provisional_arab_music_api import _arab_translations, _arab_word, _arab_full_standards_bank, ARAB_FULL_STANDARDS_FLAGS
import re

def main():
    out = Path("qa-arabic-full-standards")
    out.mkdir(exist_ok=True)
    sk4 = json.loads((ROOT/"audits/arabic_draft_y4_sk_visual_candidates_20261125.json").read_text(encoding="utf-8"))
    sk56 = json.loads((ROOT/"audits/arabic_draft_y5_y6_sk_text_candidates_20261125.json").read_text(encoding="utf-8"))
    bank = json.loads(BANK.read_text(encoding="utf-8"))["years"]
    candidates = {"4": sk4["entries"], **{y: v["entries"] for y,v in sk56["years"].items()}}
    with INDEX.open(encoding="utf-8-sig",newline="") as f:
        rows = [r for r in csv.DictReader(f) if int(r["tahun"]) in COUNTS]
    assert len(rows)==178
    results=[]
    _arab_full_standards_bank()
    translations = _arab_translations()
    assert len(translations) == 178
    for row in rows:
        y,n=row["tahun"],int(row["pdp"])
        sk,sp=row["sk"],row["sp"]
        candidate=candidates[y][sk]
        assert sp.rsplit(".",1)[0]==sk
        assert candidate.get("pdf_page",candidate.get("page"))==bank[y]["entries"][sp]["page"]
        assert candidate["academic_panel_signed_off"] is False
        dest=out/f"BA_T{y}_{n:03d}.docx"
        record=render(row,bank,dest,sk_candidate=candidate["text"],teacher=("", "", "", "", ""), arabic_translation=translations[(int(y),n)])
        # Exercise the actual existing provisional Word generator, not only the preview.
        runtime_dest=out/f"runtime_BA_T{y}_{n:03d}.docx"
        with patch.dict(os.environ, {ARAB_FULL_STANDARDS_FLAGS[int(y)]: "1"}):
            _arab_word({"year":int(y),"lesson":n,"status":"DRAF"}, {"class":"","date":"","time":"","students":""}, runtime_dest)
        runtime_doc=Document(runtime_dest)
        doc=Document(dest)
        assert [c.text for table in runtime_doc.tables for r in table.rows for c in r.cells] == [c.text for table in doc.tables for r in table.rows for c in r.cells]
        runtime_dest.unlink()
        if n==1:
            with patch.dict(os.environ, {ARAB_FULL_STANDARDS_FLAGS[int(y)]: "0"}):
                _arab_word({"year":int(y),"lesson":n,"status":"DRAF"}, {"class":"","date":"","time":"","students":""}, runtime_dest)
            fallback=Document(runtime_dest)
            assert fallback.tables[1].cell(0,1).text==sk
            assert fallback.tables[1].cell(1,1).text==sp
            runtime_dest.unlink()
        assert doc.tables[1].cell(0,1).text==sk+" "+candidate["text"]
        assert doc.tables[1].cell(1,1).text==sp+" "+bank[y]["entries"][sp]["text"]
        assert record["ready"] is False
        visible = "\n".join(c.text for table in doc.tables for r in table.rows for c in r.cells)
        assert not re.search(r"[A-Za-z]", visible), (y, n)
        assert len(doc.tables) == 4
        assert all(value in visible for value in translations[(int(y), n)]["translation"].values()), (y,n)
        results.append(record)
    assert len({(r["year"],r["pdp"]) for r in results})==178
    assert all(sum(r["year"]==y for r in results)==n for y,n in COUNTS.items())
    (out/"report.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("178 offline Word documents with candidate full SK/SP; no academic approval.")
if __name__=="__main__":
    main()
