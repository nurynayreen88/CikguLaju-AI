"""Draft-only structural QA, not academic approval."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/kp2027_bc_sjkc_y1_yuhangjia_source_audit_20261206.json"
BANK = ROOT / "data/kp2027_bc_sjkc_y1_yuhangjia_rph_candidates_20261206.json"

def test_source_and_candidate_coverage():
    s = json.loads(SOURCE.read_text(encoding="utf-8"))
    b = json.loads(BANK.read_text(encoding="utf-8"))
    lessons = b["lessons"]
    assert s["academic_release"] == "HOLD"
    assert b["status"] == "DRAFT_ACADEMIC_HOLD"
    assert not s["allocation"]["annual_allocation_verified"]
    assert not s["allocation"]["official_pppbt_verified"]
    assert s["allocation"]["weekly_periods"] == 12
    assert len(s["units"]) == 21
    assert len(s["standards"]) == 10
    sp = {p["code"]: (st["code"], p["text"]) for st in s["standards"] for p in st["sp"]}
    assert len(sp) == 19
    pm = {p["printed_page"]: p["pdf_page"] for p in s["printed_page_map"]}
    assert set(pm) == set(range(1, 131))
    assert all(pm[i] == 21 for i in (42,43))
    assert all(pm[i] == 22 for i in (32,33))
    assert pm[44] == 28 and 27 not in pm.values()
    assert len(lessons) == 87
    assert [l["pdp"] for l in lessons] == list(range(1,88))
    assert len({l["title"] for l in lessons}) == len(lessons)
    assert {p for l in lessons for p in l["sp"]} == set(sp)
    covered = set()
    for l in lessons:
        u = s["units"][l["unit_index"]-1]
        a,z = l["printed_pages"]
        assert u["title"] == l["unit"]
        assert u["printed_start"] <= a <= z <= u["printed_end"]
        covered.update(range(a,z+1))
        assert set(l["pdf_pages"]) == {pm[i] for i in range(a,z+1)}
        assert set(l["sk"]) == {sp[p][0] for p in l["sp"]}
        assert l["objective"] and l["success_criteria"] and len(l["activity"]) == 4
        if "4.3.1" in l["sp"]:
            assert l["schedule_constraint"] == "second_half_only"
        if "3.2.1" in l["sp"]:
            assert l["materials_note"]
    assert covered == set(range(1,128))
    for u in s["units"]:
        assert u["lesson_count"] == sum(l["unit_index"] == u["index"] for l in lessons)
