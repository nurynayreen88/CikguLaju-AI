"""Verify the isolated ordinary Science proposals; never modify production."""
from pathlib import Path
import json
import hashlib

root = Path(__file__).resolve().parents[1]
bank_path = root / "web/sains_rph_standard_descriptions.json"
raw = bank_path.read_bytes()
bank = json.loads(raw)
draft = json.loads((root / "staging/sains/ordinary_missing_sp_y2_y3_20261204.json").read_text(encoding="utf8"))
assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == draft["source"]["standard_bank_blob"]
assert draft["status"] == "QA_HOLD"
records = draft["records"]
assert len(records) == 5
seen = set()
for r in records:
    assert r["ready"] is False and r["native_id"] is None and r["minutes"] is None
    assert r["unit"] == "Manusia"
    y = str(r["year"])
    assert bank[y]["cs"][r["sk"]["code"]] == r["sk"]["text"]
    for sp in r["sp"]:
        identity = (r["year"], sp["code"])
        assert identity not in seen
        seen.add(identity)
        assert bank[y]["ls"][sp["code"]] == sp["text"]
        assert sp["code"].rsplit(".", 1)[0] == r["sk"]["code"]
    for k in ("title", "objective", "criterion", "set_induksi", "penutup", "penilaian", "bbm", "pak21", "emk", "pemulihan", "pengayaan"):
        assert isinstance(r[k], str) and r[k].strip(), k
    assert len(r["aktiviti_utama"]) == 3
    for i, a in enumerate(r["aktiviti_utama"], 1):
        assert a["title"].startswith(f"Aktiviti {i} — ")
        assert a["steps"] and all(s.strip() for s in a["steps"])
assert seen == {(2, "3.1.4"), (2, "3.1.5"), (2, "3.1.6"), (3, "3.2.5"), (3, "3.3.3"), (3, "3.3.4")}
print("PASS: 5 ordinary draft RPH, 6 source-locked SP, no release IDs or timing invented")
